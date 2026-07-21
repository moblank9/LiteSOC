import { useState, useEffect, useCallback } from 'react';
import {
  ChevronDown,
  ChevronRight,
  Clock,
  Columns,
  LayoutList,
} from 'lucide-react';
import { fetchApi } from '@/utils/api';
import type { LogEvent, PaginatedResponse, Severity } from '@/types';
import SeverityBadge from '@/components/common/SeverityBadge';
import Pagination from '@/components/common/Pagination';
import EmptyState from '@/components/common/EmptyState';
import LoadingSpinner from '@/components/common/LoadingSpinner';
import { format, parseISO } from 'date-fns';

const SEVERITIES: Severity[] = ['critical', 'high', 'medium', 'low', 'info'];
const TIME_RANGES = [
  { label: '1h', value: '1h' },
  { label: '6h', value: '6h' },
  { label: '24h', value: '24h' },
  { label: '7d', value: '7d' },
  { label: '30d', value: '30d' },
  { label: 'Custom', value: 'custom' },
];

const borderColor: Record<Severity, string> = {
  critical: 'border-l-red-500',
  high: 'border-l-orange-500',
  medium: 'border-l-yellow-500',
  low: 'border-l-blue-500',
  info: 'border-l-gray-500',
};

interface SearchFields {
  hostname: string;
  source: string;
  severity: Severity | '';
  event_type: string;
  username: string;
  source_ip: string;
  destination_ip: string;
  keyword: string;
}

const emptySearch: SearchFields = {
  hostname: '', source: '', severity: '', event_type: '', username: '', source_ip: '', destination_ip: '', keyword: '',
};

