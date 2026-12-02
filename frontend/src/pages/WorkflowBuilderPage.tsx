import { useCallback, useEffect, useState } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import {
  addEdge,
  Background,
  Controls,
  MiniMap,
  ReactFlow,
  useEdgesState,
  useNodesState,
  type Connection,
  type Edge,
  type Node,
} from '@xyflow/react';
import '@xyflow/react/dist/style.css';
import { Play, Plus, Save, Sparkles } from 'lucide-react';
import { api } from '../api/client';
import { GlassCard, StatusBadge } from '../components/ui/Badges';
import type { Workflow, WorkflowExecution, WorkflowNodeType } from '../types';

const NODE_COLORS: Record<WorkflowNodeType, string> = {
  trigger: 'border-cyan-500/60 bg-cyan-950/50 text-cyan-200',
  ai_classification: 'border-purple-500/60 bg-purple-950/50 text-purple-200',
  database_lookup: 'border-blue-500/60 bg-blue-950/50 text-blue-200',
  api_request: 'border-indigo-500/60 bg-indigo-950/50 text-indigo-200',
  condition: 'border-amber-500/60 bg-amber-950/50 text-amber-200',
  data_transformation: 'border-teal-500/60 bg-teal-950/50 text-teal-200',
  approval: 'border-rose-500/60 bg-rose-950/50 text-rose-200',
  notification: 'border-emerald-500/60 bg-emerald-950/50 text-emerald-200',
  end: 'border-slate-500/60 bg-slate-900 text-slate-200',
};

const PALETTE: Array<{ type: WorkflowNodeType; label: string }> = [
  { type: 'trigger', label: 'Trigger' },
  { type: 'ai_classification', label: 'AI Classification' },
  { type: 'database_lookup', label: 'Database Lookup' },
  { type: 'api_request', label: 'API Request' },
  { type: 'condition', label: 'Condition' },
  { type: 'data_transformation', label: 'Data Transform' },
  { type: 'approval', label: 'Human Approval' },
  { type: 'notification', label: 'Notification' },
  { type: 'end', label: 'End' },
];

