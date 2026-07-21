import { useState, useEffect, useCallback } from 'react';
import {
  Plus,
  Server,
  Laptop,
  MonitorSpeaker,
  Router,
  Shield,
  Printer,
  Cpu,
  HelpCircle,
} from 'lucide-react';
import { fetchApi } from '@/utils/api';
import type {
  Asset,
  AssetStats,
  PaginatedResponse,
  OSType,
  AssetType,
  Alert,
  LogEvent,
} from '@/types';
import DataTable, { type Column } from '@/components/common/DataTable';
import Badge from '@/components/common/Badge';
import Modal from '@/components/common/Modal';
import SearchInput from '@/components/common/SearchInput';
import Pagination from '@/components/common/Pagination';
import SeverityBadge from '@/components/common/SeverityBadge';
import LoadingSpinner from '@/components/common/LoadingSpinner';
import { format, parseISO } from 'date-fns';

const OS_TYPES: OSType[] = ['linux', 'windows', 'macos', 'other'];
const ASSET_TYPES: AssetType[] = ['workstation', 'server', 'router', 'switch', 'firewall', 'printer', 'iot', 'other'];

interface AssetForm {
  hostname: string;
  ip_address: string;
  mac_address: string;
  os_type: OSType;
  os_version: string;
  asset_type: AssetType;
  owner: string;
  department: string;
}

const emptyForm: AssetForm = {
  hostname: '',
  ip_address: '',
  mac_address: '',
  os_type: 'linux',
  os_version: '',
  asset_type: 'workstation',
  owner: '',
  department: '',
};

const osIcon = (os: OSType) => {
  switch (os) {
    case 'linux': return <Shield size={14} className="text-yellow-400" />;
    case 'windows': return <Laptop size={14} className="text-blue-400" />;
    case 'macos': return <MonitorSpeaker size={14} className="text-gray-400" />;
    default: return <HelpCircle size={14} className="text-gray-500" />;
  }
};

const assetTypeIcon = (t: AssetType) => {
  switch (t) {
    case 'server': return <Server size={14} />;
    case 'workstation': return <Laptop size={14} />;
    case 'router':
    case 'switch': return <Router size={14} />;
    case 'firewall': return <Shield size={14} />;
    case 'printer': return <Printer size={14} />;
    default: return <Cpu size={14} />;
  }
};

