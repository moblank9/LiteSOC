import { useState, useEffect, useCallback } from 'react';
import {
  Plus,
  Search,
  ChevronRight,
  X,
} from 'lucide-react';
import { fetchApi } from '@/utils/api';
import type {
  Incident,
  IncidentStats,
  PaginatedResponse,
  Severity,
  IncidentStatus,
  Priority,
  Note,
} from '@/types';
import DataTable, { type Column } from '@/components/common/DataTable';
import SeverityBadge from '@/components/common/SeverityBadge';
import StatusBadge from '@/components/common/StatusBadge';
import Badge from '@/components/common/Badge';
import Modal from '@/components/common/Modal';
import SearchInput from '@/components/common/SearchInput';
import Pagination from '@/components/common/Pagination';
import LoadingSpinner from '@/components/common/LoadingSpinner';
import { format, parseISO } from 'date-fns';

const SEVERITIES: Severity[] = ['critical', 'high', 'medium', 'low', 'info'];
const STATUSES: IncidentStatus[] = ['open', 'investigating', 'contained', 'eradicated', 'recovered', 'closed'];
const PRIORITIES: Priority[] = ['P1', 'P2', 'P3', 'P4'];
const STATUS_STAGES: IncidentStatus[] = ['open', 'investigating', 'contained', 'eradicated', 'recovered', 'closed'];

interface IncidentForm {
  title: string;
  description: string;
  severity: Severity;
  priority: Priority;
  owner: string;
}

const emptyForm: IncidentForm = { title: '', description: '', severity: 'medium', priority: 'P3', owner: '' };

