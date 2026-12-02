import React, { useEffect, useState } from 'react';
import { QueryClient, QueryClientProvider, useQuery } from '@tanstack/react-query';
import { AnimatePresence, motion } from 'framer-motion';
import {
  Activity,
  Bot,
  History,
  LayoutDashboard,
  LogOut,
  Menu,
  PlugZap,
  Settings,
  ShieldCheck,
  Webhook,
  Workflow,
  X,
} from 'lucide-react';
import { api, getStoredToken, setStoredToken } from './api/client';
import { GlassCard } from './components/ui/Badges';
import { AgentPage } from './pages/AgentPage';
import { ApprovalsPage } from './pages/ApprovalsPage';
import { ExecutionsPage } from './pages/ExecutionsPage';
import { IntegrationsPage } from './pages/IntegrationsPage';
import { MonitoringPage } from './pages/MonitoringPage';
import { OverviewPage } from './pages/OverviewPage';
import { SettingsPage } from './pages/SettingsPage';
import { WebhooksPage } from './pages/WebhooksPage';
import { WorkflowBuilderPage } from './pages/WorkflowBuilderPage';
import type { User } from './types';

const queryClient = new QueryClient();

const NAV_ITEMS = [
  { id: 'overview', label: 'Overview', icon: LayoutDashboard },
  { id: 'integrations', label: 'Integration Hub', icon: PlugZap },
  { id: 'workflows', label: 'Workflow Builder', icon: Workflow },
  { id: 'agent', label: 'AI Operations Agent', icon: Bot },
  { id: 'webhooks', label: 'Webhook Center', icon: Webhook },
  { id: 'approvals', label: 'Approval Center', icon: ShieldCheck },
  { id: 'executions', label: 'Execution History', icon: History },
  { id: 'monitoring', label: 'Monitoring', icon: Activity },
  { id: 'settings', label: 'Settings', icon: Settings },
];

function LoginScreen({ onLogin }: { onLogin: (user: User) => void }) {
  const [email, setEmail] = useState('admin@opsmesh.io');
  const [password, setPassword] = useState('admin123');
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setLoading(true);
    try {
      const res = await api.login(email, password);
      setStoredToken(res.access_token);
      onLogin(res.user);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Login failed');
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="min-h-screen bg-[#090B10] flex items-center justify-center p-4">
      <GlassCard className="w-full max-w-md p-8 space-y-6 border-slate-800">
        <div className="space-y-1.5 text-center">
          <div className="mx-auto flex h-12 w-12 items-center justify-center rounded-xl bg-gradient-to-br from-purple-600 to-cyan-500 text-white font-bold text-xl shadow-lg">
            OM
          </div>
          <h1 className="text-2xl font-semibold text-white tracking-tight">OpsMesh</h1>
          <p className="text-xs text-slate-400">
            Intelligent Multi-System Integration & Autonomous Workflow Platform
          </p>
        </div>

        <form onSubmit={handleSubmit} className="space-y-4">
          <div>
            <label className="text-xs font-medium text-slate-400">Enterprise Email</label>
            <input
              type="email"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              className="mt-1 w-full rounded-lg border border-slate-700 bg-slate-950 px-3.5 py-2.5 text-sm text-white focus:border-purple-500 focus:outline-none"
              required
            />
          </div>
          <div>
            <label className="text-xs font-medium text-slate-400">Password</label>
            <input
              type="password"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              className="mt-1 w-full rounded-lg border border-slate-700 bg-slate-950 px-3.5 py-2.5 text-sm text-white focus:border-purple-500 focus:outline-none"
              required
            />
          </div>
          {error && <p className="text-xs text-rose-400">{error}</p>}
          <button
            type="submit"
            disabled={loading}
            className="w-full rounded-lg bg-gradient-to-r from-purple-600 to-cyan-600 py-2.5 text-sm font-medium text-white hover:opacity-95 transition"
          >
            {loading ? 'Signing in...' : 'Sign In to OpsMesh'}
          </button>
        </form>

        <div className="rounded-lg border border-slate-800 bg-slate-900/60 p-3 text-xs text-slate-400">
          Demo credentials: <span className="font-mono text-slate-200">admin@opsmesh.io</span> /{' '}
          <span className="font-mono text-slate-200">admin123</span>
        </div>
      </GlassCard>
    </div>
  );
}