export default function LogsPage() {
  const [events, setEvents] = useState<LogEvent[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [page, setPage] = useState(1);
  const [totalPages, setTotalPages] = useState(1);
  const [totalItems, setTotalItems] = useState(0);
  const [timeRange, setTimeRange] = useState('24h');
  const [customFrom, setCustomFrom] = useState('');
  const [customTo, setCustomTo] = useState('');
  const [advanced, setAdvanced] = useState(false);
  const [searchFields, setSearchFields] = useState<SearchFields>(emptySearch);
  const [viewMode, setViewMode] = useState<'card' | 'table'>('card');
  const [expandedIds, setExpandedIds] = useState<Set<string>>(new Set());

  const pageSize = 25;

  const fetchEvents = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const params: Record<string, string | number | boolean | undefined> = {
        page,
        page_size: pageSize,
        time_range: timeRange,
      };
      if (timeRange === 'custom') {
        if (customFrom) params.date_from = customFrom;
        if (customTo) params.date_to = customTo;
      }
      if (searchFields.hostname) params.hostname = searchFields.hostname;
      if (searchFields.source) params.source = searchFields.source;
      if (searchFields.severity) params.severity = searchFields.severity;
      if (searchFields.event_type) params.event_type = searchFields.event_type;
      if (searchFields.username) params.username = searchFields.username;
      if (searchFields.source_ip) params.source_ip = searchFields.source_ip;
      if (searchFields.destination_ip) params.destination_ip = searchFields.destination_ip;
      if (searchFields.keyword) params.search = searchFields.keyword;

      const data = await fetchApi.get<PaginatedResponse<LogEvent>>('/events', params);
      setEvents(data.items);
      setTotalPages(data.total_pages);
      setTotalItems(data.total);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to load events');
    } finally {
      setLoading(false);
    }
  }, [page, timeRange, customFrom, customTo, searchFields]);

  useEffect(() => { fetchEvents(); }, [fetchEvents]);
  useEffect(() => { setPage(1); }, [timeRange, customFrom, customTo, searchFields]);

  const toggleExpand = (id: string) => {
    setExpandedIds((prev) => {
      const next = new Set(prev);
      if (next.has(id)) next.delete(id);
      else next.add(id);
      return next;
    });
  };

  const updateField = <K extends keyof SearchFields>(key: K, value: SearchFields[K]) => {
    setSearchFields((prev) => ({ ...prev, [key]: value }));
  };

  const clearSearch = () => setSearchFields(emptySearch);

  const formatTime = (ts: string) => {
    try { return format(parseISO(ts), 'MMM d, HH:mm:ss'); } catch { return ts; }
  };

  return (
    <div className="p-6 space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div className="flex items-center gap-3">
          <h1 className="text-2xl font-bold text-gray-100">Security Events</h1>
          {totalItems > 0 && (
            <span className="text-sm text-gray-500">{totalItems.toLocaleString()} events</span>
          )}
        </div>
        <div className="flex items-center gap-3">
          <div className="flex items-center bg-gray-800 rounded-lg border border-gray-700 p-0.5">
            {TIME_RANGES.map((tr) => (
              <button
                key={tr.value}
                onClick={() => setTimeRange(tr.value)}
                className={`px-3 py-1.5 text-xs font-medium rounded-md transition-colors ${
                  timeRange === tr.value
                    ? 'bg-blue-600 text-white'
                    : 'text-gray-400 hover:text-gray-200'
                }`}
              >
                {tr.label}
              </button>
            ))}
          </div>
          <button
            onClick={() => setAdvanced(!advanced)}
            className={`px-3 py-2 text-sm font-medium rounded-lg border transition-colors ${
              advanced ? 'bg-blue-600/20 text-blue-400 border-blue-500/30' : 'bg-gray-800 text-gray-300 border-gray-700 hover:bg-gray-700'
            }`}
          >
            Advanced
          </button>
          <div className="flex items-center bg-gray-800 rounded-lg border border-gray-700 p-0.5">
            <button
              onClick={() => setViewMode('card')}
              className={`p-1.5 rounded-md transition-colors ${viewMode === 'card' ? 'bg-blue-600 text-white' : 'text-gray-400 hover:text-gray-200'}`}
            >
              <LayoutList size={14} />
            </button>
            <button
              onClick={() => setViewMode('table')}
              className={`p-1.5 rounded-md transition-colors ${viewMode === 'table' ? 'bg-blue-600 text-white' : 'text-gray-400 hover:text-gray-200'}`}
            >
              <Columns size={14} />
            </button>
          </div>
        </div>
      </div>

      {timeRange === 'custom' && (
        <div className="flex items-center gap-4">
          <div>
            <label className="block text-xs text-gray-500 mb-1">From</label>
            <input type="datetime-local" value={customFrom} onChange={(e) => setCustomFrom(e.target.value)} className="px-3 py-2 text-sm bg-gray-800 border border-gray-700 rounded-lg text-gray-200 focus:ring-2 focus:ring-blue-500/40 focus:outline-none" />
          </div>
          <div>
            <label className="block text-xs text-gray-500 mb-1">To</label>
            <input type="datetime-local" value={customTo} onChange={(e) => setCustomTo(e.target.value)} className="px-3 py-2 text-sm bg-gray-800 border border-gray-700 rounded-lg text-gray-200 focus:ring-2 focus:ring-blue-500/40 focus:outline-none" />
          </div>
        </div>
      )}

      {advanced && (
        <div className="rounded-xl border border-gray-800 bg-gray-900 p-5">
          <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
            <div>
              <label className="block text-xs text-gray-500 uppercase mb-1">Hostname</label>
              <input type="text" value={searchFields.hostname} onChange={(e) => updateField('hostname', e.target.value)} placeholder="e.g. web-01" className="w-full px-3 py-2 text-sm bg-gray-800 border border-gray-700 rounded-lg text-gray-200 placeholder-gray-500 focus:ring-2 focus:ring-blue-500/40 focus:outline-none" />
            </div>
            <div>
              <label className="block text-xs text-gray-500 uppercase mb-1">Source</label>
              <input type="text" value={searchFields.source} onChange={(e) => updateField('source', e.target.value)} placeholder="e.g. syslog" className="w-full px-3 py-2 text-sm bg-gray-800 border border-gray-700 rounded-lg text-gray-200 placeholder-gray-500 focus:ring-2 focus:ring-blue-500/40 focus:outline-none" />
            </div>
            <div>
              <label className="block text-xs text-gray-500 uppercase mb-1">Severity</label>
              <select value={searchFields.severity} onChange={(e) => updateField('severity', e.target.value as Severity | '')} className="w-full px-3 py-2 text-sm bg-gray-800 border border-gray-700 rounded-lg text-gray-200 focus:ring-2 focus:ring-blue-500/40 focus:outline-none">
                <option value="">All</option>
                {SEVERITIES.map((s) => <option key={s} value={s}>{s}</option>)}
              </select>
            </div>
            <div>
              <label className="block text-xs text-gray-500 uppercase mb-1">Event Type</label>
              <input type="text" value={searchFields.event_type} onChange={(e) => updateField('event_type', e.target.value)} placeholder="e.g. login" className="w-full px-3 py-2 text-sm bg-gray-800 border border-gray-700 rounded-lg text-gray-200 placeholder-gray-500 focus:ring-2 focus:ring-blue-500/40 focus:outline-none" />
            </div>
            <div>
              <label className="block text-xs text-gray-500 uppercase mb-1">Username</label>
              <input type="text" value={searchFields.username} onChange={(e) => updateField('username', e.target.value)} placeholder="e.g. admin" className="w-full px-3 py-2 text-sm bg-gray-800 border border-gray-700 rounded-lg text-gray-200 placeholder-gray-500 focus:ring-2 focus:ring-blue-500/40 focus:outline-none" />
            </div>
            <div>
              <label className="block text-xs text-gray-500 uppercase mb-1">Source IP</label>
              <input type="text" value={searchFields.source_ip} onChange={(e) => updateField('source_ip', e.target.value)} placeholder="e.g. 10.0.0.1" className="w-full px-3 py-2 text-sm bg-gray-800 border border-gray-700 rounded-lg text-gray-200 placeholder-gray-500 focus:ring-2 focus:ring-blue-500/40 focus:outline-none font-mono" />
            </div>
            <div>
              <label className="block text-xs text-gray-500 uppercase mb-1">Destination IP</label>
              <input type="text" value={searchFields.destination_ip} onChange={(e) => updateField('destination_ip', e.target.value)} placeholder="e.g. 10.0.0.2" className="w-full px-3 py-2 text-sm bg-gray-800 border border-gray-700 rounded-lg text-gray-200 placeholder-gray-500 focus:ring-2 focus:ring-blue-500/40 focus:outline-none font-mono" />
            </div>
            <div>
              <label className="block text-xs text-gray-500 uppercase mb-1">Keyword</label>
              <input type="text" value={searchFields.keyword} onChange={(e) => updateField('keyword', e.target.value)} placeholder="Full text search" className="w-full px-3 py-2 text-sm bg-gray-800 border border-gray-700 rounded-lg text-gray-200 placeholder-gray-500 focus:ring-2 focus:ring-blue-500/40 focus:outline-none" />
            </div>
          </div>
          <div className="mt-3 flex justify-end">
            <button onClick={clearSearch} className="text-xs text-gray-500 hover:text-gray-300 transition-colors">Clear search fields</button>
          </div>
        </div>
      )}

      {error && !loading && (
        <div className="rounded-xl border border-red-500/30 bg-red-500/10 p-4 text-center">
          <p className="text-red-400 text-sm">{error}</p>
          <button onClick={fetchEvents} className="mt-2 text-xs text-red-300 underline">Retry</button>
        </div>
      )}

      {loading ? (
        <LoadingSpinner label="Loading events..." />
      ) : events.length === 0 ? (
        <EmptyState
          icon={<Clock size={40} />}
          title="No events found"
          description="Try adjusting your time range or search filters."
        />
      ) : viewMode === 'card' ? (
        <div className="space-y-2">
          {events.map((ev) => (
            <div
              key={ev.id}
              className={`rounded-xl border border-gray-800 bg-gray-900 border-l-4 ${borderColor[ev.severity]}`}
            >
              <div
                className="flex items-center gap-3 px-4 py-3 cursor-pointer hover:bg-gray-800/30 transition-colors"
                onClick={() => toggleExpand(ev.id)}
              >
                <SeverityBadge severity={ev.severity} />
                <span className="text-[10px] text-gray-500 font-mono whitespace-nowrap">{formatTime(ev.timestamp)}</span>
                <span className="px-2 py-0.5 text-[10px] font-medium bg-gray-800 text-gray-400 rounded capitalize">{ev.source}</span>
                <span className="text-xs text-gray-400">{ev.event_type}</span>
                <span className="text-sm text-gray-300 flex-1 truncate">{ev.description}</span>
                {ev.raw_log && (
                  <span className="text-gray-600">
                    {expandedIds.has(ev.id) ? <ChevronDown size={14} /> : <ChevronRight size={14} />}
                  </span>
                )}
              </div>
              <div className="px-4 pb-3 flex items-center gap-4 text-xs text-gray-500">
                <span className="font-mono">{ev.hostname}</span>
                {ev.username && <span>user: <span className="text-gray-400">{ev.username}</span></span>}
                {ev.source_ip && (
                  <span className="font-mono">
                    {ev.source_ip}
                    {ev.destination_ip && <span className="mx-1">&rarr;</span>}
                    {ev.destination_ip && <span className="font-mono">{ev.destination_ip}</span>}
                  </span>
                )}
              </div>
              {expandedIds.has(ev.id) && ev.raw_log && (
                <div className="px-4 pb-4">
                  <pre className="p-3 bg-gray-950 rounded-lg text-xs text-gray-400 font-mono overflow-x-auto max-h-48 overflow-y-auto border border-gray-800">
                    {ev.raw_log}
                  </pre>
                </div>
              )}
            </div>
          ))}
        </div>
      ) : (
        <div className="overflow-x-auto rounded-xl border border-gray-800 bg-gray-900">
          <table className="w-full text-sm">
            <thead>
              <tr className="border-b border-gray-800">
                <th className="px-4 py-3 text-left text-xs font-semibold text-gray-500 uppercase">Time</th>
                <th className="px-4 py-3 text-left text-xs font-semibold text-gray-500 uppercase">Severity</th>
                <th className="px-4 py-3 text-left text-xs font-semibold text-gray-500 uppercase">Source</th>
                <th className="px-4 py-3 text-left text-xs font-semibold text-gray-500 uppercase">Type</th>
                <th className="px-4 py-3 text-left text-xs font-semibold text-gray-500 uppercase">Description</th>
                <th className="px-4 py-3 text-left text-xs font-semibold text-gray-500 uppercase">Host</th>
                <th className="px-4 py-3 text-left text-xs font-semibold text-gray-500 uppercase">User</th>
                <th className="px-4 py-3 text-left text-xs font-semibold text-gray-500 uppercase">IP</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-gray-800/50">
              {events.map((ev) => (
                <tr key={ev.id} className="hover:bg-gray-800/40 transition-colors cursor-pointer" onClick={() => toggleExpand(ev.id)}>
                  <td className="px-4 py-3 text-xs text-gray-400 font-mono whitespace-nowrap">{formatTime(ev.timestamp)}</td>
                  <td className="px-4 py-3"><SeverityBadge severity={ev.severity} /></td>
                  <td className="px-4 py-3 text-xs text-gray-400 capitalize">{ev.source}</td>
                  <td className="px-4 py-3 text-xs text-gray-400">{ev.event_type}</td>
                  <td className="px-4 py-3 text-gray-300 max-w-xs truncate">{ev.description}</td>
                  <td className="px-4 py-3 text-xs text-gray-400 font-mono">{ev.hostname}</td>
                  <td className="px-4 py-3 text-xs text-gray-400">{ev.username || '—'}</td>
                  <td className="px-4 py-3 text-xs text-gray-400 font-mono">
                    {ev.source_ip || '—'}
                    {ev.destination_ip && <span className="mx-0.5">&rarr;</span>}
                    {ev.destination_ip}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      <Pagination page={page} totalPages={totalPages} onPageChange={setPage} totalItems={totalItems} />
    </div>
  );
}
