import React, { useState } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import {
  Database,
  Globe,
  Headphones,
  Mail,
  Package,
  Plus,
  RefreshCw,
  Settings2,
  ShoppingCart,
  Trash2,
} from 'lucide-react';
import { api } from '../api/client';
import { GlassCard, ModeBadge, StatusBadge } from '../components/ui/Badges';
import type { Integration } from '../types';

const CATEGORY_ICONS: Record<string, React.ElementType> = {
  crm: Database,
  inventory: Package,
  support: Headphones,
  orders: ShoppingCart,
  email: Mail,
  rest_api: Globe,
};

export function IntegrationsPage() {
  const qc = useQueryClient();
  const { data: integrations = [], isLoading } = useQuery({
    queryKey: ['integrations'],
    queryFn: api.getIntegrations,
  });

  const [testResult, setTestResult] = useState<string | null>(null);
  const [showAdd, setShowAdd] = useState(false);
  const [editing, setEditing] = useState<Integration | null>(null);
  const [form, setForm] = useState({
    name: '',
    slug: '',
    category: 'rest_api',
    connector_mode: 'mock',
    auth_type: 'api_key',
    base_url: '',
    api_key: '',
    webhook_secret: '',
  });

  const testMut = useMutation({
    mutationFn: (id: string) => api.testIntegration(id),
    onSuccess: (res) => {
      setTestResult(`${res.message} (${res.latency_ms} ms)`);
      qc.invalidateQueries({ queryKey: ['integrations'] });
    },
  });

  const toggleMut = useMutation({
    mutationFn: (item: Integration) =>
      api.updateIntegration(item.id, {
        status: item.status === 'connected' ? 'disconnected' : 'connected',
      }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ['integrations'] }),
  });

  const createMut = useMutation({
    mutationFn: () =>
      api.createIntegration({
        name: form.name,
        slug: form.slug,
        category: form.category,
        connector_mode: form.connector_mode,
        auth_type: form.auth_type,
        base_url: form.base_url,
        webhook_secret: form.webhook_secret || undefined,
        credentials: form.api_key ? { api_key: form.api_key } : {},
      }),
    onSuccess: () => {
      setShowAdd(false);
      setForm({ name: '', slug: '', category: 'rest_api', connector_mode: 'mock', auth_type: 'api_key', base_url: '', api_key: '', webhook_secret: '' });
      qc.invalidateQueries({ queryKey: ['integrations'] });
    },
  });

  const updateMut = useMutation({
    mutationFn: () =>
      editing
        ? api.updateIntegration(editing.id, {
            name: editing.name,
            base_url: editing.base_url,
            connector_mode: editing.connector_mode,
            credentials: form.api_key ? { api_key: form.api_key } : undefined,
          })
        : Promise.resolve(null),
    onSuccess: () => {
      setEditing(null);
      qc.invalidateQueries({ queryKey: ['integrations'] });
    },
  });

  const deleteMut = useMutation({
    mutationFn: (id: string) => api.deleteIntegration(id),
    onSuccess: () => qc.invalidateQueries({ queryKey: ['integrations'] }),
  });

  return (
    <div className="space-y-6">
      <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight text-white">Integration Hub</h1>
          <p className="text-sm text-slate-400">
            Manage enterprise system connectors. Mock connectors simulate realistic API contracts; Live HTTP connectors call real external endpoints.
          </p>
        </div>
        <button
          onClick={() => setShowAdd(true)}
          className="inline-flex items-center gap-2 rounded-lg bg-purple-600 px-4 py-2 text-sm font-medium text-white hover:bg-purple-500 transition"
        >
          <Plus className="h-4 w-4" /> Add Integration
        </button>
      </div>

      {testResult && (
        <div className="rounded-lg border border-cyan-500/30 bg-cyan-500/10 px-4 py-3 text-sm text-cyan-200 flex items-center justify-between">
          <span>{testResult}</span>
          <button onClick={() => setTestResult(null)} className="text-xs underline">Dismiss</button>
        </div>
      )}

      {isLoading ? (
        <p className="text-sm text-slate-400">Loading integrations...</p>
      ) : (
        <div className="grid grid-cols-1 gap-4 md:grid-cols-2 xl:grid-cols-3">
          {integrations.map((item) => {
            const Icon = CATEGORY_ICONS[item.category] || Globe;
            return (
              <GlassCard key={item.id} className="p-5 flex flex-col justify-between gap-4">
                <div>
                  <div className="flex items-start justify-between gap-2">
                    <div className="flex items-center gap-3">
                      <div className="rounded-lg border border-slate-700/70 bg-slate-800/80 p-2.5 text-cyan-400">
                        <Icon className="h-5 w-5" />
                      </div>
                      <div>
                        <h3 className="font-semibold text-white">{item.name}</h3>
                        <p className="text-xs font-mono text-slate-400">/{item.slug}</p>
                      </div>
                    </div>
                    <StatusBadge status={item.status} />
                  </div>

                  <div className="mt-4 flex flex-wrap items-center gap-2">
                    <ModeBadge mode={item.connector_mode} />
                    <span className="rounded-md bg-slate-800 px-2 py-0.5 text-[11px] uppercase text-slate-300">
                      {item.auth_type}
                    </span>
                  </div>

                  <p className="mt-3 truncate text-xs font-mono text-slate-400">{item.base_url || 'No base URL'}</p>
                  <p className="mt-1 text-xs text-slate-500">
                    Last sync: {item.last_sync_at ? new Date(item.last_sync_at).toLocaleString() : 'Never'}
                  </p>
                </div>

                <div className="flex flex-wrap items-center gap-2 border-t border-slate-800 pt-3">
                  <button
                    onClick={() => testMut.mutate(item.id)}
                    disabled={testMut.isPending}
                    className="inline-flex items-center gap-1.5 rounded-lg border border-slate-700 bg-slate-800/80 px-3 py-1.5 text-xs font-medium text-slate-200 hover:bg-slate-700 transition"
                  >
                    <RefreshCw className="h-3.5 w-3.5" /> Test
                  </button>
                  <button
                    onClick={() => {
                      setEditing(item);
                      setForm((f) => ({ ...f, api_key: '' }));
                    }}
                    className="inline-flex items-center gap-1.5 rounded-lg border border-slate-700 bg-slate-800/80 px-3 py-1.5 text-xs font-medium text-slate-200 hover:bg-slate-700 transition"
                  >
                    <Settings2 className="h-3.5 w-3.5" /> Configure
                  </button>
                  <button
                    onClick={() => toggleMut.mutate(item)}
                    className="rounded-lg border border-slate-700 px-3 py-1.5 text-xs text-slate-300 hover:bg-slate-800 transition"
                  >
                    {item.status === 'connected' ? 'Disconnect' : 'Reconnect'}
                  </button>
                  <button
                    onClick={() => deleteMut.mutate(item.id)}
                    title="Delete integration"
                    className="ml-auto rounded-lg p-1.5 text-slate-500 hover:bg-rose-500/10 hover:text-rose-400 transition"
                  >
                    <Trash2 className="h-4 w-4" />
                  </button>
                </div>
              </GlassCard>
            );
          })}
        </div>
      )}

      {showAdd && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/70 p-4">
          <GlassCard className="w-full max-w-lg p-6 space-y-4">
            <h2 className="text-lg font-semibold text-white">Add New Integration</h2>
            <div className="grid grid-cols-2 gap-3">
              <input
                placeholder="Name (e.g. HubSpot CRM)"
                value={form.name}
                onChange={(e) => setForm({ ...form, name: e.target.value })}
                className="rounded-lg border border-slate-700 bg-slate-900 px-3 py-2 text-sm text-white"
              />
              <input
                placeholder="Slug (e.g. crm-hubspot)"
                value={form.slug}
                onChange={(e) => setForm({ ...form, slug: e.target.value })}
                className="rounded-lg border border-slate-700 bg-slate-900 px-3 py-2 text-sm text-white"
              />
              <select
                value={form.category}
                onChange={(e) => setForm({ ...form, category: e.target.value })}
                className="rounded-lg border border-slate-700 bg-slate-900 px-3 py-2 text-sm text-white"
              >
                <option value="crm">CRM</option>
                <option value="inventory">Inventory</option>
                <option value="support">Support</option>
                <option value="orders">Orders</option>
                <option value="email">Email</option>
                <option value="rest_api">External REST API</option>
              </select>
              <select
                value={form.connector_mode}
                onChange={(e) => setForm({ ...form, connector_mode: e.target.value })}
                className="rounded-lg border border-slate-700 bg-slate-900 px-3 py-2 text-sm text-white"
              >
                <option value="mock">Local Mock Contract</option>
                <option value="live_http">Live HTTP Endpoint</option>
              </select>
            </div>
            <input
              placeholder="Base URL (e.g. https://httpbin.org)"
              value={form.base_url}
              onChange={(e) => setForm({ ...form, base_url: e.target.value })}
              className="w-full rounded-lg border border-slate-700 bg-slate-900 px-3 py-2 text-sm text-white"
            />
            <input
              type="password"
              placeholder="API Key / Secret (encrypted at rest)"
              value={form.api_key}
              onChange={(e) => setForm({ ...form, api_key: e.target.value })}
              className="w-full rounded-lg border border-slate-700 bg-slate-900 px-3 py-2 text-sm text-white"
            />
            <div className="flex justify-end gap-2 pt-2">
              <button onClick={() => setShowAdd(false)} className="rounded-lg px-4 py-2 text-sm text-slate-400 hover:text-white">
                Cancel
              </button>
              <button
                onClick={() => createMut.mutate()}
                className="rounded-lg bg-purple-600 px-4 py-2 text-sm font-medium text-white hover:bg-purple-500"
              >
                Create Integration
              </button>
            </div>
          </GlassCard>
        </div>
      )}

      {editing && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/70 p-4">
          <GlassCard className="w-full max-w-md p-6 space-y-4">
            <h2 className="text-lg font-semibold text-white">Configure {editing.name}</h2>
            <input
              value={editing.base_url}
              onChange={(e) => setEditing({ ...editing, base_url: e.target.value })}
              placeholder="Base URL"
              className="w-full rounded-lg border border-slate-700 bg-slate-900 px-3 py-2 text-sm text-white"
            />
            <input
              type="password"
              value={form.api_key}
              onChange={(e) => setForm({ ...form, api_key: e.target.value })}
              placeholder="Update API Key (leave blank to keep current)"
              className="w-full rounded-lg border border-slate-700 bg-slate-900 px-3 py-2 text-sm text-white"
            />
            <div className="flex justify-end gap-2">
              <button onClick={() => setEditing(null)} className="rounded-lg px-4 py-2 text-sm text-slate-400">
                Cancel
              </button>
              <button
                onClick={() => updateMut.mutate()}
                className="rounded-lg bg-cyan-600 px-4 py-2 text-sm font-medium text-white hover:bg-cyan-500"
              >
                Save Changes
              </button>
            </div>
          </GlassCard>
        </div>
      )}
    </div>
  );
}
