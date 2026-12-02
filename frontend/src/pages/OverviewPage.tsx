import { useQuery } from '@tanstack/react-query';
import {
  Activity,
  AlertTriangle,
  CheckCircle2,
  Clock,
  PlugZap,
  ShieldAlert,
  XCircle,
} from 'lucide-react';
import {
  Area,
  AreaChart,
  Bar,
  BarChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { api } from '../api/client';
import { GlassCard, StatusBadge } from '../components/ui/Badges';

export function OverviewPage({ onNavigate }: { onNavigate: (tab: string) => void }) {
  const { data: metrics } = useQuery({
    queryKey: ['metrics'],
    queryFn: api.getMetrics,
    refetchInterval: 5000,
  });

  const { data: approvals = [] } = useQuery({
    queryKey: ['approvals', 'pending'],
    queryFn: () => api.getApprovals('pending'),
    refetchInterval: 5000,
  });

  const { data: health } = useQuery({
    queryKey: ['health'],
    queryFn: api.health,
  });

  const kpis = [
    {
      label: 'System Health',
      value: health?.status === 'healthy' ? 'Operational' : 'Degraded',
      sub: `DB: ${health?.database || '...'} · LLM: ${health?.llm_provider || '...'}`,
      icon: Activity,
      accent: 'text-emerald-400',
    },
    {
      label: 'Connected Integrations',
      value: `${metrics?.connected_integrations ?? 0} / ${metrics?.total_integrations ?? 0}`,
      sub: 'CRM, Orders, Inventory, Support, Email',
      icon: PlugZap,
      accent: 'text-cyan-400',
    },
    {
      label: 'Total Executions',
      value: String(metrics?.total_executions ?? 0),
      sub: `${metrics?.successful_executions ?? 0} succeeded · ${metrics?.failed_executions ?? 0} failed`,
      icon: CheckCircle2,
      accent: 'text-purple-400',
    },
    {
      label: 'Pending Approvals',
      value: String(metrics?.pending_approvals ?? 0),
      sub: `Avg duration: ${metrics?.avg_execution_duration_ms ?? 0} ms`,
      icon: ShieldAlert,
      accent: 'text-amber-400',
    },
  ];

  const statusChartData = Object.entries(metrics?.executions_by_status || {}).map(([name, count]) => ({
    name: name.replace(/_/g, ' '),
    count,
  }));

  return (
    <div className="space-y-6">
      <div className="flex flex-col gap-1 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight text-white">Operations Overview</h1>
          <p className="text-sm text-slate-400">
            Real-time telemetry from the OpsMesh orchestration engine, integrations, and approval gates.
          </p>
        </div>
        <button
          onClick={() => onNavigate('workflows')}
          className="rounded-lg bg-gradient-to-r from-purple-600 to-cyan-600 px-4 py-2 text-sm font-medium text-white shadow-sm hover:opacity-95 transition"
        >
          Open Workflow Builder
        </button>
      </div>

      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
        {kpis.map((kpi) => {
          const Icon = kpi.icon;
          return (
            <GlassCard key={kpi.label} className="p-5">
              <div className="flex items-start justify-between">
                <div>
                  <p className="text-xs font-medium uppercase tracking-wider text-slate-400">{kpi.label}</p>
                  <p className="mt-2 text-2xl font-semibold text-white">{kpi.value}</p>
                  <p className="mt-1 text-xs text-slate-400">{kpi.sub}</p>
                </div>
                <div className={`rounded-lg bg-slate-800/70 p-2.5 ${kpi.accent}`}>
                  <Icon className="h-5 w-5" />
                </div>
              </div>
            </GlassCard>
          );
        })}
      </div>

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-3">
        <GlassCard className="p-5 lg:col-span-2">
          <div className="mb-4 flex items-center justify-between">
            <div>
              <h2 className="text-sm font-semibold text-white">Execution Activity Timeline</h2>
              <p className="text-xs text-slate-400">Live execution outcomes grouped by time bucket</p>
            </div>
            <Clock className="h-4 w-4 text-slate-400" />
          </div>
          <div className="h-64">
            {metrics?.executions_timeline?.length ? (
              <ResponsiveContainer width="100%" height="100%">
                <AreaChart data={metrics.executions_timeline}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
                  <XAxis dataKey="time" stroke="#64748b" fontSize={12} />
                  <YAxis stroke="#64748b" fontSize={12} allowDecimals={false} />
                  <Tooltip
                    contentStyle={{ backgroundColor: '#0f172a', borderColor: '#334155', borderRadius: 8 }}
                  />
                  <Area type="monotone" dataKey="completed" stroke="#10b981" fill="#10b981" fillOpacity={0.2} />
                  <Area type="monotone" dataKey="waiting" stroke="#f59e0b" fill="#f59e0b" fillOpacity={0.15} />
                  <Area type="monotone" dataKey="failed" stroke="#f43f5e" fill="#f43f5e" fillOpacity={0.2} />
                </AreaChart>
              </ResponsiveContainer>
            ) : (
              <div className="flex h-full items-center justify-center text-sm text-slate-500">
                No workflow executions recorded yet. Run a workflow in the Workflow Builder to see live metrics.
              </div>
            )}
          </div>
        </GlassCard>

        <GlassCard className="p-5">
          <h2 className="text-sm font-semibold text-white">Outcome Distribution</h2>
          <p className="mb-4 text-xs text-slate-400">Execution count by terminal/active state</p>
          <div className="h-64">
            {statusChartData.length ? (
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={statusChartData}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
                  <XAxis dataKey="name" stroke="#64748b" fontSize={11} />
                  <YAxis stroke="#64748b" fontSize={12} allowDecimals={false} />
                  <Tooltip
                    contentStyle={{ backgroundColor: '#0f172a', borderColor: '#334155', borderRadius: 8 }}
                  />
                  <Bar dataKey="count" fill="#8b5cf6" radius={[6, 6, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            ) : (
              <div className="flex h-full items-center justify-center text-sm text-slate-500">
                Awaiting first execution
              </div>
            )}
          </div>
        </GlassCard>
      </div>

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        <GlassCard className="p-5">
          <div className="mb-3 flex items-center justify-between">
            <h2 className="text-sm font-semibold text-white">Pending Human Approvals</h2>
            <button
              onClick={() => onNavigate('approvals')}
              className="text-xs text-cyan-400 hover:underline"
            >
              View all
            </button>
          </div>
          {approvals.length === 0 ? (
            <p className="py-6 text-center text-sm text-slate-500">No pending approval requests.</p>
          ) : (
            <div className="space-y-3">
              {approvals.slice(0, 4).map((a) => (
                <div
                  key={a.id}
                  className="flex items-center justify-between rounded-lg border border-slate-800 bg-slate-900/60 p-3"
                >
                  <div>
                    <p className="text-sm font-medium text-white">{a.action_summary}</p>
                    <p className="text-xs text-slate-400">{a.workflow_name} · Risk: {a.risk_level}</p>
                  </div>
                  <StatusBadge status={a.status} />
                </div>
              ))}
            </div>
          )}
        </GlassCard>

        <GlassCard className="p-5">
          <div className="mb-3 flex items-center justify-between">
            <h2 className="text-sm font-semibold text-white">Recent System Alerts</h2>
            <AlertTriangle className="h-4 w-4 text-amber-400" />
          </div>
          {!metrics?.recent_alerts?.length ? (
            <p className="py-6 text-center text-sm text-slate-500">No system alerts recorded.</p>
          ) : (
            <div className="space-y-3">
              {metrics.recent_alerts.slice(0, 4).map((alert) => (
                <div
                  key={alert.id}
                  className="flex items-start gap-3 rounded-lg border border-slate-800 bg-slate-900/60 p-3"
                >
                  <XCircle className="mt-0.5 h-4 w-4 shrink-0 text-rose-400" />
                  <div>
                    <p className="text-sm font-medium text-white">{alert.title}</p>
                    <p className="text-xs text-slate-400">{alert.message}</p>
                  </div>
                </div>
              ))}
            </div>
          )}
        </GlassCard>
      </div>
    </div>
  );
}
