import React from 'react';
import { clsx } from 'clsx';

export function StatusBadge({ status }: { status: string }) {
  const s = status.toLowerCase();
  const styles =
    s === 'connected' || s === 'completed' || s === 'approved' || s === 'processed' || s === 'healthy'
      ? 'bg-emerald-500/10 text-emerald-400 border-emerald-500/25'
      : s === 'waiting_approval' || s === 'pending' || s === 'running' || s === 'duplicate'
      ? 'bg-amber-500/10 text-amber-300 border-amber-500/25'
      : s === 'disconnected'
      ? 'bg-slate-500/15 text-slate-400 border-slate-500/25'
      : 'bg-rose-500/10 text-rose-400 border-rose-500/25';

  return (
    <span className={clsx('inline-flex items-center gap-1.5 rounded-full border px-2.5 py-0.5 text-xs font-medium', styles)}>
      <span className="h-1.5 w-1.5 rounded-full bg-current" />
      {status.replace(/_/g, ' ')}
    </span>
  );
}

export function ModeBadge({ mode }: { mode: string }) {
  const isLive = mode === 'live_http';
  return (
    <span
      className={clsx(
        'inline-flex items-center rounded-md border px-2 py-0.5 text-[11px] font-mono uppercase tracking-wider',
        isLive
          ? 'bg-cyan-500/10 text-cyan-300 border-cyan-500/30'
          : 'bg-purple-500/10 text-purple-300 border-purple-500/30',
      )}
    >
      {isLive ? 'LIVE HTTP' : 'LOCAL MOCK'}
    </span>
  );
}

export function GlassCard({
  children,
  className = '',
}: {
  children: React.ReactNode;
  className?: string;
}) {
  return (
    <div
      className={clsx(
        'rounded-xl border border-slate-800/80 bg-[#0F131D]/90 backdrop-blur-md shadow-lg shadow-black/20',
        className,
      )}
    >
      {children}
    </div>
  );
}
