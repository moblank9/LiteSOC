import { useState, useEffect, useCallback } from 'react';
import {
  AlertTriangle,
  Filter,
  ChevronDown,
  ChevronUp,
  ExternalLink,
  X,
  MessageSquare,
  Shield,
  Plus,
  Search,
} from 'lucide-react';
import { fetchApi } from '@/utils/api';
import type { Alert, AlertStats, PaginatedResponse, Note, Severity, AlertStatus } from '@/types';
import DataTable, { type Column } from '@/components/common/DataTable';
import SeverityBadge from '@/components/common/SeverityBadge';
import StatusBadge from '@/components/common/StatusBadge';
import Modal from '@/components/common/Modal';
import SearchInput from '@/components/common/SearchInput';
import Pagination from '@/components/common/Pagination';
import EmptyState from '@/components/common/EmptyState';
import LoadingSpinner from '@/components/common/LoadingSpinner';
import { format, parseISO } from 'date-fns';

const SEVERITIES: Severity[] = ['critical', 'high', 'medium', 'low', 'info'];
const STATUSES: AlertStatus[] = ['new', 'investigating', 'resolved', 'false_positive'];

interface Filters {
  severity: Severity[];
  status: AlertStatus | '';
  date_from: string;
  date_to: string;
  owner: string;
}

