import { useState, useEffect, useCallback } from 'react';
import {
  Download,
  Settings,
  Terminal,
  AlertTriangle,
  Monitor,
  Cpu,
  HardDrive,
  MemoryStick,
} from 'lucide-react';
import { fetchApi } from '@/utils/api';
import type { Agent, AgentStats, PaginatedResponse, AgentStatus, AgentPlatform } from '@/types';
import DataTable, { type Column } from '@/components/common/DataTable';
import Badge from '@/components/common/Badge';
import StatusBadge from '@/components/common/StatusBadge';
import Modal from '@/components/common/Modal';
import SearchInput from '@/components/common/SearchInput';
import Pagination from '@/components/common/Pagination';
import LoadingSpinner from '@/components/common/LoadingSpinner';
import { format, parseISO } from 'date-fns';

const STATUSES: AgentStatus[] = ['online', 'offline', 'error'];
const PLATFORMS: AgentPlatform[] = ['linux', 'windows'];

function MetricBar({ label, value, icon }: { label: string; value: number; icon: React.ReactNode }) {
  const color = value > 90 ? 'bg-red-500' : value > 70 ? 'bg-yellow-500' : 'bg-green-500';
  const textColor = value > 90 ? 'text-red-400' : value > 70 ? 'text-yellow-400' : 'text-green-400';
  return (
    <div className="rounded-lg bg-gray-800/50 p-4">
      <div className="flex items-center gap-2 mb-2">
        {icon}
        <span className="text-xs text-gray-400 uppercase font-semibold">{label}</span>
        <span className={`ml-auto text-sm font-bold ${textColor}`}>{value.toFixed(1)}%</span>
      </div>
      <div className="w-full h-2 bg-gray-700 rounded-full overflow-hidden">
        <div className={`h-full rounded-full transition-all ${color}`} style={{ width: `${value}%` }} />
      </div>
    </div>
  );
}

