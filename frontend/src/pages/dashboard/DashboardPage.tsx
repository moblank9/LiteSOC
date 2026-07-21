import { useState, useEffect, useCallback } from 'react';
import {
  AlertTriangle,
  Flame,
  Monitor,
  FileWarning,
  Lock,
  Shield,
} from 'lucide-react';
import { fetchApi } from '@/utils/api';
import type { DashboardStats, Alert } from '@/types';
import StatCard from '@/components/common/StatCard';
import SeverityBadge from '@/components/common/SeverityBadge';
import StatusBadge from '@/components/common/StatusBadge';
import LoadingSpinner from '@/components/common/LoadingSpinner';
import EventsTimelineChart from '@/components/charts/EventsTimelineChart';
import AlertsBySeverityChart from '@/components/charts/AlertsBySeverityChart';
import AgentStatusChart from '@/components/charts/AgentStatusChart';
import { format, parseISO } from 'date-fns';

export default function DashboardPage() {
  const [stats, setStats] = useState<DashboardStats | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const fetchData = useCallback(async () => {
    try {
      const data = await fetchApi.get<DashboardStats>('/dashboard/stats');
      setStats(data);
      setError(null);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to load dashboard');
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    fetchData();
    const interval = setInterval(fetchData, 30_000);
    return () => clearInterval(interval);
  }, [fetchData]);

  if (loading) {
    return (
      <div className="p-6 space-y-6">
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-6 gap-4">
          {Array.from({ length: 6 }).map((_, i) => (
            <div key={i} className="h-28 rounded-xl border border-gray-800 bg-gray-900 animate-pulse">
              <div className="p-5 space-y-3">
                <div className="h-3 bg-gray-800 rounded w-20" />
                <div className="h-7 bg-gray-800 rounded w-14" />
              </div>
            </div>
          ))}
        </div>
        <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
          <div className="lg:col-span-2 h-80 rounded-xl border border-gray-800 bg-gray-900 animate-pulse" />
          <div className="h-80 rounded-xl border border-gray-800 bg-gray-900 animate-pulse" />
        </div>
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
          <div className="h-96 rounded-xl border border-gray-800 bg-gray-900 animate-pulse" />
          <div className="h-96 rounded-xl border border-gray-800 bg-gray-900 animate-pulse" />
        </div>
      </div>
    );
  }

  if (error) {
    return (
      <div className="p-6">
        <div className="rounded-xl border border-red-500/30 bg-red-500/10 p-6 text-center">
          <AlertTriangle size={32} className="mx-auto mb-3 text-red-400" />
          <p className="text-red-400 font-medium">Failed to load dashboard</p>
          <p className="text-sm text-gray-400 mt-1">{error}</p>
          <button
            onClick={fetchData}
            className="mt-4 px-4 py-2 text-sm font-medium text-white bg-red-600 rounded-lg hover:bg-red-700 transition-colors"
          >
            Retry
          </button>
        </div>
      </div>
    );
  }

  if (!stats) return null;

  const formatTime = (ts: string) => {
    try { return format(parseISO(ts), 'HH:mm:ss'); } catch { return ts; }
  };

  return (
    <div className="p-6 space-y-6">
      <div className="flex items-center justify-between">
        <h1 className="text-2xl font-bold text-gray-100">Dashboard</h1>
        <div className="flex items-center gap-2 text-xs text-gray-500">
          <span className="w-2 h-2 rounded-full bg-green-500 animate-pulse" />
          Auto-refreshing every 30s
        </div>
      </div>

      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-6 gap-4">
        <StatCard
          label="Alerts Today"
          value={stats.alerts_today}
          icon={<AlertTriangle size={22} />}
          color="red"
        />
        <StatCard
          label="Critical Alerts"
          value={stats.critical_alerts}
          icon={<Flame size={22} />}
          color="red"
        />
        <StatCard
          label="Agents Online"
          value={`${stats.agents_online}/${stats.agents_total}`}
          icon={<Monitor size={22} />}
          color="green"
        />
        <StatCard
          label="Open Incidents"
          value={stats.open_incidents}
          icon={<FileWarning size={22} />}
          color="orange"
        />
        <StatCard
          label="Failed Logins"
          value={stats.failed_logins}
          icon={<Lock size={22} />}
          color="yellow"
        />
        <StatCard
          label="Blocked Threats"
          value={stats.blocked_threats}
          icon={<Shield size={22} />}
          color="blue"
        />
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        <div className="lg:col-span-2">
          <EventsTimelineChart data={stats.events_timeline} />
        </div>
        <div>
          <AlertsBySeverityChart data={stats.alerts_by_severity} />
        </div>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <div className="rounded-xl border border-gray-800 bg-gray-900">
          <div className="px-6 py-4 border-b border-gray-800">
            <h3 className="text-sm font-semibold text-gray-300">Recent Alerts</h3>
          </div>
          <div className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead>
                <tr className="border-b border-gray-800/50">
                  <th className="px-4 py-3 text-left text-xs font-semibold text-gray-500 uppercase">Time</th>
                  <th className="px-4 py-3 text-left text-xs font-semibold text-gray-500 uppercase">Severity</th>
                  <th className="px-4 py-3 text-left text-xs font-semibold text-gray-500 uppercase">Title</th>
                  <th className="px-4 py-3 text-left text-xs font-semibold text-gray-500 uppercase">Host</th>
                  <th className="px-4 py-3 text-left text-xs font-semibold text-gray-500 uppercase">Status</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-gray-800/50">
                {stats.recent_alerts.length === 0 ? (
                  <tr>
                    <td colSpan={5} className="px-4 py-8 text-center text-gray-500">No recent alerts</td>
                  </tr>
                ) : (
                  stats.recent_alerts.map((alert: Alert) => (
                    <tr key={alert.id} className="hover:bg-gray-800/40 transition-colors">
                      <td className="px-4 py-3 text-xs text-gray-400 font-mono whitespace-nowrap">
                        {formatTime(alert.created_at)}
                      </td>
                      <td className="px-4 py-3">
                        <SeverityBadge severity={alert.severity} />
                      </td>
                      <td className="px-4 py-3 text-gray-200 max-w-[220px] truncate">{alert.title}</td>
                      <td className="px-4 py-3 text-xs text-gray-400 font-mono">{alert.hostname}</td>
                      <td className="px-4 py-3">
                        <StatusBadge status={alert.status} />
                      </td>
                    </tr>
                  ))
                )}
              </tbody>
            </table>
          </div>
        </div>

        <div className="space-y-6">
          <AgentStatusChart
            online={stats.agent_status.online}
            offline={stats.agent_status.offline}
            error={stats.agent_status.error}
          />

          <div className="rounded-xl border border-gray-800 bg-gray-900 p-6">
            <h3 className="text-sm font-semibold text-gray-300 mb-4">Top Assets by Alerts</h3>
            {stats.top_assets.length === 0 ? (
              <p className="text-sm text-gray-500">No data</p>
            ) : (
              <div className="space-y-3">
                {stats.top_assets.map((asset, i) => (
                  <div key={asset.hostname} className="flex items-center gap-3">
                    <span className="text-xs font-bold text-gray-600 w-4">{i + 1}</span>
                    <span className="text-sm text-gray-300 font-mono truncate flex-1">{asset.hostname}</span>
                    <div className="flex items-center gap-2">
                      <div className="w-24 h-1.5 bg-gray-800 rounded-full overflow-hidden">
                        <div
                          className="h-full bg-red-500/60 rounded-full"
                          style={{
                            width: `${Math.min(
                              100,
                              (asset.alert_count / (stats.top_assets[0]?.alert_count || 1)) * 100
                            )}%`,
                          }}
                        />
                      </div>
                      <span className="text-xs font-semibold text-gray-400 w-6 text-right">{asset.alert_count}</span>
                    </div>
                  </div>
                ))}
              </div>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}