export function WorkflowBuilderPage() {
  const qc = useQueryClient();
  const { data: workflows = [] } = useQuery({ queryKey: ['workflows'], queryFn: api.getWorkflows });

  const [selectedWfId, setSelectedWfId] = useState<string>('');
  const [nodes, setNodes, onNodesChange] = useNodesState<Node>([]);
  const [edges, setEdges, onEdgesChange] = useEdgesState<Edge>([]);
  const [selectedNode, setSelectedNode] = useState<Node | null>(null);
  const [lastExecution, setLastExecution] = useState<WorkflowExecution | null>(null);
  const [payloadText, setPayloadText] = useState(
    JSON.stringify(
      {
        customer_email: 'sarah.chen@acmecorp.io',
        order_id: 'ORD-90210',
        amount: 1450,
        request_text: 'Please process a refund for damaged order ORD-90210 ($1450) for Sarah Chen.',
      },
      null,
      2,
    ),
  );
  const [banner, setBanner] = useState<string | null>(null);

  const activeWorkflow: Workflow | undefined =
    workflows.find((w) => w.id === selectedWfId) || workflows[0];

  useEffect(() => {
    if (!activeWorkflow) return;
    setSelectedWfId(activeWorkflow.id);

    const stepStatusMap: Record<string, string> = {};
    if (lastExecution && lastExecution.workflow_id === activeWorkflow.id) {
      for (const s of lastExecution.steps) {
        stepStatusMap[s.node_key] = s.status;
      }
    }

    setNodes(
      activeWorkflow.nodes.map((n) => {
        const st = stepStatusMap[n.node_key];
        const ring =
          st === 'completed'
            ? 'ring-2 ring-emerald-400'
            : st === 'waiting_approval'
            ? 'ring-2 ring-amber-400 animate-pulse'
            : st === 'failed'
            ? 'ring-2 ring-rose-500'
            : '';
        return {
          id: n.node_key,
          position: { x: n.position_x, y: n.position_y },
          data: { label: `${n.label}`, nodeType: n.node_type, config: n.config, stepStatus: st },
          className: `px-3.5 py-2.5 border text-xs font-medium shadow-md min-w-[165px] ${
            NODE_COLORS[n.node_type] || NODE_COLORS.end
          } ${ring}`,
        };
      }),
    );

    setEdges(
      activeWorkflow.connections.map((c) => ({
        id: c.edge_key,
        source: c.source_node_key,
        target: c.target_node_key,
        label: c.condition_label || undefined,
        animated: Boolean(lastExecution && lastExecution.workflow_id === activeWorkflow.id),
        style: { stroke: c.condition_label === 'false' ? '#64748b' : '#8b5cf6', strokeWidth: 2 },
      })),
    );
  }, [activeWorkflow, lastExecution, setNodes, setEdges]);

  const onConnect = useCallback(
    (params: Connection) =>
      setEdges((eds) =>
        addEdge({ ...params, animated: true, style: { stroke: '#8b5cf6', strokeWidth: 2 } }, eds),
      ),
    [setEdges],
  );

  const saveMut = useMutation({
    mutationFn: () => {
      if (!activeWorkflow) throw new Error('No workflow selected');
      return api.updateWorkflow(activeWorkflow.id, {
        nodes: nodes.map((n) => ({
          node_key: n.id,
          node_type: (n.data.nodeType as WorkflowNodeType) || 'api_request',
          label: String(n.data.label || n.id),
          position_x: n.position.x,
          position_y: n.position.y,
          config: (n.data.config as Record<string, unknown>) || {},
        })),
        connections: edges.map((e) => ({
          edge_key: e.id,
          source_node_key: e.source,
          target_node_key: e.target,
          condition_label: e.label ? String(e.label) : null,
        })),
      });
    },
    onSuccess: () => {
      setBanner('Workflow saved to database.');
      qc.invalidateQueries({ queryKey: ['workflows'] });
    },
  });

  const executeMut = useMutation({
    mutationFn: () => {
      if (!activeWorkflow) throw new Error('No workflow selected');
      const parsed = JSON.parse(payloadText);
      return api.executeWorkflow(activeWorkflow.id, parsed, 'visual_builder');
    },
    onSuccess: (exec) => {
      setLastExecution(exec);
      setBanner(`Execution ${exec.id.slice(0, 8)} status: ${exec.status}`);
      qc.invalidateQueries({ queryKey: ['executions'] });
      qc.invalidateQueries({ queryKey: ['approvals'] });
      qc.invalidateQueries({ queryKey: ['metrics'] });
    },
    onError: (err: Error) => setBanner(`Execution error: ${err.message}`),
  });

  const addNode = (type: WorkflowNodeType, label: string) => {
    const id = `n_${Date.now().toString().slice(-4)}`;
    const newNode: Node = {
      id,
      position: { x: 180 + nodes.length * 40, y: 120 + (nodes.length % 3) * 60 },
      data: { label, nodeType: type, config: {} },
      className: `px-3.5 py-2.5 border text-xs font-medium shadow-md min-w-[165px] ${NODE_COLORS[type]}`,
    };
    setNodes((nds) => [...nds, newNode]);
  };

  return (
    <div className="space-y-4">
      <div className="flex flex-col gap-3 lg:flex-row lg:items-center lg:justify-between">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight text-white">Visual Workflow Builder</h1>
          <p className="text-sm text-slate-400">
            Drag nodes, connect branches, configure actions, and execute live orchestration runs.
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <select
            value={activeWorkflow?.id || ''}
            onChange={(e) => {
              setSelectedWfId(e.target.value);
              setLastExecution(null);
            }}
            className="rounded-lg border border-slate-700 bg-slate-900 px-3 py-2 text-sm text-white"
          >
            {workflows.map((w) => (
              <option key={w.id} value={w.id}>
                {w.name} (v{w.version})
              </option>
            ))}
          </select>
          <button
            onClick={() => saveMut.mutate()}
            disabled={saveMut.isPending}
            className="inline-flex items-center gap-1.5 rounded-lg border border-slate-700 bg-slate-800 px-3.5 py-2 text-sm font-medium text-white hover:bg-slate-700"
          >
            <Save className="h-4 w-4" /> Save
          </button>
          <button
            onClick={() => executeMut.mutate()}
            disabled={executeMut.isPending}
            className="inline-flex items-center gap-1.5 rounded-lg bg-gradient-to-r from-purple-600 to-cyan-600 px-4 py-2 text-sm font-medium text-white hover:opacity-95"
          >
            <Play className="h-4 w-4" /> {executeMut.isPending ? 'Running...' : 'Execute Workflow'}
          </button>
        </div>
      </div>

      {banner && (
        <div className="flex items-center justify-between rounded-lg border border-purple-500/30 bg-purple-500/10 px-4 py-2.5 text-sm text-purple-200">
          <span>{banner}</span>
          <button onClick={() => setBanner(null)} className="text-xs underline">Close</button>
        </div>
      )}

      <div className="flex flex-wrap gap-2">
        {PALETTE.map((item) => (
          <button
            key={item.type}
            onClick={() => addNode(item.type, item.label)}
            className="inline-flex items-center gap-1 rounded-lg border border-slate-800 bg-slate-900/90 px-2.5 py-1.5 text-xs text-slate-300 hover:border-purple-500/50 hover:text-white transition"
          >
            <Plus className="h-3 w-3 text-cyan-400" /> {item.label}
          </button>
        ))}
      </div>

      <div className="grid grid-cols-1 gap-4 lg:grid-cols-4">
        <GlassCard className="h-[520px] overflow-hidden lg:col-span-3">
          <ReactFlow
            nodes={nodes}
            edges={edges}
            onNodesChange={onNodesChange}
            onEdgesChange={onEdgesChange}
            onConnect={onConnect}
            onNodeClick={(_, node) => setSelectedNode(node)}
            fitView
          >
            <Background color="#1e293b" gap={20} />
            <Controls />
            <MiniMap nodeColor="#6366f1" maskColor="rgba(9,11,16,0.7)" />
          </ReactFlow>
        </GlassCard>

        <GlassCard className="p-4 space-y-4 overflow-y-auto max-h-[520px]">
          <div>
            <h3 className="text-sm font-semibold text-white flex items-center gap-1.5">
              <Sparkles className="h-4 w-4 text-purple-400" /> Execution Payload
            </h3>
            <textarea
              rows={7}
              value={payloadText}
              onChange={(e) => setPayloadText(e.target.value)}
              className="mt-2 w-full rounded-lg border border-slate-700 bg-slate-950 p-2.5 font-mono text-xs text-slate-200"
            />
          </div>

          {selectedNode && (
            <div className="border-t border-slate-800 pt-3 space-y-2">
              <h3 className="text-xs font-semibold uppercase tracking-wider text-cyan-400">Selected Node</h3>
              <input
                value={String(selectedNode.data.label)}
                onChange={(e) => {
                  const val = e.target.value;
                  setSelectedNode({ ...selectedNode, data: { ...selectedNode.data, label: val } });
                  setNodes((nds) =>
                    nds.map((n) => (n.id === selectedNode.id ? { ...n, data: { ...n.data, label: val } } : n)),
                  );
                }}
                className="w-full rounded-lg border border-slate-700 bg-slate-900 px-2.5 py-1.5 text-xs text-white"
              />
              <p className="text-[11px] font-mono text-slate-400">
                Type: {String(selectedNode.data.nodeType)} · Key: {selectedNode.id}
              </p>
            </div>
          )}

          {lastExecution && (
            <div className="border-t border-slate-800 pt-3 space-y-2">
              <div className="flex items-center justify-between">
                <span className="text-xs font-semibold text-white">Latest Run</span>
                <StatusBadge status={lastExecution.status} />
              </div>
              <div className="space-y-1.5">
                {lastExecution.steps.map((s) => (
                  <div key={s.id} className="flex items-center justify-between rounded bg-slate-900/80 px-2.5 py-1.5 text-xs">
                    <span className="truncate text-slate-300">{s.node_label}</span>
                    <StatusBadge status={s.status} />
                  </div>
                ))}
              </div>
            </div>
          )}
        </GlassCard>
      </div>
    </div>
  );
}