export default function AgentsPage() {
  const [agents, setAgents] = useState<Agent[]>([]);
  const [stats, setStats] = useState<AgentStats | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [search, setSearch] = useState('');
  const [page, setPage] = useState(1);
  const [totalPages, setTotalPages] = useState(1);
  const [totalItems, setTotalItems] = useState(0);
  const [filterStatus, setFilterStatus] = useState<AgentStatus | ''>('');
  const [filterPlatform, setFilterPlatform] = useState<AgentPlatform | ''>('');

  const [detailAgent, setDetailAgent] = useState<Agent | null>(null);
  const [detailLoading, setDetailLoading] = useState(false);
  const [configText, setConfigText] = useState('');
  const [configSaving, setConfigSaving] = useState(false);
  const [showInstall, setShowInstall] = useState(false);

  const pageSize = 20;

  const fetchAgents = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const params: Record<string, string | number | boolean | undefined> = { page, page_size: pageSize };
      if (search) params.search = search;
      if (filterStatus) params.status = filterStatus;
      if (filterPlatform) params.platform = filterPlatform;
      const data = await fetchApi.get<PaginatedResponse<Agent>>('/agents', params);
      setAgents(data.items);
      setTotalPages(data.total_pages);
      setTotalItems(data.total);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to load agents');
    } finally {
      setLoading(false);
    }
  }, [page, search, filterStatus, filterPlatform]);

  const fetchStats = useCallback(async () => {
    try { setStats(await fetchApi.get<AgentStats>('/agents/stats')); } catch {}
  }, []);

  useEffect(() => { fetchAgents(); }, [fetchAgents]);
  useEffect(() => { fetchStats(); }, [fetchStats]);
  useEffect(() => { setPage(1); }, [search, filterStatus, filterPlatform]);

  const openDetail = async (agent: Agent) => {
    setDetailAgent(agent);
    setDetailLoading(true);
    try {
      const full = await fetchApi.get<Agent>(`/agents/${agent.id}`);
      setDetailAgent(full);
      setConfigText(full.config ? JSON.stringify(full.config, null, 2) : '{}');
    } catch {
    } finally {
      setDetailLoading(false);
    }
  };

  const saveConfig = async () => {
    if (!detailAgent) return;
    setConfigSaving(true);
    try {
      const parsed = JSON.parse(configText);
      await fetchApi.put(`/agents/${detailAgent.id}/config`, parsed);
      setDetailAgent((prev) => prev ? { ...prev, config: parsed } : prev);
    } catch {
    } finally {
      setConfigSaving(false);
    }
  };

  const formatTime = (ts: string) => {
    try { return format(parseISO(ts), 'MMM d, HH:mm'); } catch { return ts; }
  };

  const columns: Column<Agent>[] = [
    {
      key: 'id',
      header: 'Agent ID',
      render: (a) => <span className="font-mono text-xs text-gray-400">{a.id.slice(0, 8)}</span>,
    },
    {
      key: 'hostname',
      header: 'Asset',
      sortable: true,
      render: (a) => <span className="text-gray-200 font-medium">{a.hostname}</span>,
    },
    {
      key: 'platform',
      header: 'Platform',
      sortable: true,
      render: (a) => (
        <Badge variant={a.platform === 'linux' ? 'warning' : 'info'}>
          {a.platform}
        </Badge>
      ),
    },
    {
      key: 'version',
      header: 'Version',
      render: (a) => <span className="text-xs text-gray-400 font-mono">{a.version}</span>,
    },
    {
      key: 'status',
      header: 'Status',
      sortable: true,
      render: (a) => (
        <div className="flex items-center gap-2">
          <span className={`w-2 h-2 rounded-full ${
            a.status === 'online' ? 'bg-green-500' : a.status === 'error' ? 'bg-red-500' : 'bg-gray-500'
          }`} />
          <StatusBadge status={a.status} />
        </div>
      ),
    },
    {
      key: 'cpu_usage',
      header: 'CPU',
      sortable: true,
      render: (a) => (
        <span className={`text-xs font-mono ${a.cpu_usage > 90 ? 'text-red-400' : a.cpu_usage > 70 ? 'text-yellow-400' : 'text-gray-400'}`}>
          {a.cpu_usage.toFixed(1)}%
        </span>
      ),
    },
    {
      key: 'ram_usage',
      header: 'RAM',
      sortable: true,
      render: (a) => (
        <span className={`text-xs font-mono ${a.ram_usage > 90 ? 'text-red-400' : a.ram_usage > 70 ? 'text-yellow-400' : 'text-gray-400'}`}>
          {a.ram_usage.toFixed(1)}%
        </span>
      ),
    },
    {
      key: 'disk_usage',
      header: 'Disk',
      sortable: true,
      render: (a) => (
        <span className={`text-xs font-mono ${a.disk_usage > 90 ? 'text-red-400' : a.disk_usage > 70 ? 'text-yellow-400' : 'text-gray-400'}`}>
          {a.disk_usage.toFixed(1)}%
        </span>
      ),
    },
    {
      key: 'last_heartbeat',
      header: 'Last Heartbeat',
      sortable: true,
      render: (a) => <span className="text-xs text-gray-400 whitespace-nowrap">{formatTime(a.last_heartbeat)}</span>,
    },
  ];

  return (
    <div className="p-6 space-y-6">
      {stats && (
        <div className="grid grid-cols-2 sm:grid-cols-4 gap-4">
          <div className="rounded-xl border border-gray-800 bg-gray-900 p-4 text-center">
            <p className="text-2xl font-bold text-green-400">{stats.online}</p>
            <p className="text-xs text-gray-500 mt-1">Online</p>
          </div>
          <div className="rounded-xl border border-gray-800 bg-gray-900 p-4 text-center">
            <p className="text-2xl font-bold text-gray-500">{stats.offline}</p>
            <p className="text-xs text-gray-500 mt-1">Offline</p>
          </div>
          <div className="rounded-xl border border-gray-800 bg-gray-900 p-4 text-center">
            <p className="text-2xl font-bold text-red-400">{stats.error}</p>
            <p className="text-xs text-gray-500 mt-1">Error</p>
          </div>
          <div className="rounded-xl border border-gray-800 bg-gray-900 p-4">
            <p className="text-xs text-gray-500 uppercase font-semibold mb-2">By Platform</p>
            <div className="flex gap-3">
              {Object.entries(stats.by_platform).map(([platform, count]) => (
                <span key={platform} className="text-sm text-gray-300">
                  <span className="text-gray-500 capitalize">{platform}:</span> <span className="font-semibold">{count}</span>
                </span>
              ))}
            </div>
          </div>
        </div>
      )}

      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div className="flex items-center gap-3">
          <h1 className="text-2xl font-bold text-gray-100">Agents</h1>
        </div>
        <div className="flex flex-wrap items-center gap-3">
          <select
            value={filterStatus}
            onChange={(e) => setFilterStatus(e.target.value as AgentStatus | '')}
            className="px-3 py-2 text-sm bg-gray-800 border border-gray-700 rounded-lg text-gray-200 focus:ring-2 focus:ring-blue-500/40 focus:outline-none"
          >
            <option value="">All status</option>
            {STATUSES.map((s) => <option key={s} value={s}>{s}</option>)}
          </select>
          <select
            value={filterPlatform}
            onChange={(e) => setFilterPlatform(e.target.value as AgentPlatform | '')}
            className="px-3 py-2 text-sm bg-gray-800 border border-gray-700 rounded-lg text-gray-200 focus:ring-2 focus:ring-blue-500/40 focus:outline-none"
          >
            <option value="">All platforms</option>
            {PLATFORMS.map((p) => <option key={p} value={p}>{p}</option>)}
          </select>
          <SearchInput value={search} onChange={setSearch} placeholder="Search agents..." className="w-56" />
          <button
            onClick={() => setShowInstall(true)}
            className="flex items-center gap-2 px-4 py-2 text-sm font-medium bg-gray-800 text-gray-300 border border-gray-700 rounded-lg hover:bg-gray-700 transition-colors"
          >
            <Download size={16} />
            Install
          </button>
        </div>
      </div>

      {error && !loading && (
        <div className="rounded-xl border border-red-500/30 bg-red-500/10 p-4 text-center">
          <p className="text-red-400 text-sm">{error}</p>
          <button onClick={fetchAgents} className="mt-2 text-xs text-red-300 underline">Retry</button>
        </div>
      )}

      <DataTable
        columns={columns}
        data={agents}
        loading={loading}
        getRowId={(a) => a.id}
        onRowClick={openDetail}
        emptyTitle="No agents found"
        emptyDescription="No agents registered or matching your filters."
      />

      <Pagination page={page} totalPages={totalPages} onPageChange={setPage} totalItems={totalItems} />

      <Modal
        open={!!detailAgent}
        onClose={() => setDetailAgent(null)}
        title={detailAgent ? `Agent: ${detailAgent.hostname}` : 'Agent Detail'}
        size="xl"
      >
        {detailLoading ? (
          <LoadingSpinner label="Loading agent details..." />
        ) : detailAgent && (
          <div className="space-y-6">
            <div className="grid grid-cols-2 md:grid-cols-4 gap-4 text-sm">
              <div>
                <span className="text-xs text-gray-500 uppercase">Agent ID</span>
                <p className="font-mono text-gray-300 mt-0.5">{detailAgent.id}</p>
              </div>
              <div>
                <span className="text-xs text-gray-500 uppercase">Platform</span>
                <p className="text-gray-300 mt-0.5 capitalize">{detailAgent.platform}</p>
              </div>
              <div>
                <span className="text-xs text-gray-500 uppercase">Version</span>
                <p className="text-gray-300 mt-0.5 font-mono">{detailAgent.version}</p>
              </div>
              <div>
                <span className="text-xs text-gray-500 uppercase">Status</span>
                <div className="flex items-center gap-2 mt-0.5">
                  <span className={`w-2 h-2 rounded-full ${detailAgent.status === 'online' ? 'bg-green-500' : detailAgent.status === 'error' ? 'bg-red-500' : 'bg-gray-500'}`} />
                  <StatusBadge status={detailAgent.status} />
                </div>
              </div>
              <div>
                <span className="text-xs text-gray-500 uppercase">Last Heartbeat</span>
                <p className="text-gray-300 mt-0.5">{formatTime(detailAgent.last_heartbeat)}</p>
              </div>
              <div>
                <span className="text-xs text-gray-500 uppercase">Installed</span>
                <p className="text-gray-300 mt-0.5">{formatTime(detailAgent.installed_at)}</p>
              </div>
            </div>

            <div>
              <span className="text-xs text-gray-500 uppercase font-semibold">System Metrics</span>
              <div className="mt-2 grid grid-cols-1 sm:grid-cols-3 gap-3">
                <MetricBar label="CPU" value={detailAgent.cpu_usage} icon={<Cpu size={14} className="text-blue-400" />} />
                <MetricBar label="RAM" value={detailAgent.ram_usage} icon={<MemoryStick size={14} className="text-purple-400" />} />
                <MetricBar label="Disk" value={detailAgent.disk_usage} icon={<HardDrive size={14} className="text-orange-400" />} />
              </div>
            </div>

            <div>
              <div className="flex items-center justify-between mb-2">
                <span className="text-xs text-gray-500 uppercase font-semibold">Config</span>
                <button
                  onClick={saveConfig}
                  disabled={configSaving}
                  className="flex items-center gap-1.5 px-3 py-1 text-xs font-medium bg-blue-600 text-white rounded-lg hover:bg-blue-700 disabled:opacity-50 transition-colors"
                >
                  <Settings size={12} />
                  {configSaving ? 'Saving...' : 'Save'}
                </button>
              </div>
              <textarea
                rows={8}
                value={configText}
                onChange={(e) => setConfigText(e.target.value)}
                className="w-full px-3 py-2 text-xs font-mono bg-gray-800 border border-gray-700 rounded-lg text-gray-300 focus:ring-2 focus:ring-blue-500/40 focus:outline-none resize-none"
              />
            </div>

            {detailAgent.command_history && detailAgent.command_history.length > 0 && (
              <div>
                <span className="text-xs text-gray-500 uppercase font-semibold">Command History</span>
                <div className="mt-2 space-y-1.5 max-h-60 overflow-y-auto">
                  {detailAgent.command_history.map((cmd) => (
                    <div key={cmd.id} className="p-2 bg-gray-800/50 rounded-lg">
                      <div className="flex items-center gap-2">
                        <Terminal size={12} className="text-gray-500" />
                        <code className="text-xs text-gray-300 flex-1">{cmd.command}</code>
                        <Badge variant={cmd.status === 'completed' ? 'success' : cmd.status === 'failed' ? 'danger' : 'default'}>
                          {cmd.status}
                        </Badge>
                      </div>
                      {cmd.output && (
                        <pre className="mt-1 text-[10px] text-gray-500 overflow-x-auto max-h-16 overflow-y-auto">{cmd.output}</pre>
                      )}
                    </div>
                  ))}
                </div>
              </div>
            )}
          </div>
        )}
      </Modal>

      <Modal
        open={showInstall}
        onClose={() => setShowInstall(false)}
        title="Install Agent"
        size="lg"
      >
        <div className="space-y-4">
          <div className="rounded-lg bg-gray-800/50 p-4">
            <h4 className="text-sm font-semibold text-gray-200 mb-2">Linux</h4>
            <pre className="text-xs text-gray-300 font-mono bg-gray-900 rounded-lg p-3 overflow-x-auto">
              {`curl -sSL https://your-litesoc.example.com/agent/install.sh | bash -s -- --token YOUR_TOKEN`}
            </pre>
          </div>
          <div className="rounded-lg bg-gray-800/50 p-4">
            <h4 className="text-sm font-semibold text-gray-200 mb-2">Windows</h4>
            <pre className="text-xs text-gray-300 font-mono bg-gray-900 rounded-lg p-3 overflow-x-auto">
              {`Invoke-WebRequest -Uri "https://your-litesoc.example.com/agent/install.ps1" -OutFile install.ps1\n.\\install.ps1 -Token YOUR_TOKEN`}
            </pre>
          </div>
          <p className="text-xs text-gray-500">
            Replace YOUR_TOKEN with the registration token from your Settings page.
          </p>
        </div>
      </Modal>
    </div>
  );
}
