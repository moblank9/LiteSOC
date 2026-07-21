import { useState, useEffect, useCallback } from 'react';
import {
  Save,
  Loader2,
  Send,
  CheckCircle2,
  XCircle,
  AlertTriangle,
  Trash2,
  Download,
  RotateCcw,
  Server,
  Database,
  HardDrive,
  Wifi,
  Clock,
  Activity,
} from 'lucide-react';
import { fetchApi } from '@/utils/api';

interface GeneralSettings {
  org_name: string;
  timezone: string;
  language: string;
  session_timeout: number;
}

interface NotificationSettings {
  email_enabled: boolean;
  smtp_host: string;
  smtp_port: number;
  smtp_username: string;
  smtp_password: string;
  smtp_from: string;
  slack_webhook_url: string;
  teams_webhook_url: string;
  alert_severity_threshold: string;
}

interface DisplaySettings {
  refresh_interval: number;
  events_per_page: number;
  time_format: string;
  date_format: string;
}

interface SystemInfo {
  version: string;
  backend_status: string;
  database_status: string;
  redis_status: string;
  elasticsearch_status: string;
  uptime: string;
  total_events: number;
  total_alerts: number;
}

export default function SettingsPage() {
  const [activeSection, setActiveSection] = useState<'general' | 'notifications' | 'display' | 'system' | 'danger'>('general');

  const [general, setGeneral] = useState<GeneralSettings>({ org_name: '', timezone: 'UTC', language: 'en', session_timeout: 30 });
  const [notif, setNotif] = useState<NotificationSettings>({
    email_enabled: true, smtp_host: '', smtp_port: 587, smtp_username: '', smtp_password: '', smtp_from: '',
    slack_webhook_url: '', teams_webhook_url: '', alert_severity_threshold: 'high',
  });
  const [display, setDisplay] = useState<DisplaySettings>({ refresh_interval: 30, events_per_page: 25, time_format: '24h', date_format: 'YYYY-MM-DD' });
  const [sysInfo, setSysInfo] = useState<SystemInfo | null>(null);

  const [saving, setSaving] = useState(false);
  const [saveResult, setSaveResult] = useState<'success' | 'error' | null>(null);
  const [testResult, setTestResult] = useState<'success' | 'error' | null>(null);
  const [testLoading, setTestLoading] = useState(false);
  const [loading, setLoading] = useState(true);

  const [clearConfirm, setClearConfirm] = useState(false);
  const [resetConfirm, setResetConfirm] = useState(false);
  const [resetDoubleConfirm, setResetDoubleConfirm] = useState(false);
  const [clearLoading, setClearLoading] = useState(false);
  const [resetLoading, setResetLoading] = useState(false);
  const [exportLoading, setExportLoading] = useState(false);

  const fetchSettings = useCallback(async () => {
    setLoading(true);
    try {
      const [genData, notifData, dispData, sysData] = await Promise.allSettled([
        fetchApi<GeneralSettings>('/settings/general'),
        fetchApi<NotificationSettings>('/settings/notifications'),
        fetchApi<DisplaySettings>('/settings/display'),
        fetchApi<SystemInfo>('/settings/system-info'),
      ]);
      if (genData.status === 'fulfilled') setGeneral(genData.value);
      if (notifData.status === 'fulfilled') setNotif(notifData.value);
      if (dispData.status === 'fulfilled') setDisplay(dispData.value);
      if (sysData.status === 'fulfilled') setSysInfo(sysData.value);
    } catch {
      // use defaults
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    fetchSettings();
  }, [fetchSettings]);

  const saveGeneral = async () => {
    setSaving(true);
    setSaveResult(null);
    try {
      await fetchApi('/settings/general', { method: 'PUT', body: JSON.stringify(general) });
      setSaveResult('success');
    } catch {
      setSaveResult('error');
    } finally {
      setSaving(false);
      setTimeout(() => setSaveResult(null), 3000);
    }
  };

  const saveNotifications = async () => {
    setSaving(true);
    setSaveResult(null);
    try {
      await fetchApi('/settings/notifications', { method: 'PUT', body: JSON.stringify(notif) });
      setSaveResult('success');
    } catch {
      setSaveResult('error');
    } finally {
      setSaving(false);
      setTimeout(() => setSaveResult(null), 3000);
    }
  };

  const saveDisplay = async () => {
    setSaving(true);
    setSaveResult(null);
    try {
      await fetchApi('/settings/display', { method: 'PUT', body: JSON.stringify(display) });
      setSaveResult('success');
    } catch {
      setSaveResult('error');
    } finally {
      setSaving(false);
      setTimeout(() => setSaveResult(null), 3000);
    }
  };

  const testNotification = async () => {
    setTestLoading(true);
    setTestResult(null);
    try {
      await fetchApi('/settings/notifications/test', { method: 'POST' });
      setTestResult('success');
    } catch {
      setTestResult('error');
    } finally {
      setTestLoading(false);
      setTimeout(() => setTestResult(null), 4000);
    }
  };

  const handleClearEvents = async () => {
    if (!clearConfirm) {
      setClearConfirm(true);
      return;
    }
    setClearLoading(true);
    try {
      await fetchApi('/settings/clear-events', { method: 'POST' });
      setClearConfirm(false);
      fetchSettings();
    } catch {
      // silent
    } finally {
      setClearLoading(false);
    }
  };

  const handleResetSystem = async () => {
    if (!resetConfirm) {
      setResetConfirm(true);
      return;
    }
    if (!resetDoubleConfirm) {
      setResetDoubleConfirm(true);
      return;
    }
    setResetLoading(true);
    try {
      await fetchApi('/settings/reset', { method: 'POST' });
      setResetConfirm(false);
      setResetDoubleConfirm(false);
      fetchSettings();
    } catch {
      // silent
    } finally {
      setResetLoading(false);
    }
  };

  const handleExportData = async () => {
    setExportLoading(true);
    try {
      const data = await fetchApi<unknown>('/settings/export');
      const blob = new Blob([JSON.stringify(data, null, 2)], { type: 'application/json' });
      const url = URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = `litesoc-export-${new Date().toISOString().slice(0, 10)}.json`;
      a.click();
      URL.revokeObjectURL(url);
    } catch {
      // silent
    } finally {
      setExportLoading(false);
    }
  };

  const StatusDot = ({ status }: { status: string }) => (
    <span className={`inline-block w-2.5 h-2.5 rounded-full ${status === 'ok' || status === 'healthy' ? 'bg-green-500' : 'bg-red-500'}`} />
  );

  const sections = [
    { key: 'general' as const, label: 'General' },
    { key: 'notifications' as const, label: 'Notifications' },
    { key: 'display' as const, label: 'Display' },
    { key: 'system' as const, label: 'System Info' },
    { key: 'danger' as const, label: 'Danger Zone' },
  ];

  if (loading) {
    return (
      <div className="flex items-center justify-center h-[60vh]">
        <Loader2 size={24} className="animate-spin text-gray-500" />
      </div>
    );
  }

  return (
    <div className="p-6 space-y-6 max-w-4xl mx-auto">
      <div>
        <h1 className="text-2xl font-bold text-white">Settings</h1>
        <p className="text-sm text-gray-400 mt-1">Configure system settings and preferences</p>
      </div>

      {/* Section Navigation */}
      <div className="flex gap-1 bg-gray-900 border border-gray-800 rounded-lg p-1 flex-wrap">
        {sections.map((s) => (
          <button
            key={s.key}
            onClick={() => setActiveSection(s.key)}
            className={`px-4 py-2 rounded-md text-sm font-medium transition-colors ${
              activeSection === s.key
                ? 'bg-blue-600/20 text-blue-400'
                : s.key === 'danger'
                ? 'text-red-400 hover:text-red-300 hover:bg-gray-800/50'
                : 'text-gray-400 hover:text-gray-200 hover:bg-gray-800/50'
            }`}
          >
            {s.label}
          </button>
        ))}
      </div>

      {/* General Settings */}
      {activeSection === 'general' && (
        <div className="card space-y-5">
          <h2 className="text-lg font-semibold text-white">General Settings</h2>
          <div>
            <label className="block text-sm font-medium text-gray-300 mb-1.5">Organization Name</label>
            <input
              type="text"
              value={general.org_name}
              onChange={(e) => setGeneral({ ...general, org_name: e.target.value })}
              className="input-field w-full max-w-md"
              placeholder="My Organization"
            />
          </div>
          <div>
            <label className="block text-sm font-medium text-gray-300 mb-1.5">Timezone</label>
            <select
              value={general.timezone}
              onChange={(e) => setGeneral({ ...general, timezone: e.target.value })}
              className="input-field w-full max-w-md"
            >
              <option value="UTC">UTC</option>
              <option value="America/New_York">Eastern Time (US)</option>
              <option value="America/Chicago">Central Time (US)</option>
              <option value="America/Denver">Mountain Time (US)</option>
              <option value="America/Los_Angeles">Pacific Time (US)</option>
              <option value="Europe/London">London (GMT)</option>
              <option value="Europe/Berlin">Berlin (CET)</option>
              <option value="Asia/Tokyo">Tokyo (JST)</option>
              <option value="Asia/Shanghai">Shanghai (CST)</option>
              <option value="Australia/Sydney">Sydney (AEST)</option>
            </select>
          </div>
          <div>
            <label className="block text-sm font-medium text-gray-300 mb-1.5">Default Language</label>
            <select
              value={general.language}
              onChange={(e) => setGeneral({ ...general, language: e.target.value })}
              className="input-field w-full max-w-md"
            >
              <option value="en">English</option>
              <option value="es">Spanish</option>
              <option value="de">German</option>
              <option value="fr">French</option>
              <option value="ja">Japanese</option>
              <option value="zh">Chinese</option>
            </select>
          </div>
          <div>
            <label className="block text-sm font-medium text-gray-300 mb-1.5">Session Timeout (minutes)</label>
            <input
              type="number"
              value={general.session_timeout}
              onChange={(e) => setGeneral({ ...general, session_timeout: parseInt(e.target.value) || 30 })}
              className="input-field w-full max-w-md"
              min={5}
              max={480}
            />
          </div>
          <div className="flex items-center gap-3 pt-2">
            <button onClick={saveGeneral} disabled={saving} className="btn-primary flex items-center gap-2 text-sm">
              {saving ? <Loader2 size={14} className="animate-spin" /> : <Save size={14} />}
              Save Changes
            </button>
            {saveResult === 'success' && <span className="flex items-center gap-1.5 text-sm text-green-400"><CheckCircle2 size={14} /> Saved</span>}
            {saveResult === 'error' && <span className="flex items-center gap-1.5 text-sm text-red-400"><XCircle size={14} /> Failed to save</span>}
          </div>
        </div>
      )}

      {/* Notification Settings */}
      {activeSection === 'notifications' && (
        <div className="card space-y-5">
          <h2 className="text-lg font-semibold text-white">Notification Settings</h2>

          <div className="flex items-center justify-between max-w-md">
            <span className="text-sm text-gray-300">Email Notifications</span>
            <button
              onClick={() => setNotif({ ...notif, email_enabled: !notif.email_enabled })}
              className={`relative inline-flex h-6 w-11 items-center rounded-full transition-colors ${
                notif.email_enabled ? 'bg-blue-600' : 'bg-gray-700'
              }`}
            >
              <span
                className="inline-block h-4 w-4 rounded-full bg-white transition-transform"
                style={{ transform: `translateX(${notif.email_enabled ? '22px' : '4px'})` }}
              />
            </button>
          </div>

          {notif.email_enabled && (
            <div className="grid grid-cols-1 md:grid-cols-2 gap-4 p-4 bg-gray-800/30 rounded-lg border border-gray-800">
              <div>
                <label className="block text-xs font-medium text-gray-400 mb-1">SMTP Host</label>
                <input
                  type="text"
                  value={notif.smtp_host}
                  onChange={(e) => setNotif({ ...notif, smtp_host: e.target.value })}
                  className="input-field w-full text-sm"
                  placeholder="smtp.example.com"
                />
              </div>
              <div>
                <label className="block text-xs font-medium text-gray-400 mb-1">SMTP Port</label>
                <input
                  type="number"
                  value={notif.smtp_port}
                  onChange={(e) => setNotif({ ...notif, smtp_port: parseInt(e.target.value) || 587 })}
                  className="input-field w-full text-sm"
                />
              </div>
              <div>
                <label className="block text-xs font-medium text-gray-400 mb-1">Username</label>
                <input
                  type="text"
                  value={notif.smtp_username}
                  onChange={(e) => setNotif({ ...notif, smtp_username: e.target.value })}
                  className="input-field w-full text-sm"
                />
              </div>
              <div>
                <label className="block text-xs font-medium text-gray-400 mb-1">Password</label>
                <input
                  type="password"
                  value={notif.smtp_password}
                  onChange={(e) => setNotif({ ...notif, smtp_password: e.target.value })}
                  className="input-field w-full text-sm"
                />
              </div>
              <div className="md:col-span-2">
                <label className="block text-xs font-medium text-gray-400 mb-1">From Address</label>
                <input
                  type="email"
                  value={notif.smtp_from}
                  onChange={(e) => setNotif({ ...notif, smtp_from: e.target.value })}
                  className="input-field w-full text-sm"
                  placeholder="noreply@example.com"
                />
              </div>
            </div>
          )}

          <div>
            <label className="block text-sm font-medium text-gray-300 mb-1.5">Slack Webhook URL</label>
            <input
              type="text"
              value={notif.slack_webhook_url}
              onChange={(e) => setNotif({ ...notif, slack_webhook_url: e.target.value })}
              className="input-field w-full font-mono text-sm"
              placeholder="https://hooks.slack.com/services/..."
            />
          </div>
          <div>
            <label className="block text-sm font-medium text-gray-300 mb-1.5">Microsoft Teams Webhook URL</label>
            <input
              type="text"
              value={notif.teams_webhook_url}
              onChange={(e) => setNotif({ ...notif, teams_webhook_url: e.target.value })}
              className="input-field w-full font-mono text-sm"
              placeholder="https://outlook.office.com/webhook/..."
            />
          </div>
          <div>
            <label className="block text-sm font-medium text-gray-300 mb-1.5">Alert Severity Threshold for Notifications</label>
            <select
              value={notif.alert_severity_threshold}
              onChange={(e) => setNotif({ ...notif, alert_severity_threshold: e.target.value })}
              className="input-field w-full max-w-md"
            >
              <option value="critical">Critical only</option>
              <option value="high">High and above</option>
              <option value="medium">Medium and above</option>
              <option value="low">Low and above</option>
              <option value="info">All</option>
            </select>
          </div>

          <div className="flex items-center gap-3 pt-2">
            <button onClick={saveNotifications} disabled={saving} className="btn-primary flex items-center gap-2 text-sm">
              {saving ? <Loader2 size={14} className="animate-spin" /> : <Save size={14} />}
              Save Changes
            </button>
            <button onClick={testNotification} disabled={testLoading} className="btn-secondary flex items-center gap-2 text-sm">
              {testLoading ? <Loader2 size={14} className="animate-spin" /> : <Send size={14} />}
              Test Notification
            </button>
            {saveResult === 'success' && <span className="flex items-center gap-1.5 text-sm text-green-400"><CheckCircle2 size={14} /> Saved</span>}
            {saveResult === 'error' && <span className="flex items-center gap-1.5 text-sm text-red-400"><XCircle size={14} /> Failed</span>}
            {testResult === 'success' && <span className="flex items-center gap-1.5 text-sm text-green-400"><CheckCircle2 size={14} /> Test sent</span>}
            {testResult === 'error' && <span className="flex items-center gap-1.5 text-sm text-red-400"><XCircle size={14} /> Test failed</span>}
          </div>
        </div>
      )}

      {/* Display Settings */}
      {activeSection === 'display' && (
        <div className="card space-y-5">
          <h2 className="text-lg font-semibold text-white">Display Settings</h2>
          <div>
            <label className="block text-sm font-medium text-gray-300 mb-1.5">Dashboard Refresh Interval (seconds)</label>
            <input
              type="number"
              value={display.refresh_interval}
              onChange={(e) => setDisplay({ ...display, refresh_interval: parseInt(e.target.value) || 30 })}
              className="input-field w-full max-w-md"
              min={5}
              max={300}
            />
          </div>
          <div>
            <label className="block text-sm font-medium text-gray-300 mb-1.5">Events Per Page</label>
            <select
              value={display.events_per_page}
              onChange={(e) => setDisplay({ ...display, events_per_page: parseInt(e.target.value) })}
              className="input-field w-full max-w-md"
            >
              <option value={10}>10</option>
              <option value={25}>25</option>
              <option value={50}>50</option>
              <option value={100}>100</option>
            </select>
          </div>
          <div>
            <label className="block text-sm font-medium text-gray-300 mb-1.5">Time Format</label>
            <select
              value={display.time_format}
              onChange={(e) => setDisplay({ ...display, time_format: e.target.value })}
              className="input-field w-full max-w-md"
            >
              <option value="24h">24-hour (14:30)</option>
              <option value="12h">12-hour (2:30 PM)</option>
            </select>
          </div>
          <div>
            <label className="block text-sm font-medium text-gray-300 mb-1.5">Date Format</label>
            <select
              value={display.date_format}
              onChange={(e) => setDisplay({ ...display, date_format: e.target.value })}
              className="input-field w-full max-w-md"
            >
              <option value="YYYY-MM-DD">YYYY-MM-DD</option>
              <option value="DD/MM/YYYY">DD/MM/YYYY</option>
              <option value="MM/DD/YYYY">MM/DD/YYYY</option>
              <option value="DD.MM.YYYY">DD.MM.YYYY</option>
            </select>
          </div>
          <div className="flex items-center gap-3 pt-2">
            <button onClick={saveDisplay} disabled={saving} className="btn-primary flex items-center gap-2 text-sm">
              {saving ? <Loader2 size={14} className="animate-spin" /> : <Save size={14} />}
              Save Changes
            </button>
            {saveResult === 'success' && <span className="flex items-center gap-1.5 text-sm text-green-400"><CheckCircle2 size={14} /> Saved</span>}
            {saveResult === 'error' && <span className="flex items-center gap-1.5 text-sm text-red-400"><XCircle size={14} /> Failed</span>}
          </div>
        </div>
      )}

      {/* System Information */}
      {activeSection === 'system' && (
        <div className="card space-y-5">
          <h2 className="text-lg font-semibold text-white">System Information</h2>
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            <div className="flex items-center gap-3 p-4 bg-gray-800/40 rounded-lg border border-gray-800">
              <Server size={20} className="text-gray-400" />
              <div>
                <p className="text-xs text-gray-400">Backend Status</p>
                <div className="flex items-center gap-2 mt-0.5">
                  <StatusDot status={sysInfo?.backend_status || 'unknown'} />
                  <span className="text-sm text-gray-200 capitalize">{sysInfo?.backend_status || 'Unknown'}</span>
                </div>
              </div>
            </div>
            <div className="flex items-center gap-3 p-4 bg-gray-800/40 rounded-lg border border-gray-800">
              <Database size={20} className="text-gray-400" />
              <div>
                <p className="text-xs text-gray-400">Database Status</p>
                <div className="flex items-center gap-2 mt-0.5">
                  <StatusDot status={sysInfo?.database_status || 'unknown'} />
                  <span className="text-sm text-gray-200 capitalize">{sysInfo?.database_status || 'Unknown'}</span>
                </div>
              </div>
            </div>
            <div className="flex items-center gap-3 p-4 bg-gray-800/40 rounded-lg border border-gray-800">
              <HardDrive size={20} className="text-gray-400" />
              <div>
                <p className="text-xs text-gray-400">Redis Status</p>
                <div className="flex items-center gap-2 mt-0.5">
                  <StatusDot status={sysInfo?.redis_status || 'unknown'} />
                  <span className="text-sm text-gray-200 capitalize">{sysInfo?.redis_status || 'Unknown'}</span>
                </div>
              </div>
            </div>
            <div className="flex items-center gap-3 p-4 bg-gray-800/40 rounded-lg border border-gray-800">
              <Wifi size={20} className="text-gray-400" />
              <div>
                <p className="text-xs text-gray-400">Elasticsearch Status</p>
                <div className="flex items-center gap-2 mt-0.5">
                  <StatusDot status={sysInfo?.elasticsearch_status || 'unknown'} />
                  <span className="text-sm text-gray-200 capitalize">{sysInfo?.elasticsearch_status || 'Unknown'}</span>
                </div>
              </div>
            </div>
          </div>

          <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
            <div className="p-4 bg-gray-800/40 rounded-lg border border-gray-800">
              <p className="text-xs text-gray-400">Version</p>
              <p className="text-lg font-bold text-white mt-1">{sysInfo?.version || '1.0.0'}</p>
            </div>
            <div className="p-4 bg-gray-800/40 rounded-lg border border-gray-800">
              <p className="text-xs text-gray-400">Uptime</p>
              <p className="text-lg font-bold text-white mt-1">{sysInfo?.uptime || '—'}</p>
            </div>
            <div className="p-4 bg-gray-800/40 rounded-lg border border-gray-800">
              <p className="text-xs text-gray-400">Total Events Processed</p>
              <p className="text-lg font-bold text-white mt-1">{sysInfo?.total_events?.toLocaleString() || '0'}</p>
            </div>
          </div>
          <div className="p-4 bg-gray-800/40 rounded-lg border border-gray-800">
            <p className="text-xs text-gray-400">Total Alerts Generated</p>
            <p className="text-lg font-bold text-white mt-1">{sysInfo?.total_alerts?.toLocaleString() || '0'}</p>
          </div>
        </div>
      )}

      {/* Danger Zone */}
      {activeSection === 'danger' && (
        <div className="space-y-4">
          <div className="card border-red-500/20">
            <h2 className="text-lg font-semibold text-red-400 mb-4 flex items-center gap-2">
              <AlertTriangle size={20} />
              Danger Zone
            </h2>

            {/* Clear Events */}
            <div className="flex items-center justify-between p-4 bg-gray-800/30 rounded-lg border border-gray-800 mb-3">
              <div>
                <p className="text-sm font-medium text-gray-200">Clear All Events</p>
                <p className="text-xs text-gray-400 mt-0.5">Permanently delete all security events from the system</p>
              </div>
              <button
                onClick={handleClearEvents}
                disabled={clearLoading}
                className={`flex items-center gap-2 text-sm font-medium px-4 py-2 rounded-lg transition-colors ${
                  clearConfirm
                    ? 'bg-red-600 hover:bg-red-700 text-white'
                    : 'bg-gray-700 hover:bg-gray-600 text-gray-100'
                }`}
              >
                {clearLoading ? <Loader2 size={14} className="animate-spin" /> : <Trash2 size={14} />}
                {clearConfirm ? 'Confirm Clear' : 'Clear Events'}
              </button>
            </div>

            {/* Reset System */}
            <div className="flex items-center justify-between p-4 bg-gray-800/30 rounded-lg border border-gray-800 mb-3">
              <div>
                <p className="text-sm font-medium text-gray-200">Reset System</p>
                <p className="text-xs text-gray-400 mt-0.5">Reset all settings and data to factory defaults</p>
              </div>
              <button
                onClick={handleResetSystem}
                disabled={resetLoading}
                className={`flex items-center gap-2 text-sm font-medium px-4 py-2 rounded-lg transition-colors ${
                  resetDoubleConfirm
                    ? 'bg-red-600 hover:bg-red-700 text-white'
                    : resetConfirm
                    ? 'bg-red-500/50 hover:bg-red-600 text-white'
                    : 'bg-gray-700 hover:bg-gray-600 text-gray-100'
                }`}
              >
                {resetLoading ? <Loader2 size={14} className="animate-spin" /> : <RotateCcw size={14} />}
                {resetDoubleConfirm ? 'Click to Confirm Reset' : resetConfirm ? 'Are you sure?' : 'Reset System'}
              </button>
            </div>

            {/* Export Data */}
            <div className="flex items-center justify-between p-4 bg-gray-800/30 rounded-lg border border-gray-800">
              <div>
                <p className="text-sm font-medium text-gray-200">Export All Data</p>
                <p className="text-xs text-gray-400 mt-0.5">Download a complete JSON export of all system data</p>
              </div>
              <button
                onClick={handleExportData}
                disabled={exportLoading}
                className="btn-secondary flex items-center gap-2 text-sm"
              >
                {exportLoading ? <Loader2 size={14} className="animate-spin" /> : <Download size={14} />}
                Export
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