export default function IncidentsPage() {
  const [incidents, setIncidents] = useState<Incident[]>([]);
  const [stats, setStats] = useState<IncidentStats | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [search, setSearch] = useState('');
  const [page, setPage] = useState(1);
  const [totalPages, setTotalPages] = useState(1);
  const [totalItems, setTotalItems] = useState(0);
  const [filterSeverity, setFilterSeverity] = useState<Severity | ''>('');
  const [filterStatus, setFilterStatus] = useState<IncidentStatus | ''>('');
  const [filterPriority, setFilterPriority] = useState<Priority | ''>('');

  const [createOpen, setCreateOpen] = useState(false);
  const [editIncident, setEditIncident] = useState<Incident | null>(null);
  const [form, setForm] = useState<IncidentForm>(emptyForm);
  const [formLoading, setFormLoading] = useState(false);

  const [detailIncident, setDetailIncident] = useState<Incident | null>(null);
  const [detailLoading, setDetailLoading] = useState(false);
  const [noteText, setNoteText] = useState('');
  const [noteSubmitting, setNoteSubmitting] = useState(false);
  const [resolveNotes, setResolveNotes] = useState('');
  const [closing, setClosing] = useState(false);

  const pageSize = 20;

  const fetchIncidents = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const params: Record<string, string | number | boolean | undefined> = { page, page_size: pageSize };
      if (search) params.search = search;
      if (filterSeverity) params.severity = filterSeverity;
      if (filterStatus) params.status = filterStatus;
      if (filterPriority) params.priority = filterPriority;

      const data = await fetchApi.get<PaginatedResponse<Incident>>('/incidents', params);
      setIncidents(data.items);
      setTotalPages(data.total_pages);
      setTotalItems(data.total);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to load incidents');
    } finally {
      setLoading(false);
    }
  }, [page, search, filterSeverity, filterStatus, filterPriority]);

  const fetchStats = useCallback(async () => {
    try {
      const data = await fetchApi.get<IncidentStats>('/incidents/stats');
      setStats(data);
    } catch {}
  }, []);

  useEffect(() => { fetchIncidents(); }, [fetchIncidents]);
  useEffect(() => { fetchStats(); }, [fetchStats]);
  useEffect(() => { setPage(1); }, [search, filterSeverity, filterStatus, filterPriority]);

  const openCreate = () => {
    setEditIncident(null);
    setForm(emptyForm);
    setCreateOpen(true);
  };

  const openEdit = (inc: Incident) => {
    setEditIncident(inc);
    setForm({
      title: inc.title,
      description: inc.description,
      severity: inc.severity,
      priority: inc.priority,
      owner: inc.owner ?? '',
    });
    setCreateOpen(true);
  };

  const submitForm = async () => {
    if (!form.title.trim()) return;
    setFormLoading(true);
    try {
      if (editIncident) {
        await fetchApi.put(`/incidents/${editIncident.id}`, form);
      } else {
        await fetchApi.post('/incidents', form);
      }
      setCreateOpen(false);
      fetchIncidents();
      fetchStats();
    } catch {
    } finally {
      setFormLoading(false);
    }
  };

  const openDetail = async (inc: Incident) => {
    setDetailIncident(inc);
    setDetailLoading(true);
    try {
      const full = await fetchApi.get<Incident>(`/incidents/${inc.id}`);
      setDetailIncident(full);
    } catch {
    } finally {
      setDetailLoading(false);
    }
  };

  const advanceStatus = async (id: string, newStatus: IncidentStatus) => {
    try {
      await fetchApi.put(`/incidents/${id}/status`, { status: newStatus });
      setIncidents((prev) => prev.map((i) => (i.id === id ? { ...i, status: newStatus } : i)));
      if (detailIncident?.id === id) setDetailIncident((prev) => prev ? { ...prev, status: newStatus } : prev);
      fetchStats();
    } catch {}
  };

  const closeIncident = async () => {
    if (!detailIncident) return;
    setClosing(true);
    try {
      await fetchApi.put(`/incidents/${detailIncident.id}/status`, {
        status: 'closed',
        resolution_notes: resolveNotes,
      });
      setDetailIncident((prev) => prev ? { ...prev, status: 'closed', resolution_notes: resolveNotes } : prev);
      setResolveNotes('');
      fetchIncidents();
      fetchStats();
    } catch {
    } finally {
      setClosing(false);
    }
  };

  const addNote = async () => {
    if (!detailIncident || !noteText.trim()) return;
    setNoteSubmitting(true);
    try {
      const note = await fetchApi.post<Note>(`/incidents/${detailIncident.id}/notes`, { content: noteText.trim() });
      setDetailIncident((prev) => prev ? { ...prev, notes: [...(prev.notes ?? []), note] } : prev);
      setNoteText('');
    } catch {
    } finally {
      setNoteSubmitting(false);
    }
  };

  const getStageIndex = (status: IncidentStatus) => STATUS_STAGES.indexOf(status);

  const columns: Column<Incident>[] = [
    {
      key: 'id',
      header: 'ID',
      render: (inc) => <span className="font-mono text-xs text-gray-400">{inc.id.slice(0, 8)}</span>,
    },
    {
      key: 'severity',
      header: 'Severity',
      sortable: true,
      render: (inc) => <SeverityBadge severity={inc.severity} />,
    },
    {
      key: 'title',
      header: 'Title',
      sortable: true,
      render: (inc) => <span className="text-gray-200 font-medium">{inc.title}</span>,
    },
    {
      key: 'status',
      header: 'Status',
      sortable: true,
      render: (inc) => <StatusBadge status={inc.status} />,
    },
    {
      key: 'priority',
      header: 'Priority',
      sortable: true,
      render: (inc) => (
        <Badge variant={inc.priority === 'P1' ? 'danger' : inc.priority === 'P2' ? 'warning' : 'default'} size="sm">
          {inc.priority}
        </Badge>
      ),
    },
    {
      key: 'owner',
      header: 'Owner',
      render: (inc) => <span className="text-gray-400">{inc.owner || '—'}</span>,
    },
    {
      key: 'alerts_count',
      header: 'Alerts',
      render: (inc) => <span className="text-gray-400">{inc.alerts_count ?? inc.alert_ids?.length ?? 0}</span>,
    },
    {
      key: 'created_at',
      header: 'Created',
      sortable: true,
      render: (inc) => {
        try { return <span className="text-xs text-gray-400 whitespace-nowrap">{format(parseISO(inc.created_at), 'MMM d, HH:mm')}</span>; }
        catch { return <span className="text-xs text-gray-400">{inc.created_at}</span>; }
      },
    },
  ];

  const getNextStatus = (current: IncidentStatus): IncidentStatus | null => {
    const idx = getStageIndex(current);
    return idx < STATUS_STAGES.length - 1 ? STATUS_STAGES[idx + 1] : null;
  };

  return (
    <div className="p-6 space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div className="flex items-center gap-3">
          <h1 className="text-2xl font-bold text-gray-100">Incidents</h1>
          {stats && (
            <span className="px-2.5 py-0.5 text-xs font-semibold bg-orange-500/20 text-orange-400 border border-orange-500/30 rounded-full">
              {stats.total}
            </span>
          )}
        </div>
        <div className="flex items-center gap-3">
          <select
            value={filterSeverity}
            onChange={(e) => setFilterSeverity(e.target.value as Severity | '')}
            className="px-3 py-2 text-sm bg-gray-800 border border-gray-700 rounded-lg text-gray-200 focus:ring-2 focus:ring-blue-500/40 focus:outline-none"
          >
            <option value="">All severity</option>
            {SEVERITIES.map((s) => <option key={s} value={s}>{s}</option>)}
          </select>
          <select
            value={filterStatus}
            onChange={(e) => setFilterStatus(e.target.value as IncidentStatus | '')}
            className="px-3 py-2 text-sm bg-gray-800 border border-gray-700 rounded-lg text-gray-200 focus:ring-2 focus:ring-blue-500/40 focus:outline-none"
          >
            <option value="">All status</option>
            {STATUSES.map((s) => <option key={s} value={s}>{s}</option>)}
          </select>
          <select
            value={filterPriority}
            onChange={(e) => setFilterPriority(e.target.value as Priority | '')}
            className="px-3 py-2 text-sm bg-gray-800 border border-gray-700 rounded-lg text-gray-200 focus:ring-2 focus:ring-blue-500/40 focus:outline-none"
          >
            <option value="">All priority</option>
            {PRIORITIES.map((p) => <option key={p} value={p}>{p}</option>)}
          </select>
          <SearchInput value={search} onChange={setSearch} placeholder="Search incidents..." className="w-56" />
          <button
            onClick={openCreate}
            className="flex items-center gap-2 px-4 py-2 text-sm font-medium bg-blue-600 text-white rounded-lg hover:bg-blue-700 transition-colors"
          >
            <Plus size={16} />
            Create Incident
          </button>
        </div>
      </div>

      {error && !loading && (
        <div className="rounded-xl border border-red-500/30 bg-red-500/10 p-4 text-center">
          <p className="text-red-400 text-sm">{error}</p>
          <button onClick={fetchIncidents} className="mt-2 text-xs text-red-300 underline">Retry</button>
        </div>
      )}

      <DataTable
        columns={columns}
        data={incidents}
        loading={loading}
        getRowId={(inc) => inc.id}
        onRowClick={openDetail}
        emptyTitle="No incidents found"
        emptyDescription="Create your first incident or adjust filters."
      />

      <Pagination page={page} totalPages={totalPages} onPageChange={setPage} totalItems={totalItems} />

      <Modal
        open={createOpen}
        onClose={() => setCreateOpen(false)}
        title={editIncident ? 'Edit Incident' : 'Create Incident'}
        size="lg"
        footer={
          <div className="flex gap-3">
            <button onClick={() => setCreateOpen(false)} className="px-4 py-2 text-sm text-gray-400 hover:text-gray-200 transition-colors">
              Cancel
            </button>
            <button
              onClick={submitForm}
              disabled={!form.title.trim() || formLoading}
              className="px-4 py-2 text-sm font-medium bg-blue-600 text-white rounded-lg hover:bg-blue-700 disabled:opacity-50 transition-colors"
            >
              {formLoading ? 'Saving...' : editIncident ? 'Save Changes' : 'Create'}
            </button>
          </div>
        }
      >
        <div className="space-y-4">
          <div>
            <label className="block text-xs font-semibold text-gray-400 uppercase mb-1.5">Title *</label>
            <input
              type="text"
              value={form.title}
              onChange={(e) => setForm((p) => ({ ...p, title: e.target.value }))}
              placeholder="Incident title"
              className="w-full px-3 py-2 text-sm bg-gray-800 border border-gray-700 rounded-lg text-gray-200 placeholder-gray-500 focus:ring-2 focus:ring-blue-500/40 focus:outline-none"
            />
          </div>
          <div>
            <label className="block text-xs font-semibold text-gray-400 uppercase mb-1.5">Description</label>
            <textarea
              rows={4}
              value={form.description}
              onChange={(e) => setForm((p) => ({ ...p, description: e.target.value }))}
              placeholder="Describe the incident..."
              className="w-full px-3 py-2 text-sm bg-gray-800 border border-gray-700 rounded-lg text-gray-200 placeholder-gray-500 focus:ring-2 focus:ring-blue-500/40 focus:outline-none resize-none"
            />
          </div>
          <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
            <div>
              <label className="block text-xs font-semibold text-gray-400 uppercase mb-1.5">Severity</label>
              <select
                value={form.severity}
                onChange={(e) => setForm((p) => ({ ...p, severity: e.target.value as Severity }))}
                className="w-full px-3 py-2 text-sm bg-gray-800 border border-gray-700 rounded-lg text-gray-200 focus:ring-2 focus:ring-blue-500/40 focus:outline-none"
              >
                {SEVERITIES.map((s) => <option key={s} value={s}>{s}</option>)}
              </select>
            </div>
            <div>
              <label className="block text-xs font-semibold text-gray-400 uppercase mb-1.5">Priority</label>
              <select
                value={form.priority}
                onChange={(e) => setForm((p) => ({ ...p, priority: e.target.value as Priority }))}
                className="w-full px-3 py-2 text-sm bg-gray-800 border border-gray-700 rounded-lg text-gray-200 focus:ring-2 focus:ring-blue-500/40 focus:outline-none"
              >
                {PRIORITIES.map((p) => <option key={p} value={p}>{p}</option>)}
              </select>
            </div>
            <div>
              <label className="block text-xs font-semibold text-gray-400 uppercase mb-1.5">Assign To</label>
              <input
                type="text"
                value={form.owner}
                onChange={(e) => setForm((p) => ({ ...p, owner: e.target.value }))}
                placeholder="Owner"
                className="w-full px-3 py-2 text-sm bg-gray-800 border border-gray-700 rounded-lg text-gray-200 placeholder-gray-500 focus:ring-2 focus:ring-blue-500/40 focus:outline-none"
              />
            </div>
          </div>
        </div>
      </Modal>

      <Modal
        open={!!detailIncident}
        onClose={() => { setDetailIncident(null); setResolveNotes(''); }}
        title={detailIncident?.title ?? 'Incident Detail'}
        size="xl"
        footer={
          detailIncident && detailIncident.status !== 'closed' && (
            <div className="flex flex-wrap items-center gap-2">
              {(() => {
                const next = getNextStatus(detailIncident.status);
                if (next) {
                  return (
                    <button
                      onClick={() => advanceStatus(detailIncident.id, next)}
                      className="flex items-center gap-1.5 px-3 py-1.5 text-xs font-medium bg-blue-600 text-white rounded-lg hover:bg-blue-700 transition-colors"
                    >
                      <ChevronRight size={14} />
                      Advance to {next}
                    </button>
                  );
                }
                return null;
              })()}
              {detailIncident.status !== 'closed' && (
                <button
                  onClick={closeIncident}
                  disabled={closing}
                  className="px-3 py-1.5 text-xs font-medium bg-red-500/20 text-red-400 border border-red-500/30 rounded-lg hover:bg-red-500/30 disabled:opacity-50 transition-colors"
                >
                  {closing ? 'Closing...' : 'Close Incident'}
                </button>
              )}
            </div>
          )
        }
      >
        {detailLoading ? (
          <LoadingSpinner label="Loading incident details..." />
        ) : detailIncident && (
          <div className="space-y-6">
            <div className="flex flex-wrap items-center gap-2">
              <SeverityBadge severity={detailIncident.severity} size="md" />
              <StatusBadge status={detailIncident.status} size="md" />
              <Badge variant={detailIncident.priority === 'P1' ? 'danger' : detailIncident.priority === 'P2' ? 'warning' : 'default'}>
                {detailIncident.priority}
              </Badge>
              {detailIncident.owner && <span className="text-sm text-gray-400">Owner: {detailIncident.owner}</span>}
            </div>

            <div className="rounded-xl border border-gray-800 bg-gray-800/30 p-1">
              <div className="flex items-center">
                {STATUS_STAGES.map((stage, i) => {
                  const currentIdx = getStageIndex(detailIncident.status);
                  const isPast = i < currentIdx;
                  const isCurrent = i === currentIdx;
                  const isFuture = i > currentIdx;
                  return (
                    <div key={stage} className="flex-1 flex flex-col items-center">
                      <div
                        className={`w-full h-1.5 ${
                          isPast ? 'bg-green-500' : isCurrent ? 'bg-blue-500 animate-pulse' : 'bg-gray-700'
                        } ${i === 0 ? 'rounded-l-full' : ''} ${i === STATUS_STAGES.length - 1 ? 'rounded-r-full' : ''}`}
                      />
                      <span className={`mt-2 text-[10px] font-medium capitalize ${
                        isCurrent ? 'text-blue-400' : isPast ? 'text-green-400' : 'text-gray-600'
                      }`}>
                        {stage}
                      </span>
                    </div>
                  );
                })}
              </div>
            </div>

            {detailIncident.description && (
              <div>
                <span className="text-xs text-gray-500 uppercase font-semibold">Description</span>
                <p className="text-sm text-gray-300 mt-1 whitespace-pre-wrap">{detailIncident.description}</p>
              </div>
            )}

            {detailIncident.alerts && detailIncident.alerts.length > 0 && (
              <div>
                <span className="text-xs text-gray-500 uppercase font-semibold">Linked Alerts ({detailIncident.alerts.length})</span>
                <div className="mt-2 space-y-1.5 max-h-48 overflow-y-auto">
                  {detailIncident.alerts.map((alert) => (
                    <div key={alert.id} className="flex items-center gap-3 p-2 bg-gray-800/30 rounded-lg">
                      <SeverityBadge severity={alert.severity} />
                      <span className="text-sm text-gray-300 flex-1 truncate">{alert.title}</span>
                      <StatusBadge status={alert.status} />
                    </div>
                  ))}
                </div>
              </div>
            )}

            {detailIncident.timeline && detailIncident.timeline.length > 0 && (
              <div>
                <span className="text-xs text-gray-500 uppercase font-semibold">Timeline</span>
                <div className="mt-2 space-y-2">
                  {detailIncident.timeline.map((ev) => (
                    <div key={ev.id} className="flex items-start gap-3 pl-4 border-l-2 border-gray-700">
                      <div className="w-2 h-2 rounded-full bg-blue-500 -ml-[9px] mt-1.5 flex-shrink-0" />
                      <div className="flex-1">
                        <div className="flex items-center gap-2">
                          <span className="text-sm text-gray-200">{ev.action}</span>
                          <span className="text-xs text-gray-500">by {ev.user}</span>
                        </div>
                        {ev.details && <p className="text-xs text-gray-400 mt-0.5">{ev.details}</p>}
                        <span className="text-[10px] text-gray-600 font-mono">
                          {(() => { try { return format(parseISO(ev.timestamp), 'MMM d, HH:mm:ss'); } catch { return ev.timestamp; } })()}
                        </span>
                      </div>
                    </div>
                  ))}
                </div>
              </div>
            )}

            {detailIncident.status === 'closed' && detailIncident.resolution_notes && (
              <div className="rounded-lg bg-green-500/10 border border-green-500/20 p-3">
                <span className="text-xs text-green-400 uppercase font-semibold">Resolution Notes</span>
                <p className="text-sm text-gray-300 mt-1">{detailIncident.resolution_notes}</p>
              </div>
            )}

            {detailIncident.status !== 'closed' && (
              <div>
                <span className="text-xs text-gray-500 uppercase font-semibold">Resolution Notes (for closing)</span>
                <textarea
                  rows={2}
                  value={resolveNotes}
                  onChange={(e) => setResolveNotes(e.target.value)}
                  placeholder="Add resolution notes before closing..."
                  className="w-full mt-2 px-3 py-2 text-sm bg-gray-800 border border-gray-700 rounded-lg text-gray-200 placeholder-gray-500 focus:ring-2 focus:ring-blue-500/40 focus:outline-none resize-none"
                />
              </div>
            )}

            {detailIncident.notes && detailIncident.notes.length > 0 && (
              <div>
                <span className="text-xs text-gray-500 uppercase font-semibold">Notes</span>
                <div className="mt-2 space-y-2">
                  {detailIncident.notes.map((note) => (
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
          </div>
        )}
      </Modal>
    </div>
  );
}
