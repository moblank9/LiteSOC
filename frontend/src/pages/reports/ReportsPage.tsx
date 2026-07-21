import { useState, useEffect, useCallback } from 'react';
import { Plus, FileText } from 'lucide-react';
import { fetchApi } from '@/utils/api';
import type { Report, ReportType, ReportContent, PaginatedResponse } from '@/types';
import DataTable, { type Column } from '@/components/common/DataTable';
import Badge from '@/components/common/Badge';
import Modal from '@/components/common/Modal';
import Pagination from '@/components/common/Pagination';
import LoadingSpinner from '@/components/common/LoadingSpinner';
import { format, parseISO } from 'date-fns';

const REPORT_TYPES: ReportType[] = ['daily', 'weekly', 'monthly', 'incident', 'custom'];

interface ReportForm {
  type: ReportType;
  period_start: string;
  period_end: string;
}

export default function ReportsPage() {
  const [reports, setReports] = useState<Report[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [page, setPage] = useState(1);
  const [totalPages, setTotalPages] = useState(1);
  const [totalItems, setTotalItems] = useState(0);
  const [generateOpen, setGenerateOpen] = useState(false);
  const [form, setForm] = useState<ReportForm>({ type: 'daily', period_start: '', period_end: '' });
  const [formLoading, setFormLoading] = useState(false);
  const [viewReport, setViewReport] = useState<Report | null>(null);
  const [viewLoading, setViewLoading] = useState(false);

  const pageSize = 20;

  const fetchReports = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const data = await fetchApi.get<PaginatedResponse<Report>>('/reports', { page, page_size: pageSize });
      setReports(data.items);
      setTotalPages(data.total_pages);
      setTotalItems(data.total);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to load reports');
    } finally {
      setLoading(false);
    }
  }, [page]);

  useEffect(() => { fetchReports(); }, [fetchReports]);

  const generateReport = async () => {
    setFormLoading(true);
    try {
      await fetchApi.post('/reports', form);
      setGenerateOpen(false);
      setForm({ type: 'daily', period_start: '', period_end: '' });
      fetchReports();
    } catch {} finally { setFormLoading(false); }
  };

  const openView = async (report: Report) => {
    setViewReport(report);
    setViewLoading(true);
    try {
      const full = await fetchApi.get<Report>(`/reports/${report.id}`);
      setViewReport(full);
    } catch {} finally { setViewLoading(false); }
  };

  const deleteReport = async (id: string, e: React.MouseEvent) => {
    e.stopPropagation();
    try {
      await fetchApi.delete(`/reports/${id}`);
      fetchReports();
    } catch {}
  };

  const formatDate = (ts: string) => {
    try { return format(parseISO(ts), 'MMM d, yyyy'); } catch { return ts; }
  };

  const columns: Column<Report>[] = [
    {
      key: 'title',
      header: 'Title',
      render: (r) => (
        <div className="flex items-center gap-2">
          <FileText size={14} className="text-gray-500 flex-shrink-0" />
          <span className="text-gray-200 font-medium">{r.title}</span>
        </div>
      ),
    },
    {
      key: 'type',
      header: 'Type',
      render: (r) => (
        <Badge variant={r.type === 'incident' ? 'danger' : 'info'}>{r.type}</Badge>
      ),
    },
    {
      key: 'period',
      header: 'Period',
      render: (r) => (
        <span className="text-xs text-gray-400 whitespace-nowrap">
          {formatDate(r.period_start)} &mdash; {formatDate(r.period_end)}
        </span>
      ),
    },
    {
      key: 'created_by',
      header: 'Created By',
      render: (r) => <span className="text-gray-400">{r.created_by}</span>,
    },
    {
      key: 'created_at',
      header: 'Created At',
      sortable: true,
      render: (r) => {
        try { return <span className="text-xs text-gray-400 whitespace-nowrap">{format(parseISO(r.created_at), 'MMM d, HH:mm')}</span>; }
        catch { return <span className="text-xs text-gray-400">{r.created_at}</span>; }
      },
    },
    {
      key: 'status',
      header: 'Status',
      render: (r) => {
        const v = r.status === 'completed' ? 'success' : r.status === 'failed' ? 'danger' : 'default';
        return <Badge variant={v as 'success' | 'danger' | 'default'}>{r.status}</Badge>;
      },
    },
  ];

  const renderReportContent = (content: ReportContent) => (
    <div className="space-y-6">
      <div className="grid grid-cols-2 sm:grid-cols-4 gap-4">
        {[
          { label: 'Total Alerts', value: content.summary.total_alerts, color: 'text-gray-100' },
          { label: 'Critical Alerts', value: content.summary.critical_alerts, color: 'text-red-400' },
          { label: 'Total Incidents', value: content.summary.total_incidents, color: 'text-orange-400' },
          { label: 'Online Assets', value: `${content.summary.online_assets}/${content.summary.total_assets}`, color: 'text-green-400' },
        ].map((s) => (
          <div key={s.label} className="rounded-lg bg-gray-800/50 p-4 text-center">
            <p className={`text-2xl font-bold ${s.color}`}>{s.value}</p>
            <p className="text-xs text-gray-500 mt-1">{s.label}</p>
          </div>
        ))}
      </div>

      {content.alert_breakdown.length > 0 && (
        <div>
          <h4 className="text-xs text-gray-500 uppercase font-semibold mb-3">Alert Breakdown</h4>
          <div className="space-y-2">
            {content.alert_breakdown.map((item) => (
              <div key={item.severity} className="flex items-center gap-3">
                <span className="w-20 text-xs text-gray-400 capitalize">{item.severity}</span>
                <div className="flex-1 h-2 bg-gray-800 rounded-full overflow-hidden">
                  <div
                    className="h-full rounded-full bg-blue-500"
                    style={{ width: `${Math.min(100, (item.count / Math.max(...content.alert_breakdown.map((b) => b.count), 1)) * 100)}%` }}
                  />
                </div>
                <span className="text-xs font-semibold text-gray-300 w-8 text-right">{item.count}</span>
              </div>
            ))}
          </div>
        </div>
      )}

      {content.top_threats.length > 0 && (
        <div>
          <h4 className="text-xs text-gray-500 uppercase font-semibold mb-3">Top Threats</h4>
          <div className="space-y-1.5">
            {content.top_threats.map((threat, i) => (
              <div key={i} className="flex items-center gap-2 text-sm">
                <span className="text-gray-600 w-4 text-right">{i + 1}.</span>
                <span className="text-gray-300">{threat}</span>
              </div>
            ))}
          </div>
        </div>
      )}

      <div>
        <h4 className="text-xs text-gray-500 uppercase font-semibold mb-3">Endpoint Health</h4>
        <div className="flex gap-4">
          <div className="flex items-center gap-2 text-sm">
            <span className="w-2.5 h-2.5 rounded-full bg-green-500" />
            <span className="text-gray-400">Online:</span>
            <span className="font-semibold text-gray-200">{content.endpoint_health.online}</span>
          </div>
          <div className="flex items-center gap-2 text-sm">
            <span className="w-2.5 h-2.5 rounded-full bg-gray-500" />
            <span className="text-gray-400">Offline:</span>
            <span className="font-semibold text-gray-200">{content.endpoint_health.offline}</span>
          </div>
          <div className="flex items-center gap-2 text-sm">
            <span className="w-2.5 h-2.5 rounded-full bg-red-500" />
            <span className="text-gray-400">Error:</span>
            <span className="font-semibold text-gray-200">{content.endpoint_health.error}</span>
          </div>
        </div>
      </div>
    </div>
  );

  return (
    <div className="p-6 space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <h1 className="text-2xl font-bold text-gray-100">Reports</h1>
        <button
          onClick={() => setGenerateOpen(true)}
          className="flex items-center gap-2 px-4 py-2 text-sm font-medium bg-blue-600 text-white rounded-lg hover:bg-blue-700 transition-colors"
        >
          <Plus size={16} />
          Generate Report
        </button>
      </div>

      {error && !loading && (
        <div className="rounded-xl border border-red-500/30 bg-red-500/10 p-4 text-center">
          <p className="text-red-400 text-sm">{error}</p>
          <button onClick={fetchReports} className="mt-2 text-xs text-red-300 underline">Retry</button>
        </div>
      )}

      <DataTable
        columns={columns}
        data={reports}
        loading={loading}
        getRowId={(r) => r.id}
        onRowClick={openView}
        emptyTitle="No reports yet"
        emptyDescription="Generate your first report to get started."
      />

      <Pagination page={page} totalPages={totalPages} onPageChange={setPage} totalItems={totalItems} />

      <Modal
        open={generateOpen}
        onClose={() => setGenerateOpen(false)}
        title="Generate Report"
        size="md"
        footer={
          <div className="flex gap-3">
            <button onClick={() => setGenerateOpen(false)} className="px-4 py-2 text-sm text-gray-400 hover:text-gray-200 transition-colors">Cancel</button>
            <button
              onClick={generateReport}
              disabled={!form.period_start || !form.period_end || formLoading}
              className="px-4 py-2 text-sm font-medium bg-blue-600 text-white rounded-lg hover:bg-blue-700 disabled:opacity-50 transition-colors"
            >
              {formLoading ? 'Generating...' : 'Generate'}
            </button>
          </div>
        }
      >
        <div className="space-y-4">
          <div>
            <label className="block text-xs font-semibold text-gray-400 uppercase mb-1.5">Report Type</label>
            <select
              value={form.type}
              onChange={(e) => setForm((p) => ({ ...p, type: e.target.value as ReportType }))}
              className="w-full px-3 py-2 text-sm bg-gray-800 border border-gray-700 rounded-lg text-gray-200 focus:ring-2 focus:ring-blue-500/40 focus:outline-none"
            >
              {REPORT_TYPES.map((t) => <option key={t} value={t}>{t.charAt(0).toUpperCase() + t.slice(1)}</option>)}
            </select>
          </div>
          <div className="grid grid-cols-2 gap-4">
            <div>
              <label className="block text-xs font-semibold text-gray-400 uppercase mb-1.5">Period Start</label>
              <input
                type="date"
                value={form.period_start}
                onChange={(e) => setForm((p) => ({ ...p, period_start: e.target.value }))}
                className="w-full px-3 py-2 text-sm bg-gray-800 border border-gray-700 rounded-lg text-gray-200 focus:ring-2 focus:ring-blue-500/40 focus:outline-none"
              />
            </div>
            <div>
              <label className="block text-xs font-semibold text-gray-400 uppercase mb-1.5">Period End</label>
              <input
                type="date"
                value={form.period_end}
                onChange={(e) => setForm((p) => ({ ...p, period_end: e.target.value }))}
                className="w-full px-3 py-2 text-sm bg-gray-800 border border-gray-700 rounded-lg text-gray-200 focus:ring-2 focus:ring-blue-500/40 focus:outline-none"
              />
            </div>
          </div>
        </div>
      </Modal>

      <Modal
        open={!!viewReport}
        onClose={() => setViewReport(null)}
        title={viewReport?.title ?? 'Report'}
        size="xl"
      >
        {viewLoading ? (
          <LoadingSpinner label="Loading report..." />
        ) : viewReport && (
          <div className="space-y-6">
            <div className="flex items-center gap-4 text-sm text-gray-400">
              <Badge variant={viewReport.type === 'incident' ? 'danger' : 'info'}>{viewReport.type}</Badge>
              <span>{formatDate(viewReport.period_start)} &mdash; {formatDate(viewReport.period_end)}</span>
              <span>by {viewReport.created_by}</span>
            </div>
            {viewReport.content ? (
              renderReportContent(viewReport.content)
            ) : (
              <div className="text-center py-8 text-gray-500 text-sm">
                Report content is being generated. Check back soon.
              </div>
            )}
          </div>
        )}
      </Modal>
    </div>
  );
}
