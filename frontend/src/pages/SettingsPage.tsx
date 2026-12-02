import { useQuery } from '@tanstack/react-query';
import { Lock, Shield, Sliders } from 'lucide-react';
import { api } from '../api/client';
import { GlassCard } from '../components/ui/Badges';
import type { User } from '../types';

export function SettingsPage({ user }: { user: User }) {
  const { data: health } = useQuery({ queryKey: ['health'], queryFn: api.health });

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-semibold tracking-tight text-white">Platform Settings</h1>
        <p className="text-sm text-slate-400">
          Security posture, RBAC identity, AI provider configuration, and runtime environment.
        </p>
      </div>

      <div className="grid grid-cols-1 gap-6 md:grid-cols-2">
        <GlassCard className="p-5 space-y-3">
          <div className="flex items-center gap-2 text-white font-semibold">
            <Shield className="h-5 w-5 text-purple-400" /> Operator Identity & RBAC
          </div>
          <div className="text-sm text-slate-300 space-y-1.5">
            <p><span className="text-slate-400">Name:</span> {user.full_name}</p>
            <p><span className="text-slate-400">Email:</span> {user.email}</p>
            <p><span className="text-slate-400">Role:</span> <span className="uppercase font-mono text-cyan-300">{user.role}</span></p>
          </div>
        </GlassCard>

        <GlassCard className="p-5 space-y-3">
          <div className="flex items-center gap-2 text-white font-semibold">
            <Sliders className="h-5 w-5 text-cyan-400" /> Runtime & AI Provider
          </div>
          <div className="text-sm text-slate-300 space-y-1.5">
            <p><span className="text-slate-400">Status:</span> {health?.status || 'loading'}</p>
            <p><span className="text-slate-400">Database:</span> {health?.database || 'loading'}</p>
            <p><span className="text-slate-400">Configured LLM Provider:</span> <span className="font-mono text-purple-300">{health?.llm_provider || 'local_heuristic'}</span></p>
          </div>
        </GlassCard>

        <GlassCard className="p-5 space-y-2 md:col-span-2">
          <div className="flex items-center gap-2 text-white font-semibold">
            <Lock className="h-5 w-5 text-emerald-400" /> Active Security & Governance Controls
          </div>
          <ul className="mt-2 grid grid-cols-1 gap-2 text-xs text-slate-300 sm:grid-cols-2">
            <li>• Fernet symmetric encryption for stored integration credentials</li>
            <li>• HMAC-SHA256 webhook signature verification & idempotency keys</li>
            <li>• JWT authentication with role-based access control (admin / operator / viewer)</li>
            <li>• Mandatory human-in-the-loop approval gates for sensitive actions</li>
          </ul>
        </GlassCard>
      </div>
    </div>
  );
}
