import { useState } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { RotateCcw, Search } from 'lucide-react';
import { api } from '../api/client';
import { GlassCard, StatusBadge } from '../components/ui/Badges';
import type { WorkflowExecution } from '../types';

export function ExecutionsPage() {
  const qc = useQueryClient();
  const [search, setSearch] = useState('');
  const [statusFilter, setStatusFilter] = useState('');
  const [selected, setSelected] = useState<WorkflowExecution | null>(null);

  const { data: executions = [] } = useQuery({
    queryKey: ['executions', statusFilter, search],
    queryFn: () => api.getExecutions(statusFilter || undefined, search || undefined),
    refetchInterval: 4000,
  });

  const retryMut = useMutation({
    mutationFn: (id: string) => api.retryExecution(id),
    onSuccess: (updated) => {
      setSelected(updated);
      qc.invalidateQueries({ queryKey: ['executions'] });
      qc.invalidateQueries({ queryKey: ['metrics'] });
    },
  });

  return (
    <div className="space-y-6">
      <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight text-white">Workflow Execution History</h1>
          <p className="text-sm text-slate-400">
            Searchable audit trail of every workflow run, node-level step output, and retry controls.
          </p>
        </div>
        <div className="flex items-center gap-2">
          <div className="relative">
            <Search className="absolute left-3 top-2.5 h-4 w-4 text-slate-500" />
            <input
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="Search workflow..."
              className="rounded-lg border border-slate-700 bg-slate-900 pl-9 pr-3 py-2 text-sm text-white"
            />
          </div>
          <select
            value={statusFilter}
            onChange={(e) => setStatusFilter(e.target.value)}
            className="rounded-lg border border-slate-700 bg-slate-900 px-3 py-2 text-sm text-white"
          >
            <option value="">All Statuses</option>
            <option value="completed">Completed</option>
            <option value="waiting_approval">Waiting Approval</option>
            <option value="failed">Failed</option>
            <option value="rejected">Rejected</option>
          </select>
        </div>
      </div>

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-3">
        <GlassCard className="overflow-hidden lg:col-span-2">
          <div className="overflow-x-auto">
            <table className="w-full text-left text-sm">
              <thead className="bg-slate-900/70 text-xs uppercase text-slate-400">
                <tr>
                  <th className="px-4 py-3">Workflow</th>
                  <th className="px-4 py-3">Trigger</th>
                  <th className="px-4 py-3">Status</th>
                  <th className="px-4 py-3">Duration</th>
                  <th className="px-4 py-3">Started</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-800/80">
                {executions.length === 0 ? (
                  <tr>
                    <td colSpan={5} className="px-4 py-8 text-center text-slate-500">
                      No executions found.
                    </td>
                  </tr>
                ) : (
                  executions.map((ex) => (
                    <tr
                      key={ex.id}
                      onClick={() => setSelected(ex)}
                      className={`cursor-pointer transition hover:bg-slate-800/40 ${
                        selected?.id === ex.id ? 'bg-purple-500/10' : ''
                      }`}
                    >
                      <td className="px-4 py-3 font-medium text-white">
                        {ex.workflow_name}
                        <div className="text-[11px] font-mono text-slate-500">{ex.id.slice(0, 8)}</div>
                      </td>
                      <td className="px-4 py-3 text-xs font-mono text-cyan-300">{ex.trigger_source}</td>
                      <td className="px-4 py-3"><StatusBadge status={ex.status} /></td>
                      <td className="px-4 py-3 text-xs text-slate-300">
                        {ex.duration_ms !== null ? `${ex.duration_ms} ms` : '-'}
                      </td>
                      <td className="px-4 py-3 text-xs text-slate-400">
                        {new Date(ex.started_at).toLocaleString()}
                      </td>
                    </tr>
                  ))
                )}
              </tbody>
            </table>
          </div>
        </GlassCard>

        <GlassCard className="p-5 space-y-4">
          {!selected ? (
            <p className="py-12 text-center text-sm text-slate-500">
              Select an execution row to inspect step-by-step node outputs.
            </p>
          ) : (
            <>
              <div className="flex items-start justify-between">
                <div>
                  <h3 className="font-semibold text-white">{selected.workflow_name}</h3>
                  <p className="text-xs font-mono text-slate-400">ID: {selected.id}</p>
                </div>
                {(selected.status === 'failed' || selected.status === 'rejected') && (
                  <button
                    onClick={() => retryMut.mutate(selected.id)}
                    className="inline-flex items-center gap-1 rounded-lg bg-amber-600 px-3 py-1.5 text-xs font-medium text-white hover:bg-amber-500"
                  >
                    <RotateCcw className="h-3.5 w-3.5" /> Retry
                  </button>
                )}
              </div>

              {selected.error_message && (
                <div className="rounded-lg border border-rose-500/30 bg-rose-500/10 p-3 text-xs text-rose-200">
                  {selected.error_message}
                </div>
              )}

              <div className="space-y-2.5 max-h-[420px] overflow-y-auto pr-1">
                {selected.steps.map((step) => (
                  <div key={step.id} className="rounded-lg border border-slate-800 bg-slate-900/70 p-3 space-y-1.5">
                    <div className="flex items-center justify-between">
                      <span className="text-xs font-semibold text-white">
                        {step.step_order}. {step.node_label}
                      </span>
                      <StatusBadge status={step.status} />
                    </div>
                    <p className="text-[11px] font-mono text-slate-400">
                      {step.node_type} · {step.duration_ms ?? 0} ms
                    </p>
                    {step.output_data && (
                      <pre className="max-h-28 overflow-auto rounded bg-slate-950 p-2 font-mono text-[11px] text-slate-300">
                        {JSON.stringify(step.output_data, null, 2)}
                      </pre>
                    )}
                  </div>
                ))}
              </div>
            </>
          )}
        </GlassCard>
      </div>
    </div>
  );
}