export default function AssetsPage() {
  const [assets, setAssets] = useState<Asset[]>([]);
  const [stats, setStats] = useState<AssetStats | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [search, setSearch] = useState('');
  const [page, setPage] = useState(1);
  const [totalPages, setTotalPages] = useState(1);
  const [totalItems, setTotalItems] = useState(0);
  const [filterOS, setFilterOS] = useState<OSType | ''>('');
  const [filterType, setFilterType] = useState<AssetType | ''>('');
  const [filterOnline, setFilterOnline] = useState<'all' | 'online' | 'offline'>('all');

  const [createOpen, setCreateOpen] = useState(false);
  const [editAsset, setEditAsset] = useState<Asset | null>(null);
  const [form, setForm] = useState<AssetForm>(emptyForm);
  const [formLoading, setFormLoading] = useState(false);

  const [detailAsset, setDetailAsset] = useState<Asset | null>(null);
  const [detailLoading, setDetailLoading] = useState(false);

  const pageSize = 20;

  const fetchAssets = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const params: Record<string, string | number | boolean | undefined> = { page, page_size: pageSize };
      if (search) params.search = search;
      if (filterOS) params.os_type = filterOS;
      if (filterType) params.asset_type = filterType;
      if (filterOnline !== 'all') params.is_online = filterOnline === 'online';

      const data = await fetchApi.get<PaginatedResponse<Asset>>('/assets', params);
      setAssets(data.items);
      setTotalPages(data.total_pages);
      setTotalItems(data.total);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to load assets');
    } finally {
      setLoading(false);
    }
  }, [page, search, filterOS, filterType, filterOnline]);

  const fetchStats = useCallback(async () => {
    try { setStats(await fetchApi.get<AssetStats>('/assets/stats')); } catch {}
  }, []);

  useEffect(() => { fetchAssets(); }, [fetchAssets]);
  useEffect(() => { fetchStats(); }, [fetchStats]);
  useEffect(() => { setPage(1); }, [search, filterOS, filterType, filterOnline]);

  const openCreate = () => { setEditAsset(null); setForm(emptyForm); setCreateOpen(true); };
  const openEdit = (a: Asset) => {
    setEditAsset(a);
    setForm({
      hostname: a.hostname,
      ip_address: a.ip_address,
      mac_address: a.mac_address ?? '',
      os_type: a.os_type,
      os_version: a.os_version ?? '',
      asset_type: a.asset_type,
      owner: a.owner ?? '',
      department: a.department ?? '',
    });
    setCreateOpen(true);
  };

  const submitForm = async () => {
    if (!form.hostname.trim() || !form.ip_address.trim()) return;
    setFormLoading(true);
    try {
      if (editAsset) {
        await fetchApi.put(`/assets/${editAsset.id}`, form);
      } else {
        await fetchApi.post('/assets', form);
      }
      setCreateOpen(false);
      fetchAssets();
      fetchStats();
    } catch {} finally { setFormLoading(false); }
  };

  const openDetail = async (asset: Asset) => {
    setDetailAsset(asset);
    setDetailLoading(true);
    try {
      const full = await fetchApi.get<Asset>(`/assets/${asset.id}`);
      setDetailAsset(full);
    } catch {} finally { setDetailLoading(false); }
  };

  const formatTime = (ts: string) => {
    try { return format(parseISO(ts), 'MMM d, HH:mm'); } catch { return ts; }
  };

  const columns: Column<Asset>[] = [
    {
      key: 'hostname',
      header: 'Hostname',
      sortable: true,
      render: (a) => (
        <div className="flex items-center gap-2">
          {assetTypeIcon(a.asset_type)}
          <span className="text-gray-200 font-medium">{a.hostname}</span>
        </div>
      ),
    },
    {
      key: 'ip_address',
      header: 'IP Address',
      sortable: true,
      render: (a) => <span className="font-mono text-xs text-gray-400">{a.ip_address}</span>,
    },
    {
      key: 'os_type',
      header: 'OS',
      sortable: true,
      render: (a) => (
        <div className="flex items-center gap-1.5">
          {osIcon(a.os_type)}
          <span className="text-gray-300 capitalize">{a.os_type}</span>
          {a.os_version && <span className="text-xs text-gray-500">{a.os_version}</span>}
        </div>
      ),
    },
    {
      key: 'asset_type',
      header: 'Type',
      render: (a) => <span className="text-gray-400 capitalize">{a.asset_type}</span>,
    },
    {
      key: 'owner',
      header: 'Owner',
      render: (a) => <span className="text-gray-400">{a.owner || '—'}</span>,
    },
    {
      key: 'department',
      header: 'Department',
      render: (a) => <span className="text-gray-400">{a.department || '—'}</span>,
    },
    {
      key: 'patch_status',
      header: 'Patches',
      render: (a) => {
        const v: Record<string, string> = {
          up_to_date: 'success',
          pending: 'warning',
          outdated: 'danger',
          unknown: 'default',
        };
        const l: Record<string, string> = {
          up_to_date: 'Up to date',
          pending: 'Pending',
          outdated: 'Outdated',
          unknown: 'Unknown',
        };
        return <Badge variant={(v[a.patch_status] ?? 'default') as 'success' | 'warning' | 'danger' | 'default'}>{l[a.patch_status] ?? a.patch_status}</Badge>;
      },
    },
    {
      key: 'is_online',
      header: 'Status',
      render: (a) => (
        <div className="flex items-center gap-2">
          <span className={`w-2 h-2 rounded-full ${a.is_online ? 'bg-green-500' : 'bg-gray-500'}`} />
          <span className="text-xs text-gray-400">{a.is_online ? 'Online' : 'Offline'}</span>
        </div>
      ),
    },
    {
      key: 'last_seen',
      header: 'Last Seen',
      sortable: true,
      render: (a) => <span className="text-xs text-gray-400 whitespace-nowrap">{formatTime(a.last_seen)}</span>,
    },
  ];

  return (
    <div className="p-6 space-y-6">
      {stats && (
        <div className="grid grid-cols-2 sm:grid-cols-4 gap-4">
          <div className="rounded-xl border border-gray-800 bg-gray-900 p-4 text-center">
            <p className="text-2xl font-bold text-gray-100">{stats.total}</p>
            <p className="text-xs text-gray-500 mt-1">Total Assets</p>
          </div>
          <div className="rounded-xl border border-gray-800 bg-gray-900 p-4 text-center">
            <p className="text-2xl font-bold text-green-400">{stats.online}</p>
            <p className="text-xs text-gray-500 mt-1">Online</p>
          </div>
          <div className="rounded-xl border border-gray-800 bg-gray-900 p-4 text-center">
            <p className="text-2xl font-bold text-gray-500">{stats.offline}</p>
            <p className="text-xs text-gray-500 mt-1">Offline</p>
          </div>
          <div className="rounded-xl border border-gray-800 bg-gray-900 p-4">
            <p className="text-xs text-gray-500 uppercase font-semibold mb-2">By Type</p>
            <div className="flex flex-wrap gap-1.5">
              {Object.entries(stats.by_type).map(([type, count]) => (
                count > 0 && (
                  <span key={type} className="text-[10px] px-1.5 py-0.5 bg-gray-800 text-gray-400 rounded capitalize">
                    {type}: {count}
                  </span>
                )
              ))}
            </div>
          </div>
        </div>
      )}

      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div className="flex items-center gap-3">
          <h1 className="text-2xl font-bold text-gray-100">Assets</h1>
        </div>
        <div className="flex flex-wrap items-center gap-3">
          <select
            value={filterOS}
            onChange={(e) => setFilterOS(e.target.value as OSType | '')}
            className="px-3 py-2 text-sm bg-gray-800 border border-gray-700 rounded-lg text-gray-200 focus:ring-2 focus:ring-blue-500/40 focus:outline-none"
          >
            <option value="">All OS</option>
            {OS_TYPES.map((o) => <option key={o} value={o}>{o}</option>)}
          </select>
          <select
            value={filterType}
            onChange={(e) => setFilterType(e.target.value as AssetType | '')}
            className="px-3 py-2 text-sm bg-gray-800 border border-gray-700 rounded-lg text-gray-200 focus:ring-2 focus:ring-blue-500/40 focus:outline-none"
          >
            <option value="">All types</option>
            {ASSET_TYPES.map((t) => <option key={t} value={t}>{t}</option>)}
          </select>
          <select
            value={filterOnline}
            onChange={(e) => setFilterOnline(e.target.value as 'all' | 'online' | 'offline')}
            className="px-3 py-2 text-sm bg-gray-800 border border-gray-700 rounded-lg text-gray-200 focus:ring-2 focus:ring-blue-500/40 focus:outline-none"
          >
            <option value="all">All status</option>
            <option value="online">Online</option>
            <option value="offline">Offline</option>
          </select>
          <SearchInput value={search} onChange={setSearch} placeholder="Search hostname, IP..." className="w-56" />
          <button
            onClick={openCreate}
            className="flex items-center gap-2 px-4 py-2 text-sm font-medium bg-blue-600 text-white rounded-lg hover:bg-blue-700 transition-colors"
          >
            <Plus size={16} />
            Register Asset
          </button>
        </div>
      </div>

      {error && !loading && (
        <div className="rounded-xl border border-red-500/30 bg-red-500/10 p-4 text-center">
          <p className="text-red-400 text-sm">{error}</p>
          <button onClick={fetchAssets} className="mt-2 text-xs text-red-300 underline">Retry</button>
        </div>
      )}

      <DataTable
        columns={columns}
        data={assets}
        loading={loading}
        getRowId={(a) => a.id}
        onRowClick={openDetail}
        emptyTitle="No assets found"
        emptyDescription="Register your first asset or adjust filters."
      />

      <Pagination page={page} totalPages={totalPages} onPageChange={setPage} totalItems={totalItems} />

      <Modal
        open={createOpen}
        onClose={() => setCreateOpen(false)}
        title={editAsset ? 'Edit Asset' : 'Register Asset'}
        size="lg"
        footer={
          <div className="flex gap-3">
            <button onClick={() => setCreateOpen(false)} className="px-4 py-2 text-sm text-gray-400 hover:text-gray-200 transition-colors">Cancel</button>
            <button
              onClick={submitForm}
              disabled={!form.hostname.trim() || !form.ip_address.trim() || formLoading}
              className="px-4 py-2 text-sm font-medium bg-blue-600 text-white rounded-lg hover:bg-blue-700 disabled:opacity-50 transition-colors"
            >
              {formLoading ? 'Saving...' : editAsset ? 'Save Changes' : 'Register'}
            </button>
          </div>
        }
      >
        <div className="space-y-4">
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
            <div>
              <label className="block text-xs font-semibold text-gray-400 uppercase mb-1.5">Hostname *</label>
              <input type="text" value={form.hostname} onChange={(e) => setForm((p) => ({ ...p, hostname: e.target.value }))} placeholder="e.g. web-server-01" className="w-full px-3 py-2 text-sm bg-gray-800 border border-gray-700 rounded-lg text-gray-200 placeholder-gray-500 focus:ring-2 focus:ring-blue-500/40 focus:outline-none" />
            </div>
            <div>
              <label className="block text-xs font-semibold text-gray-400 uppercase mb-1.5">IP Address *</label>
              <input type="text" value={form.ip_address} onChange={(e) => setForm((p) => ({ ...p, ip_address: e.target.value }))} placeholder="e.g. 192.168.1.100" className="w-full px-3 py-2 text-sm bg-gray-800 border border-gray-700 rounded-lg text-gray-200 placeholder-gray-500 focus:ring-2 focus:ring-blue-500/40 focus:outline-none font-mono" />
            </div>
            <div>
              <label className="block text-xs font-semibold text-gray-400 uppercase mb-1.5">MAC Address</label>
              <input type="text" value={form.mac_address} onChange={(e) => setForm((p) => ({ ...p, mac_address: e.target.value }))} placeholder="e.g. 00:1A:2B:3C:4D:5E" className="w-full px-3 py-2 text-sm bg-gray-800 border border-gray-700 rounded-lg text-gray-200 placeholder-gray-500 focus:ring-2 focus:ring-blue-500/40 focus:outline-none font-mono" />
            </div>
            <div>
              <label className="block text-xs font-semibold text-gray-400 uppercase mb-1.5">OS Type</label>
              <select value={form.os_type} onChange={(e) => setForm((p) => ({ ...p, os_type: e.target.value as OSType }))} className="w-full px-3 py-2 text-sm bg-gray-800 border border-gray-700 rounded-lg text-gray-200 focus:ring-2 focus:ring-blue-500/40 focus:outline-none">
                {OS_TYPES.map((o) => <option key={o} value={o}>{o}</option>)}
              </select>
            </div>
            <div>
              <label className="block text-xs font-semibold text-gray-400 uppercase mb-1.5">OS Version</label>
              <input type="text" value={form.os_version} onChange={(e) => setForm((p) => ({ ...p, os_version: e.target.value }))} placeholder="e.g. Ubuntu 22.04" className="w-full px-3 py-2 text-sm bg-gray-800 border border-gray-700 rounded-lg text-gray-200 placeholder-gray-500 focus:ring-2 focus:ring-blue-500/40 focus:outline-none" />
            </div>
            <div>
              <label className="block text-xs font-semibold text-gray-400 uppercase mb-1.5">Asset Type</label>
              <select value={form.asset_type} onChange={(e) => setForm((p) => ({ ...p, asset_type: e.target.value as AssetType }))} className="w-full px-3 py-2 text-sm bg-gray-800 border border-gray-700 rounded-lg text-gray-200 focus:ring-2 focus:ring-blue-500/40 focus:outline-none">
                {ASSET_TYPES.map((t) => <option key={t} value={t}>{t}</option>)}
              </select>
            </div>
            <div>
              <label className="block text-xs font-semibold text-gray-400 uppercase mb-1.5">Owner</label>
              <input type="text" value={form.owner} onChange={(e) => setForm((p) => ({ ...p, owner: e.target.value }))} placeholder="e.g. john.doe" className="w-full px-3 py-2 text-sm bg-gray-800 border border-gray-700 rounded-lg text-gray-200 placeholder-gray-500 focus:ring-2 focus:ring-blue-500/40 focus:outline-none" />
            </div>
            <div>
              <label className="block text-xs font-semibold text-gray-400 uppercase mb-1.5">Department</label>
              <input type="text" value={form.department} onChange={(e) => setForm((p) => ({ ...p, department: e.target.value }))} placeholder="e.g. Engineering" className="w-full px-3 py-2 text-sm bg-gray-800 border border-gray-700 rounded-lg text-gray-200 placeholder-gray-500 focus:ring-2 focus:ring-blue-500/40 focus:outline-none" />
            </div>
          </div>
        </div>
      </Modal>

      <Modal
        open={!!detailAsset}
        onClose={() => setDetailAsset(null)}
        title={detailAsset?.hostname ?? 'Asset Detail'}
        size="xl"
      >
        {detailLoading ? (
          <LoadingSpinner label="Loading asset details..." />
        ) : detailAsset && (
          <div className="space-y-6">
            <div className="grid grid-cols-2 md:grid-cols-4 gap-4 text-sm">
              <div>
                <span className="text-xs text-gray-500 uppercase">IP Address</span>
                <p className="font-mono text-gray-300 mt-0.5">{detailAsset.ip_address}</p>
              </div>
              <div>
                <span className="text-xs text-gray-500 uppercase">OS</span>
                <p className="text-gray-300 mt-0.5 capitalize">{detailAsset.os_type} {detailAsset.os_version}</p>
              </div>
              <div>
                <span className="text-xs text-gray-500 uppercase">Type</span>
                <p className="text-gray-300 mt-0.5 capitalize">{detailAsset.asset_type}</p>
              </div>
              <div>
                <span className="text-xs text-gray-500 uppercase">Status</span>
                <p className="mt-0.5 flex items-center gap-1.5">
                  <span className={`w-2 h-2 rounded-full ${detailAsset.is_online ? 'bg-green-500' : 'bg-gray-500'}`} />
                  <span className="text-gray-300">{detailAsset.is_online ? 'Online' : 'Offline'}</span>
                </p>
              </div>
              <div>
                <span className="text-xs text-gray-500 uppercase">Owner</span>
                <p className="text-gray-300 mt-0.5">{detailAsset.owner || '—'}</p>
              </div>
              <div>
                <span className="text-xs text-gray-500 uppercase">Department</span>
                <p className="text-gray-300 mt-0.5">{detailAsset.department || '—'}</p>
              </div>
              <div>
                <span className="text-xs text-gray-500 uppercase">MAC</span>
                <p className="font-mono text-gray-300 mt-0.5">{detailAsset.mac_address || '—'}</p>
              </div>
              <div>
                <span className="text-xs text-gray-500 uppercase">Last Seen</span>
                <p className="text-gray-300 mt-0.5">{(() => { try { return format(parseISO(detailAsset.last_seen), 'MMM d, yyyy HH:mm'); } catch { return detailAsset.last_seen; } })()}</p>
              </div>
            </div>

            {detailAsset.metrics && (
              <div>
                <span className="text-xs text-gray-500 uppercase font-semibold">System Metrics</span>
                <div className="mt-2 grid grid-cols-3 gap-4">
                  {(['cpu', 'ram', 'disk'] as const).map((k) => (
                    <div key={k} className="rounded-lg bg-gray-800/50 p-3">
                      <div className="flex items-center justify-between mb-1">
                        <span className="text-xs text-gray-400 uppercase">{k}</span>
                        <span className={`text-xs font-semibold ${detailAsset.metrics[k] > 90 ? 'text-red-400' : detailAsset.metrics[k] > 70 ? 'text-yellow-400' : 'text-green-400'}`}>
                          {detailAsset.metrics[k]}%
                        </span>
                      </div>
                      <div className="w-full h-1.5 bg-gray-700 rounded-full overflow-hidden">
                        <div
                          className={`h-full rounded-full transition-all ${detailAsset.metrics[k] > 90 ? 'bg-red-500' : detailAsset.metrics[k] > 70 ? 'bg-yellow-500' : 'bg-green-500'}`}
                          style={{ width: `${detailAsset.metrics[k]}%` }}
                        />
                      </div>
                    </div>
                  ))}
                </div>
              </div>
            )}

            {detailAsset.recent_alerts && detailAsset.recent_alerts.length > 0 && (
              <div>
                <span className="text-xs text-gray-500 uppercase font-semibold">Recent Alerts</span>
                <div className="mt-2 space-y-1.5 max-h-48 overflow-y-auto">
                  {detailAsset.recent_alerts.map((alert: Alert) => (
                    <div key={alert.id} className="flex items-center gap-3 p-2 bg-gray-800/30 rounded-lg">
                      <SeverityBadge severity={alert.severity} />
                      <span className="text-sm text-gray-300 flex-1 truncate">{alert.title}</span>
                      <span className="text-[10px] text-gray-500 font-mono whitespace-nowrap">
                        {(() => { try { return format(parseISO(alert.created_at), 'HH:mm'); } catch { return alert.created_at; } })()}
                      </span>
                    </div>
                  ))}
                </div>
              </div>
            )}

            {detailAsset.recent_events && detailAsset.recent_events.length > 0 && (
              <div>
                <span className="text-xs text-gray-500 uppercase font-semibold">Recent Events</span>
                <div className="mt-2 space-y-1.5 max-h-48 overflow-y-auto">
                  {detailAsset.recent_events.map((ev: LogEvent) => (
                    <div key={ev.id} className="flex items-center gap-3 p-2 bg-gray-800/30 rounded-lg text-xs">
                      <SeverityBadge severity={ev.severity} />
                      <span className="text-gray-400 font-mono">{ev.source}</span>
                      <span className="text-gray-300 flex-1 truncate">{ev.description}</span>
                      <span className="text-gray-500 font-mono whitespace-nowrap">
                        {(() => { try { return format(parseISO(ev.timestamp), 'HH:mm'); } catch { return ev.timestamp; } })()}
                      </span>
                    </div>
                  ))}
                </div>
              </div>
            )}
          </div>
        )}
      </Modal>
    </div>
  );
}
