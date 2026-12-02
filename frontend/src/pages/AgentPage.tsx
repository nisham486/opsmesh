import { useState } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { Bot, Play, ShieldCheck, Sparkles, Wrench } from 'lucide-react';
import { api } from '../api/client';
import { GlassCard, StatusBadge } from '../components/ui/Badges';
import type { AgentAnalysisResult } from '../types';

const SAMPLE_PROMPTS = [
  'Urgent: Enterprise customer sarah.chen@acmecorp.io received a damaged unit on order ORD-90210 ($1450) and is requesting a full refund.',
  'Warehouse US-EAST-1 reports SKU ENT-SERVER-X4 is running low on stock. Please check inventory and initiate replenishment.',
  'Critical outage SLA escalation for Globex (david.miller@globex.com) on order ORD-90315.',
];

export function AgentPage({ onNavigate }: { onNavigate: (tab: string) => void }) {
  const qc = useQueryClient();
  const [requestText, setRequestText] = useState(SAMPLE_PROMPTS[0]);
  const [analysis, setAnalysis] = useState<AgentAnalysisResult | null>(null);
  const [execMsg, setExecMsg] = useState<string | null>(null);

  const { data: workflows = [] } = useQuery({ queryKey: ['workflows'], queryFn: api.getWorkflows });

  const analyzeMut = useMutation({
    mutationFn: () => api.analyzeRequest(requestText, 'ai_operations_console'),
    onSuccess: (res) => {
      setAnalysis(res);
      setExecMsg(null);
    },
  });

  const dispatchMut = useMutation({
    mutationFn: () => {
      if (!analysis || !workflows.length) throw new Error('No workflow available');
      const matched =
        workflows.find((w) => w.name.toLowerCase().includes(analysis.recommended_workflow_name.split(' ')[0].toLowerCase())) ||
        workflows[0];
      return api.executeWorkflow(
        matched.id,
        {
          request_text: requestText,
          customer_email: analysis.entities.customer_email || undefined,
          order_id: analysis.entities.order_id || undefined,
          sku: analysis.entities.sku || undefined,
          amount: analysis.entities.amount || undefined,
        },
        'ai_agent',
      );
    },
    onSuccess: (exec) => {
      setExecMsg(`Dispatched '${exec.workflow_name}' (Execution ${exec.id.slice(0, 8)}) — Status: ${exec.status}`);
      qc.invalidateQueries({ queryKey: ['executions'] });
      qc.invalidateQueries({ queryKey: ['approvals'] });
      qc.invalidateQueries({ queryKey: ['metrics'] });
    },
  });

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-semibold tracking-tight text-white">AI Operations Agent</h1>
        <p className="text-sm text-slate-400">
          Controlled LangGraph agent with read-only CRM/Order/Inventory tool calling, structured JSON output, and human-approval guardrails.
        </p>
      </div>

      <GlassCard className="p-5 space-y-4">
        <div className="flex flex-wrap gap-2">
          {SAMPLE_PROMPTS.map((p, idx) => (
            <button
              key={idx}
              onClick={() => setRequestText(p)}
              className="rounded-lg border border-slate-800 bg-slate-900 px-3 py-1.5 text-xs text-slate-300 hover:border-purple-500/50 hover:text-white"
            >
              Sample #{idx + 1}
            </button>
          ))}
        </div>

        <textarea
          rows={3}
          value={requestText}
          onChange={(e) => setRequestText(e.target.value)}
          placeholder="Describe an incoming customer or operational request..."
          className="w-full rounded-xl border border-slate-700 bg-slate-950 p-3.5 text-sm text-white focus:border-purple-500 focus:outline-none"
        />

        <div className="flex items-center justify-between">
          <span className="text-xs text-slate-500">
            Agent actions are strictly bounded by predefined tools & human approval policies.
          </span>
          <button
            onClick={() => analyzeMut.mutate()}
            disabled={analyzeMut.isPending}
            className="inline-flex items-center gap-2 rounded-lg bg-gradient-to-r from-purple-600 to-cyan-600 px-4 py-2 text-sm font-medium text-white hover:opacity-95"
          >
            <Sparkles className="h-4 w-4" /> {analyzeMut.isPending ? 'Analyzing...' : 'Analyze Request'}
          </button>
        </div>
      </GlassCard>

      {execMsg && (
        <div className="flex items-center justify-between rounded-lg border border-emerald-500/30 bg-emerald-500/10 px-4 py-3 text-sm text-emerald-200">
          <span>{execMsg}</span>
          <button onClick={() => onNavigate('approvals')} className="text-xs underline">
            Open Approval Center
          </button>
        </div>
      )}

      {analysis && (
        <div className="grid grid-cols-1 gap-6 lg:grid-cols-3">
          <GlassCard className="p-5 space-y-4 lg:col-span-2">
            <div className="flex items-center justify-between">
              <div className="flex items-center gap-2">
                <Bot className="h-5 w-5 text-purple-400" />
                <h2 className="text-base font-semibold text-white">Structured Decision Output</h2>
              </div>
              <span className="rounded-md bg-slate-800 px-2.5 py-1 text-xs font-mono text-cyan-300">
                {analysis.provider_used}
              </span>
            </div>

            <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
              <div className="rounded-lg bg-slate-900/80 p-3">
                <p className="text-[11px] uppercase text-slate-400">Intent</p>
                <p className="mt-1 text-sm font-semibold text-white">{analysis.intent}</p>
              </div>
              <div className="rounded-lg bg-slate-900/80 p-3">
                <p className="text-[11px] uppercase text-slate-400">Confidence</p>
                <p className="mt-1 text-sm font-semibold text-cyan-300">{Math.round(analysis.confidence * 100)}%</p>
              </div>
              <div className="rounded-lg bg-slate-900/80 p-3">
                <p className="text-[11px] uppercase text-slate-400">Risk Level</p>
                <p className="mt-1 text-sm font-semibold uppercase text-amber-300">{analysis.risk_level}</p>
              </div>
              <div className="rounded-lg bg-slate-900/80 p-3">
                <p className="text-[11px] uppercase text-slate-400">Human Gate</p>
                <div className="mt-1">
                  <StatusBadge status={analysis.requires_human_approval ? 'waiting_approval' : 'approved'} />
                </div>
              </div>
            </div>

            <div>
              <p className="text-xs font-semibold uppercase tracking-wider text-slate-400">Agent Reasoning</p>
              <p className="mt-1 text-sm text-slate-200">{analysis.reasoning}</p>
            </div>

            <div>
              <p className="text-xs font-semibold uppercase tracking-wider text-slate-400">Recommended Actions</p>
              <ul className="mt-2 space-y-1.5">
                {analysis.recommended_actions.map((act, i) => (
                  <li key={i} className="flex items-center gap-2 text-sm text-slate-300">
                    <ShieldCheck className="h-4 w-4 text-emerald-400 shrink-0" /> {act}
                  </li>
                ))}
              </ul>
            </div>

            <div className="pt-2">
              <button
                onClick={() => dispatchMut.mutate()}
                disabled={dispatchMut.isPending}
                className="inline-flex items-center gap-2 rounded-lg bg-purple-600 px-4 py-2 text-sm font-medium text-white hover:bg-purple-500"
              >
                <Play className="h-4 w-4" /> Execute Recommended Workflow ({analysis.recommended_workflow_name})
              </button>
            </div>
          </GlassCard>

          <GlassCard className="p-5 space-y-4">
            <h3 className="text-sm font-semibold text-white flex items-center gap-2">
              <Wrench className="h-4 w-4 text-cyan-400" /> Extracted Entities & Tool Trace
            </h3>
            <pre className="rounded-lg bg-slate-950 p-3 text-xs font-mono text-slate-300 overflow-x-auto">
              {JSON.stringify(analysis.entities, null, 2)}
            </pre>
            <div className="space-y-2">
              {analysis.tool_trace.map((t, idx) => (
                <div key={idx} className="rounded-lg border border-slate-800 bg-slate-900/70 p-2.5">
                  <p className="text-xs font-mono text-cyan-300">
                    {String(t.tool)} ({String(t.permission)})
                  </p>
                  <pre className="mt-1 max-h-28 overflow-auto text-[11px] font-mono text-slate-400">
                    {JSON.stringify(t.result, null, 2)}
                  </pre>
                </div>
              ))}
            </div>
          </GlassCard>
        </div>
      )}
    </div>
  );
}