export default function AlertsPage() {
  const [alerts, setAlerts] = useState<Alert[]>([]);
  const [stats, setStats] = useState<AlertStats | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [search, setSearch] = useState('');
  const [page, setPage] = useState(1);
  const [totalPages, setTotalPages] = useState(1);
  const [totalItems, setTotalItems] = useState(0);
  const [showFilters, setShowFilters] = useState(false);
  const [filters, setFilters] = useState<Filters>({ severity: [], status: '', date_from: '', date_to: '', owner: '' });
  const [selectedIds, setSelectedIds] = useState<Set<string>>(new Set());
  const [selectedAlert, setSelectedAlert] = useState<Alert | null>(null);
  const [detailLoading, setDetailLoading] = useState(false);
  const [noteText, setNoteText] = useState('');
  const [noteSubmitting, setNoteSubmitting] = useState(false);
  const [actionLoading, setActionLoading] = useState(false);

  const pageSize = 20;

  const fetchAlerts = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const params: Record<string, string | number | boolean | undefined> = {
        page,
        page_size: pageSize,
      };
      if (search) params.search = search;
      if (filters.status) params.status = filters.status;
      if (filters.date_from) params.date_from = filters.date_from;
      if (filters.date_to) params.date_to = filters.date_to;
      if (filters.owner) params.owner = filters.owner;
      if (filters.severity.length) params.severity = filters.severity.join(',');

      const data = await fetchApi.get<PaginatedResponse<Alert>>('/alerts', params);
      setAlerts(data.items);
      setTotalPages(data.total_pages);
      setTotalItems(data.total);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to load alerts');
    } finally {
      setLoading(false);
    }
  }, [page, search, filters]);

  const fetchStats = useCallback(async () => {
    try {
      const data = await fetchApi.get<AlertStats>('/alerts/stats');
      setStats(data);
    } catch {}
  }, []);

  useEffect(() => {
    fetchAlerts();
  }, [fetchAlerts]);

  useEffect(() => {
    fetchStats();
  }, [fetchStats]);

  useEffect(() => {
    setPage(1);
  }, [search, filters]);

  const openDetail = async (alert: Alert) => {
    setSelectedAlert(alert);
    setDetailLoading(true);
    try {
      const full = await fetchApi.get<Alert>(`/alerts/${alert.id}`);
      setSelectedAlert(full);
    } catch {
    } finally {
      setDetailLoading(false);
    }
  };

  const updateAlert = async (id: string, updates: Partial<Alert>) => {
    setActionLoading(true);
    try {
      await fetchApi.put(`/alerts/${id}`, updates);
      setAlerts((prev) => prev.map((a) => (a.id === id ? { ...a, ...updates } : a)));
      if (selectedAlert?.id === id) setSelectedAlert((prev) => (prev ? { ...prev, ...updates } : prev));
      fetchStats();
    } catch {
    } finally {
      setActionLoading(false);
    }
  };

  const addNote = async () => {
    if (!selectedAlert || !noteText.trim()) return;
    setNoteSubmitting(true);
    try {
      const note = await fetchApi.post<Note>(`/alerts/${selectedAlert.id}/notes`, { content: noteText.trim() });
      setSelectedAlert((prev) => prev ? { ...prev, notes: [...(prev.notes ?? []), note] } : prev);
      setNoteText('');
    } catch {
    } finally {
      setNoteSubmitting(false);
    }
  };

  const toggleSeverityFilter = (s: Severity) => {
    setFilters((prev) => ({
      ...prev,
      severity: prev.severity.includes(s) ? prev.severity.filter((x) => x !== s) : [...prev.severity, s],
    }));
  };

  const clearFilters = () => {
    setFilters({ severity: [], status: '', date_from: '', date_to: '', owner: '' });
    setSearch('');
  };

  const hasActiveFilters = filters.severity.length > 0 || filters.status || filters.date_from || filters.date_to || filters.owner;

  const columns: Column<Alert>[] = [
    {
      key: 'severity',
      header: 'Severity',
      sortable: true,
      className: 'w-24',
      render: (a) => <SeverityBadge severity={a.severity} />,
    },
    {
      key: 'title',
      header: 'Title',
      sortable: true,
      render: (a) => <span className="text-gray-200 font-medium">{a.title}</span>,
    },
    {
      key: 'hostname',
      header: 'Hostname',
      sortable: true,
      render: (a) => <span className="font-mono text-xs text-gray-400">{a.hostname}</span>,
    },
    {
      key: 'source_ip',
      header: 'Source IP',
      sortable: true,
      render: (a) => <span className="font-mono text-xs text-gray-400">{a.source_ip}</span>,
    },
    {
      key: 'status',
      header: 'Status',
      sortable: true,
      render: (a) => <StatusBadge status={a.status} />,
    },
    {
      key: 'owner',
      header: 'Owner',
      render: (a) => <span className="text-gray-400">{a.owner || '—'}</span>,
    },
    {
      key: 'created_at',
      header: 'Time',
      sortable: true,
      render: (a) => {
        try { return <span className="text-xs text-gray-400 whitespace-nowrap">{format(parseISO(a.created_at), 'MMM d, HH:mm')}</span>; }
        catch { return <span className="text-xs text-gray-400">{a.created_at}</span>; }
      },
    },
  ];

  const formatDateInput = (ts: string) => {
    try { return format(parseISO(ts), 'MMM d, yyyy HH:mm'); } catch { return ts; }
  };

  return (
    <div className="p-6 space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div className="flex items-center gap-3">
          <h1 className="text-2xl font-bold text-gray-100">Alerts</h1>
          {stats && (
            <span className="px-2.5 py-0.5 text-xs font-semibold bg-blue-500/20 text-blue-400 border border-blue-500/30 rounded-full">
              {stats.total}
            </span>
          )}
        </div>
        <div className="flex items-center gap-3">
          <SearchInput value={search} onChange={setSearch} placeholder="Search hostname, IP..." className="w-64" />
          <button
            onClick={() => setShowFilters(!showFilters)}
            className={`flex items-center gap-2 px-3 py-2 text-sm font-medium rounded-lg border transition-colors ${
              showFilters || hasActiveFilters
                ? 'bg-blue-600/20 text-blue-400 border-blue-500/30'
                : 'bg-gray-800 text-gray-300 border-gray-700 hover:bg-gray-700'
            }`}
          >
            <Filter size={16} />
            Filters
            {hasActiveFilters && (
              <span className="w-5 h-5 flex items-center justify-center text-[10px] font-bold bg-blue-500 text-white rounded-full">
                {filters.severity.length + (filters.status ? 1 : 0) + (filters.date_from ? 1 : 0) + (filters.owner ? 1 : 0)}
              </span>
            )}
          </button>
        </div>
      </div>

      {showFilters && (
        <div className="rounded-xl border border-gray-800 bg-gray-900 p-5 space-y-4">
          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-4">
            <div>
              <label className="block text-xs font-semibold text-gray-400 uppercase mb-2">Severity</label>
              <div className="flex flex-wrap gap-2">
                {SEVERITIES.map((s) => (
                  <button
                    key={s}
                    onClick={() => toggleSeverityFilter(s)}
                    className={`px-3 py-1 text-xs font-medium rounded-lg border capitalize transition-colors ${
                      filters.severity.includes(s)
                        ? 'bg-blue-600/20 text-blue-400 border-blue-500/30'
                        : 'bg-gray-800 text-gray-400 border-gray-700 hover:bg-gray-700'
                    }`}
                  >
                    {s}
                  </button>
                ))}
              </div>
            </div>
            <div>
              <label className="block text-xs font-semibold text-gray-400 uppercase mb-2">Status</label>
              <select
                value={filters.status}
                onChange={(e) => setFilters((p) => ({ ...p, status: e.target.value as AlertStatus | '' }))}
                className="w-full px-3 py-2 text-sm bg-gray-800 border border-gray-700 rounded-lg text-gray-200 focus:ring-2 focus:ring-blue-500/40 focus:outline-none"
              >
                <option value="">All statuses</option>
                {STATUSES.map((s) => (
                  <option key={s} value={s}>{s.replace('_', ' ')}</option>
                ))}
              </select>
            </div>
            <div>
              <label className="block text-xs font-semibold text-gray-400 uppercase mb-2">Date From</label>
              <input
                type="datetime-local"
                value={filters.date_from}
                onChange={(e) => setFilters((p) => ({ ...p, date_from: e.target.value }))}
                className="w-full px-3 py-2 text-sm bg-gray-800 border border-gray-700 rounded-lg text-gray-200 focus:ring-2 focus:ring-blue-500/40 focus:outline-none"
              />
            </div>
            <div>
              <label className="block text-xs font-semibold text-gray-400 uppercase mb-2">Date To</label>
              <input
                type="datetime-local"
                value={filters.date_to}
                onChange={(e) => setFilters((p) => ({ ...p, date_to: e.target.value }))}
                className="w-full px-3 py-2 text-sm bg-gray-800 border border-gray-700 rounded-lg text-gray-200 focus:ring-2 focus:ring-blue-500/40 focus:outline-none"
              />
            </div>
          </div>
          <div className="flex items-center gap-3">
            <div>
              <label className="block text-xs font-semibold text-gray-400 uppercase mb-2">Owner</label>
              <input
                type="text"
                value={filters.owner}
                onChange={(e) => setFilters((p) => ({ ...p, owner: e.target.value }))}
                placeholder="Filter by owner"
                className="w-48 px-3 py-2 text-sm bg-gray-800 border border-gray-700 rounded-lg text-gray-200 placeholder-gray-500 focus:ring-2 focus:ring-blue-500/40 focus:outline-none"
              />
            </div>
            <div className="flex-1" />
            <button
              onClick={clearFilters}
              className="flex items-center gap-1.5 px-3 py-2 text-sm text-gray-400 hover:text-gray-200 transition-colors"
            >
              <X size={14} />
              Clear all
            </button>
          </div>
        </div>
      )}

      {selectedIds.size > 0 && (
        <div className="flex items-center gap-4 px-4 py-3 rounded-xl border border-blue-500/30 bg-blue-500/10">
          <span className="text-sm text-blue-400 font-medium">{selectedIds.size} selected</span>
          <button
            onClick={async () => {
              for (const id of selectedIds) {
                await fetchApi.put(`/alerts/${id}/status`, { status: 'investigating' });
              }
              setSelectedIds(new Set());
              fetchAlerts();
              fetchStats();
            }}
            className="px-3 py-1.5 text-xs font-medium bg-yellow-500/20 text-yellow-400 border border-yellow-500/30 rounded-lg hover:bg-yellow-500/30 transition-colors"
          >
            Mark Investigating
          </button>
          <button
            onClick={async () => {
              for (const id of selectedIds) {
                await fetchApi.put(`/alerts/${id}/status`, { status: 'resolved' });
              }
              setSelectedIds(new Set());
              fetchAlerts();
              fetchStats();
            }}
            className="px-3 py-1.5 text-xs font-medium bg-green-500/20 text-green-400 border border-green-500/30 rounded-lg hover:bg-green-500/30 transition-colors"
          >
            Mark Resolved
          </button>
          <button onClick={() => setSelectedIds(new Set())} className="ml-auto text-gray-500 hover:text-gray-300">
            <X size={16} />
          </button>
        </div>
      )}

      {error && !loading && (
        <div className="rounded-xl border border-red-500/30 bg-red-500/10 p-4 text-center">
          <p className="text-red-400 text-sm">{error}</p>
          <button onClick={fetchAlerts} className="mt-2 text-xs text-red-300 underline">Retry</button>
        </div>
      )}

      <DataTable
        columns={columns}
        data={alerts}
        loading={loading}
        selectable
        selectedIds={selectedIds}
        onSelectionChange={setSelectedIds}
        getRowId={(a) => a.id}
        onRowClick={openDetail}
        emptyTitle="No alerts found"
        emptyDescription="Adjust your filters or check back later."
      />

      <Pagination page={page} totalPages={totalPages} onPageChange={setPage} totalItems={totalItems} />

      <Modal
        open={!!selectedAlert}
        onClose={() => { setSelectedAlert(null); setNoteText(''); }}
        title={selectedAlert?.title ?? 'Alert Detail'}
        size="xl"
        footer={
          selectedAlert && (
            <div className="flex flex-wrap items-center gap-2">
              <button
                disabled={actionLoading}
                onClick={() => updateAlert(selectedAlert.id, { status: 'investigating' })}
                className="px-3 py-1.5 text-xs font-medium bg-yellow-500/20 text-yellow-400 border border-yellow-500/30 rounded-lg hover:bg-yellow-500/30 disabled:opacity-50 transition-colors"
              >
                Investigate
              </button>
              <button
                disabled={actionLoading}
                onClick={() => updateAlert(selectedAlert.id, { status: 'resolved' })}
                className="px-3 py-1.5 text-xs font-medium bg-green-500/20 text-green-400 border border-green-500/30 rounded-lg hover:bg-green-500/30 disabled:opacity-50 transition-colors"
              >
                Resolve
              </button>
              <button
                disabled={actionLoading}
                onClick={() => updateAlert(selectedAlert.id, { status: 'false_positive' })}
                className="px-3 py-1.5 text-xs font-medium bg-gray-500/20 text-gray-400 border border-gray-500/30 rounded-lg hover:bg-gray-500/30 disabled:opacity-50 transition-colors"
              >
                False Positive
              </button>
              <button
                disabled={actionLoading}
                className="px-3 py-1.5 text-xs font-medium bg-red-500/20 text-red-400 border border-red-500/30 rounded-lg hover:bg-red-500/30 disabled:opacity-50 transition-colors"
              >
                Escalate
              </button>
              <button
                disabled={actionLoading}
                className="px-3 py-1.5 text-xs font-medium bg-purple-500/20 text-purple-400 border border-purple-500/30 rounded-lg hover:bg-purple-500/30 disabled:opacity-50 transition-colors"
              >
                Create Incident
              </button>
            </div>
          )
        }
      >
        {detailLoading ? (
          <LoadingSpinner label="Loading alert details..." />
        ) : selectedAlert && (
          <div className="space-y-6">
            <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
              <div className="space-y-3">
                <div className="flex items-center gap-2">
                  <SeverityBadge severity={selectedAlert.severity} size="md" />
                  <StatusBadge status={selectedAlert.status} size="md" />
                </div>
                <div>
                  <span className="text-xs text-gray-500 uppercase">Description</span>
                  <p className="text-sm text-gray-300 mt-1">{selectedAlert.description}</p>
                </div>
                <div className="grid grid-cols-2 gap-3 text-sm">
                  <div>
                    <span className="text-xs text-gray-500 uppercase">Hostname</span>
                    <p className="font-mono text-gray-300">{selectedAlert.hostname}</p>
                  </div>
                  <div>
                    <span className="text-xs text-gray-500 uppercase">Source IP</span>
                    <p className="font-mono text-gray-300">{selectedAlert.source_ip}</p>
                  </div>
                  {selectedAlert.destination_ip && (
                    <div>
                      <span className="text-xs text-gray-500 uppercase">Destination IP</span>
                      <p className="font-mono text-gray-300">{selectedAlert.destination_ip}</p>
                    </div>
                  )}
                  <div>
                    <span className="text-xs text-gray-500 uppercase">Source</span>
                    <p className="text-gray-300">{selectedAlert.source}</p>
                  </div>
                  {selectedAlert.username && (
                    <div>
                      <span className="text-xs text-gray-500 uppercase">User</span>
                      <p className="text-gray-300">{selectedAlert.username}</p>
                    </div>
                  )}
                  <div>
                    <span className="text-xs text-gray-500 uppercase">Created</span>
                    <p className="text-gray-300">{formatDateInput(selectedAlert.created_at)}</p>
                  </div>
                </div>
              </div>

              <div className="space-y-4">
                {selectedAlert.mitre_attack && selectedAlert.mitre_attack.length > 0 && (
                  <div>
                    <div className="flex items-center gap-1.5 mb-2">
                      <Shield size={14} className="text-red-400" />
                      <span className="text-xs text-gray-500 uppercase font-semibold">MITRE ATT&CK</span>
                    </div>
                    <div className="flex flex-wrap gap-1.5">
                      {selectedAlert.mitre_attack.map((t) => (
                        <span key={t} className="px-2 py-0.5 text-xs font-mono bg-red-500/10 text-red-400 border border-red-500/20 rounded">
                          {t}
                        </span>
                      ))}
                    </div>
                  </div>
                )}

                {selectedAlert.iocs && selectedAlert.iocs.length > 0 && (
                  <div>
                    <span className="text-xs text-gray-500 uppercase font-semibold">IOCs</span>
                    <div className="mt-2 space-y-1.5">
                      {selectedAlert.iocs.map((ioc, i) => (
                        <div key={i} className="flex items-center gap-2 p-2 bg-gray-800/50 rounded-lg">
                          <span className="text-[10px] font-bold uppercase px-1.5 py-0.5 bg-gray-700 text-gray-300 rounded">{ioc.type}</span>
                          <span className="font-mono text-xs text-gray-300 truncate">{ioc.value}</span>
                        </div>
                      ))}
                    </div>
                  </div>
                )}
              </div>
            </div>

            {selectedAlert.notes && selectedAlert.notes.length > 0 && (
              <div>
                <div className="flex items-center gap-1.5 mb-3">
                  <MessageSquare size={14} className="text-gray-400" />
                  <span className="text-xs text-gray-500 uppercase font-semibold">Notes</span>
                </div>
                <div className="space-y-2">
                  {selectedAlert.notes.map((note) => (
                    <div key={note.id} className="p-3 bg-gray-800/50 rounded-lg">
                      <div className="flex items-center gap-2 mb-1">
                        <span className="text-xs font-medium text-gray-300">{note.author}</span>
                        <span className="text-[10px] text-gray-500">
                          {(() => { try { return format(parseISO(note.created_at), 'MMM d, HH:mm'); } catch { return note.created_at; } })()}
                        </span>
                      </div>
                      <p className="text-sm text-gray-400">{note.content}</p>
                    </div>
                  ))}
                </div>
              </div>
            )}

            <div>
              <span className="text-xs text-gray-500 uppercase font-semibold">Add Note</span>
              <div className="flex gap-2 mt-2">
                <input
                  type="text"
                  value={noteText}
                  onChange={(e) => setNoteText(e.target.value)}
                  placeholder="Type a note..."
                  className="flex-1 px-3 py-2 text-sm bg-gray-800 border border-gray-700 rounded-lg text-gray-200 placeholder-gray-500 focus:ring-2 focus:ring-blue-500/40 focus:outline-none"
                  onKeyDown={(e) => { if (e.key === 'Enter') addNote(); }}
                />
                <button
                  onClick={addNote}
                  disabled={!noteText.trim() || noteSubmitting}
                  className="px-4 py-2 text-sm font-medium bg-blue-600 text-white rounded-lg hover:bg-blue-700 disabled:opacity-50 transition-colors"
                >
                  Add
                </button>
              </div>
            </div>

            {selectedAlert.related_events && selectedAlert.related_events.length > 0 && (
              <div>
                <span className="text-xs text-gray-500 uppercase font-semibold">Related Events</span>
                <div className="mt-2 space-y-1.5 max-h-60 overflow-y-auto">
                  {selectedAlert.related_events.map((ev) => (
                    <div key={ev.id} className="flex items-start gap-3 p-2 bg-gray-800/30 rounded-lg text-xs">
                      <SeverityBadge severity={ev.severity} />
                      <div className="flex-1 min-w-0">
                        <p className="text-gray-300">{ev.description}</p>
                        <p className="text-gray-500 mt-0.5 font-mono">{ev.hostname} | {ev.source}</p>
                      </div>
                      <span className="text-gray-500 whitespace-nowrap font-mono">
                        {(() => { try { return format(parseISO(ev.timestamp), 'HH:mm:ss'); } catch { return ev.timestamp; } })()}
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