function DashboardShell({ user, onLogout }: { user: User; onLogout: () => void }) {
  const [activeTab, setActiveTab] = useState('overview');
  const [mobileOpen, setMobileOpen] = useState(false);

  const { data: approvals = [] } = useQuery({
    queryKey: ['approvals', 'pending'],
    queryFn: () => api.getApprovals('pending'),
    refetchInterval: 5000,
  });

  const renderPage = () => {
    switch (activeTab) {
      case 'overview':
        return <OverviewPage onNavigate={setActiveTab} />;
      case 'integrations':
        return <IntegrationsPage />;
      case 'workflows':
        return <WorkflowBuilderPage />;
      case 'agent':
        return <AgentPage onNavigate={setActiveTab} />;
      case 'webhooks':
        return <WebhooksPage />;
      case 'approvals':
        return <ApprovalsPage />;
      case 'executions':
        return <ExecutionsPage />;
      case 'monitoring':
        return <MonitoringPage />;
      case 'settings':
        return <SettingsPage user={user} />;
      default:
        return <OverviewPage onNavigate={setActiveTab} />;
    }
  };

  return (
    <div className="min-h-screen bg-[#090B10] text-slate-100 flex">
      {/* Sidebar */}
      <aside
        className={`fixed inset-y-0 left-0 z-40 w-64 border-r border-slate-800/80 bg-[#0C1018] flex flex-col justify-between transition-transform lg:static lg:translate-x-0 ${
          mobileOpen ? 'translate-x-0' : '-translate-x-full'
        }`}
      >
        <div>
          <div className="flex items-center justify-between px-5 py-5 border-b border-slate-800/80">
            <div className="flex items-center gap-2.5">
              <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-gradient-to-br from-purple-600 to-cyan-500 text-xs font-bold text-white">
                OM
              </div>
              <div>
                <span className="font-semibold text-white tracking-tight">OpsMesh</span>
                <span className="block text-[10px] uppercase tracking-widest text-cyan-400">Enterprise</span>
              </div>
            </div>
            <button onClick={() => setMobileOpen(false)} className="lg:hidden text-slate-400">
              <X className="h-5 w-5" />
            </button>
          </div>

          <nav className="p-3 space-y-1">
            {NAV_ITEMS.map((item) => {
              const Icon = item.icon;
              const active = activeTab === item.id;
              return (
                <button
                  key={item.id}
                  onClick={() => {
                    setActiveTab(item.id);
                    setMobileOpen(false);
                  }}
                  className={`w-full flex items-center justify-between rounded-lg px-3 py-2.5 text-sm font-medium transition ${
                    active
                      ? 'bg-gradient-to-r from-purple-600/20 to-cyan-600/10 text-white border border-purple-500/30'
                      : 'text-slate-400 hover:bg-slate-800/50 hover:text-slate-200'
                  }`}
                >
                  <span className="flex items-center gap-2.5">
                    <Icon className={`h-4 w-4 ${active ? 'text-cyan-400' : 'text-slate-500'}`} />
                    {item.label}
                  </span>
                  {item.id === 'approvals' && approvals.length > 0 && (
                    <span className="rounded-full bg-amber-500/20 px-2 py-0.5 text-[11px] font-semibold text-amber-300">
                      {approvals.length}
                    </span>
                  )}
                </button>
              );
            })}
          </nav>
        </div>

        <div className="border-t border-slate-800/80 p-4">
          <div className="flex items-center justify-between">
            <div className="truncate">
              <p className="truncate text-xs font-medium text-white">{user.full_name}</p>
              <p className="truncate text-[11px] text-slate-400">{user.email}</p>
            </div>
            <button
              onClick={onLogout}
              title="Sign out"
              className="rounded-lg p-2 text-slate-400 hover:bg-slate-800 hover:text-white"
            >
              <LogOut className="h-4 w-4" />
            </button>
          </div>
        </div>
      </aside>

      {/* Main Content */}
      <div className="flex-1 flex flex-col min-w-0">
        <header className="flex items-center justify-between border-b border-slate-800/80 bg-[#0C1018]/80 px-4 py-3 lg:hidden">
          <button onClick={() => setMobileOpen(true)} className="text-slate-300">
            <Menu className="h-5 w-5" />
          </button>
          <span className="font-semibold text-white">OpsMesh</span>
          <div className="w-5" />
        </header>

        <main className="flex-1 p-5 sm:p-7 overflow-y-auto">
          <AnimatePresence mode="wait">
            <motion.div
              key={activeTab}
              initial={{ opacity: 0, y: 6 }}
              animate={{ opacity: 1, y: 0 }}
              exit={{ opacity: 0, y: -6 }}
              transition={{ duration: 0.15 }}
            >
              {renderPage()}
            </motion.div>
          </AnimatePresence>
        </main>
      </div>
    </div>
  );
}

export function App() {
  const [user, setUser] = useState<User | null>(null);
  const [checking, setChecking] = useState(true);

  useEffect(() => {
    const token = getStoredToken();
    if (!token) {
      setChecking(false);
      return;
    }
    api
      .me()
      .then(setUser)
      .catch(() => setStoredToken(null))
      .finally(() => setChecking(false));
  }, []);

  if (checking) {
    return (
      <div className="min-h-screen bg-[#090B10] flex items-center justify-center text-sm text-slate-400">
        Initializing OpsMesh...
      </div>
    );
  }

  return (
    <QueryClientProvider client={queryClient}>
      {user ? (
        <DashboardShell
          user={user}
          onLogout={() => {
            setStoredToken(null);
            setUser(null);
          }}
        />
      ) : (
        <LoginScreen onLogin={setUser} />
      )}
    </QueryClientProvider>
  );
}

export default App;
