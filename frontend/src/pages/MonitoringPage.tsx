import { useState } from 'react';
import { useQuery } from '@tanstack/react-query';
import { Activity, Gauge, ServerCrash } from 'lucide-react';
import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts';
import { api } from '../api/client';
import { GlassCard } from '../components/ui/Badges';

export function MonitoringPage() {
  const [minStatus, setMinStatus] = useState<string>('');
  const [pathFilter, setPathFilter] = useState('');

  const { data: metrics } = useQuery({
    queryKey: ['metrics'],
    queryFn: api.getMetrics,
    refetchInterval: 5000,
  });

  const { data: logs = [] } = useQuery({
    queryKey: ['api-logs', minStatus, pathFilter],
    queryFn: () => api.getLogs(minStatus ? Number(minStatus) : undefined, pathFilter || undefined),
    refetchInterval: 5000,
  });

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-semibold tracking-tight text-white">Monitoring & Observability</h1>
        <p className="text-sm text-slate-400">
          Live API throughput, latency, error rates, workflow-level analytics, and filterable audit logs.
        </p>
      </div>

      <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
        <GlassCard className="p-5 flex items-center justify-between">
          <div>
            <p className="text-xs uppercase text-slate-400">API Request Volume</p>
            <p className="mt-1 text-2xl font-semibold text-white">{metrics?.api_request_volume ?? 0}</p>
          </div>
          <Activity className="h-6 w-6 text-cyan-400" />
        </GlassCard>
        <GlassCard className="p-5 flex items-center justify-between">
          <div>
            <p className="text-xs uppercase text-slate-400">Avg API Latency</p>
            <p className="mt-1 text-2xl font-semibold text-white">{metrics?.avg_api_latency_ms ?? 0} ms</p>
          </div>
          <Gauge className="h-6 w-6 text-purple-400" />
        </GlassCard>
        <GlassCard className="p-5 flex items-center justify-between">
          <div>
            <p className="text-xs uppercase text-slate-400">API Error Rate</p>
            <p className="mt-1 text-2xl font-semibold text-white">{metrics?.api_error_rate_pct ?? 0}%</p>
          </div>
          <ServerCrash className="h-6 w-6 text-rose-400" />
        </GlassCard>
      </div>

      <GlassCard className="p-5">
        <h2 className="text-sm font-semibold text-white mb-4">Workflow-Level Analytics</h2>
        <div className="h-60">
          {metrics?.workflow_analytics?.length ? (
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={metrics.workflow_analytics}>
                <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
                <XAxis dataKey="workflow_name" stroke="#64748b" fontSize={11} />
                <YAxis stroke="#64748b" fontSize={12} allowDecimals={false} />
                <Tooltip contentStyle={{ backgroundColor: '#0f172a', borderColor: '#334155', borderRadius: 8 }} />
                <Bar dataKey="completed" fill="#10b981" radius={[4, 4, 0, 0]} />
                <Bar dataKey="failed" fill="#f43f5e" radius={[4, 4, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          ) : (
            <div className="flex h-full items-center justify-center text-sm text-slate-500">
              No workflow analytics available yet.
            </div>
          )}
        </div>
      </GlassCard>

      <GlassCard className="overflow-hidden">
        <div className="flex flex-col gap-3 border-b border-slate-800 px-5 py-3.5 sm:flex-row sm:items-center sm:justify-between">
          <h2 className="text-sm font-semibold text-white">Filterable API Audit Logs</h2>
          <div className="flex gap-2">
            <input
              placeholder="Filter path (e.g. /workflows)..."
              value={pathFilter}
              onChange={(e) => setPathFilter(e.target.value)}
              className="rounded-lg border border-slate-700 bg-slate-900 px-3 py-1.5 text-xs text-white"
            />
            <select
              value={minStatus}
              onChange={(e) => setMinStatus(e.target.value)}
              className="rounded-lg border border-slate-700 bg-slate-900 px-3 py-1.5 text-xs text-white"
            >
              <option value="">All Status Codes</option>
              <option value="400">Errors (4xx / 5xx)</option>
              <option value="500">Server Errors (5xx)</option>
            </select>
          </div>
        </div>
        <div className="max-h-80 overflow-y-auto">
          <table className="w-full text-left text-xs">
            <thead className="bg-slate-900/70 uppercase text-slate-400">
              <tr>
                <th className="px-4 py-2.5">Method</th>
                <th className="px-4 py-2.5">Path</th>
                <th className="px-4 py-2.5">Status</th>
                <th className="px-4 py-2.5">Latency</th>
                <th className="px-4 py-2.5">Time</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-800/80 font-mono">
              {logs.map((l) => (
                <tr key={l.id}>
                  <td className="px-4 py-2 text-cyan-300">{l.method}</td>
                  <td className="px-4 py-2 text-slate-200">{l.path}</td>
                  <td className={`px-4 py-2 ${l.status_code >= 400 ? 'text-rose-400' : 'text-emerald-400'}`}>
                    {l.status_code}
                  </td>
                  <td className="px-4 py-2 text-slate-400">{l.latency_ms} ms</td>
                  <td className="px-4 py-2 text-slate-500">{new Date(l.created_at).toLocaleTimeString()}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </GlassCard>
    </div>
  );
}
