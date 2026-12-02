import { useState } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { Check, ShieldCheck, X } from 'lucide-react';
import { api } from '../api/client';
import { GlassCard, StatusBadge } from '../components/ui/Badges';

export function ApprovalsPage() {
  const qc = useQueryClient();
  const { data: approvals = [] } = useQuery({
    queryKey: ['approvals'],
    queryFn: () => api.getApprovals(),
    refetchInterval: 4000,
  });

  const [notes, setNotes] = useState<Record<string, string>>({});

  const approveMut = useMutation({
    mutationFn: ({ id, note }: { id: string; note?: string }) => api.approveRequest(id, note),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['approvals'] });
      qc.invalidateQueries({ queryKey: ['executions'] });
      qc.invalidateQueries({ queryKey: ['metrics'] });
    },
  });

  const rejectMut = useMutation({
    mutationFn: ({ id, note }: { id: string; note?: string }) => api.rejectRequest(id, note),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['approvals'] });
      qc.invalidateQueries({ queryKey: ['executions'] });
      qc.invalidateQueries({ queryKey: ['metrics'] });
    },
  });

  const pending = approvals.filter((a) => a.status === 'pending');
  const history = approvals.filter((a) => a.status !== 'pending');

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-semibold tracking-tight text-white">Human Approval Center</h1>
        <p className="text-sm text-slate-400">
          Review sensitive workflow operations, inspect AI recommendations, and approve or reject execution continuation.
        </p>
      </div>

      <div className="space-y-4">
        <h2 className="text-sm font-semibold uppercase tracking-wider text-amber-300">
          Pending Approvals ({pending.length})
        </h2>
        {pending.length === 0 ? (
          <GlassCard className="p-8 text-center text-sm text-slate-500">
            No pending approvals. Workflows requiring human review will pause and appear here.
          </GlassCard>
        ) : (
          pending.map((item) => (
            <GlassCard key={item.id} className="p-5 space-y-4 border-amber-500/30">
              <div className="flex flex-col gap-2 sm:flex-row sm:items-center sm:justify-between">
                <div>
                  <h3 className="text-base font-semibold text-white">{item.action_summary}</h3>
                  <p className="text-xs text-slate-400">
                    Workflow: {item.workflow_name} · Execution: {item.execution_id.slice(0, 8)} · Risk:{' '}
                    <span className="uppercase text-amber-300 font-semibold">{item.risk_level}</span>
                  </p>
                </div>
                <StatusBadge status={item.status} />
              </div>

              <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
                <div>
                  <p className="text-xs font-semibold text-slate-400 mb-1">Workflow Context</p>
                  <pre className="max-h-40 overflow-auto rounded-lg bg-slate-950 p-3 font-mono text-xs text-slate-300">
                    {JSON.stringify(item.context_data, null, 2)}
                  </pre>
                </div>
                <div>
                  <p className="text-xs font-semibold text-purple-300 mb-1 flex items-center gap-1">
                    <ShieldCheck className="h-3.5 w-3.5" /> AI Recommendation
                  </p>
                  <pre className="max-h-40 overflow-auto rounded-lg bg-slate-950 p-3 font-mono text-xs text-slate-300">
                    {JSON.stringify(item.ai_recommendation || { note: 'No AI context attached' }, null, 2)}
                  </pre>
                </div>
              </div>

              <div className="flex flex-col gap-3 sm:flex-row sm:items-center">
                <input
                  placeholder="Optional operator decision note..."
                  value={notes[item.id] || ''}
                  onChange={(e) => setNotes({ ...notes, [item.id]: e.target.value })}
                  className="flex-1 rounded-lg border border-slate-700 bg-slate-900 px-3 py-2 text-sm text-white"
                />
                <div className="flex gap-2">
                  <button
                    onClick={() => approveMut.mutate({ id: item.id, note: notes[item.id] })}
                    disabled={approveMut.isPending}
                    className="inline-flex items-center gap-1.5 rounded-lg bg-emerald-600 px-4 py-2 text-sm font-medium text-white hover:bg-emerald-500"
                  >
                    <Check className="h-4 w-4" /> Approve & Resume
                  </button>
                  <button
                    onClick={() => rejectMut.mutate({ id: item.id, note: notes[item.id] })}
                    disabled={rejectMut.isPending}
                    className="inline-flex items-center gap-1.5 rounded-lg bg-rose-600 px-4 py-2 text-sm font-medium text-white hover:bg-rose-500"
                  >
                    <X className="h-4 w-4" /> Reject
                  </button>
                </div>
              </div>
            </GlassCard>
          ))
        )}
      </div>

      <GlassCard className="overflow-hidden">
        <div className="border-b border-slate-800 px-5 py-3.5">
          <h2 className="text-sm font-semibold text-white">Approval Audit History</h2>
        </div>
        <div className="overflow-x-auto">
          <table className="w-full text-left text-sm">
            <thead className="bg-slate-900/70 text-xs uppercase text-slate-400">
              <tr>
                <th className="px-4 py-3">Action</th>
                <th className="px-4 py-3">Workflow</th>
                <th className="px-4 py-3">Decision</th>
                <th className="px-4 py-3">Operator</th>
                <th className="px-4 py-3">Timestamp</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-800/80">
              {history.length === 0 ? (
                <tr>
                  <td colSpan={5} className="px-4 py-6 text-center text-slate-500">
                    No decided approvals yet.
                  </td>
                </tr>
              ) : (
                history.map((h) => (
                  <tr key={h.id}>
                    <td className="px-4 py-3 text-slate-200">{h.action_summary}</td>
                    <td className="px-4 py-3 text-slate-400">{h.workflow_name}</td>
                    <td className="px-4 py-3"><StatusBadge status={h.status} /></td>
                    <td className="px-4 py-3 text-xs text-slate-300">{h.decided_by || '-'}</td>
                    <td className="px-4 py-3 text-xs text-slate-400">
                      {h.decided_at ? new Date(h.decided_at).toLocaleString() : '-'}
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
      </GlassCard>
    </div>
  );
}
