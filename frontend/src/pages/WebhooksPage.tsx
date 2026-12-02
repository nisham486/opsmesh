import { useState } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { Send, Webhook } from 'lucide-react';
import { api } from '../api/client';
import { GlassCard, StatusBadge } from '../components/ui/Badges';

export function WebhooksPage() {
  const qc = useQueryClient();
  const { data: events = [] } = useQuery({
    queryKey: ['webhook-events'],
    queryFn: api.getWebhookEvents,
    refetchInterval: 5000,
  });

  const [slug, setSlug] = useState('orders-hub');
  const [idemKey, setIdemKey] = useState(`evt_${Date.now()}`);
  const [payloadText, setPayloadText] = useState(
    JSON.stringify(
      {
        event_type: 'order.refund_requested',
        customer_email: 'sarah.chen@acmecorp.io',
        order_id: 'ORD-90210',
        amount: 1450,
        request_text: 'Webhook refund request for ORD-90210 ($1450)',
      },
      null,
      2,
    ),
  );
  const [notice, setNotice] = useState<string | null>(null);

  const sendMut = useMutation({
    mutationFn: () => api.sendTestWebhook(slug, JSON.parse(payloadText), idemKey),
    onSuccess: (ev) => {
      setNotice(`Webhook status: ${ev.delivery_status} (idempotency key: ${ev.idempotency_key})`);
      qc.invalidateQueries({ queryKey: ['webhook-events'] });
      qc.invalidateQueries({ queryKey: ['executions'] });
      qc.invalidateQueries({ queryKey: ['approvals'] });
    },
  });

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-semibold tracking-tight text-white">Webhook Event Center</h1>
        <p className="text-sm text-slate-400">
          Receive external webhook events, verify HMAC signatures, enforce idempotency keys, and trigger workflows.
        </p>
      </div>

      <GlassCard className="p-5 space-y-4">
        <div className="flex flex-col gap-3 sm:flex-row sm:items-center">
          <div className="flex-1">
            <label className="text-xs text-slate-400">Target Webhook Endpoint</label>
            <div className="mt-1 flex items-center gap-2 rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 font-mono text-xs text-cyan-300">
              <Webhook className="h-4 w-4 shrink-0" />
              <span>POST /api/webhooks/{slug}</span>
            </div>
          </div>
          <div>
            <label className="text-xs text-slate-400">Integration Slug</label>
            <input
              value={slug}
              onChange={(e) => setSlug(e.target.value)}
              className="mt-1 w-full rounded-lg border border-slate-700 bg-slate-900 px-3 py-2 text-sm text-white"
            />
          </div>
          <div>
            <label className="text-xs text-slate-400">X-Idempotency-Key</label>
            <input
              value={idemKey}
              onChange={(e) => setIdemKey(e.target.value)}
              className="mt-1 w-full rounded-lg border border-slate-700 bg-slate-900 px-3 py-2 text-sm font-mono text-white"
            />
          </div>
        </div>

        <textarea
          rows={5}
          value={payloadText}
          onChange={(e) => setPayloadText(e.target.value)}
          className="w-full rounded-lg border border-slate-700 bg-slate-950 p-3 font-mono text-xs text-slate-200"
        />

        <div className="flex items-center justify-between">
          <button
            onClick={() => setIdemKey(`evt_${Date.now()}`)}
            className="text-xs text-slate-400 hover:text-white underline"
          >
            Generate new idempotency key (keep same key to test duplicate suppression)
          </button>
          <button
            onClick={() => sendMut.mutate()}
            disabled={sendMut.isPending}
            className="inline-flex items-center gap-2 rounded-lg bg-purple-600 px-4 py-2 text-sm font-medium text-white hover:bg-purple-500"
          >
            <Send className="h-4 w-4" /> Send Webhook Event
          </button>
        </div>

        {notice && (
          <div className="rounded-lg border border-cyan-500/30 bg-cyan-500/10 px-3 py-2 text-xs text-cyan-200">
            {notice}
          </div>
        )}
      </GlassCard>

      <GlassCard className="overflow-hidden">
        <div className="border-b border-slate-800 px-5 py-3.5">
          <h2 className="text-sm font-semibold text-white">Event Delivery Log</h2>
        </div>
        <div className="overflow-x-auto">
          <table className="w-full text-left text-sm">
            <thead className="bg-slate-900/70 text-xs uppercase text-slate-400">
              <tr>
                <th className="px-4 py-3">Integration</th>
                <th className="px-4 py-3">Event Type</th>
                <th className="px-4 py-3">Idempotency Key</th>
                <th className="px-4 py-3">Status</th>
                <th className="px-4 py-3">Received</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-800/80">
              {events.length === 0 ? (
                <tr>
                  <td colSpan={5} className="px-4 py-8 text-center text-slate-500">
                    No webhook events received yet.
                  </td>
                </tr>
              ) : (
                events.map((ev) => (
                  <tr key={ev.id} className="hover:bg-slate-900/40">
                    <td className="px-4 py-3 font-mono text-xs text-cyan-300">{ev.integration_slug}</td>
                    <td className="px-4 py-3 text-slate-200">{ev.event_type}</td>
                    <td className="px-4 py-3 font-mono text-xs text-slate-400">{ev.idempotency_key}</td>
                    <td className="px-4 py-3"><StatusBadge status={ev.delivery_status} /></td>
                    <td className="px-4 py-3 text-xs text-slate-400">{new Date(ev.received_at).toLocaleString()}</td>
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
