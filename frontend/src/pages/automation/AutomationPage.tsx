import { useState, useEffect, useCallback } from 'react';
import {
  Plus,
  X,
  Trash2,
  Play,
  Loader2,
  Settings,
  ChevronDown,
  ChevronUp,
  GripVertical,
  Edit2,
  Zap,
  Mail,
  MessageSquare,
  Bell,
  CheckCircle2,
  XCircle,
  Clock,
  AlertTriangle,
  Eye,
  Send,
} from 'lucide-react';
import { fetchApi } from '@/utils/api';
import { Playbook, PlaybookAction, PlaybookExecutionLog, PaginatedResponse } from '@/types';

type Tab = 'playbooks' | 'executions' | 'settings';

const ACTION_TYPES = [
  { value: 'kill_process', label: 'Kill Process' },
  { value: 'quarantine_host', label: 'Quarantine Host' },
  { value: 'block_ip', label: 'Block IP' },
  { value: 'disable_account', label: 'Disable Account' },
  { value: 'send_notification', label: 'Send Notification' },
  { value: 'create_ticket', label: 'Create Ticket' },
  { value: 'collect_logs', label: 'Collect Logs' },
  { value: 'run_script', label: 'Run Script' },
  { value: 'isolate_endpoint', label: 'Isolate Endpoint' },
  { value: 'restart_service', label: 'Restart Service' },
  { value: 'update_alert', label: 'Update Alert' },
  { value: 'update_incident', label: 'Update Incident' },
];

const TRIGGER_TYPES = ['Manual', 'Alert', 'Incident', 'Scheduled'];

interface PlaybookForm {
  name: string;
  description: string;
  trigger_type: string;
  trigger_value: string;
  actions: PlaybookAction[];
}

const emptyForm: PlaybookForm = {
  name: '',
  description: '',
  trigger_type: 'Manual',
  trigger_value: '',
  actions: [],
};

const EXECUTION_STATUS_COLORS: Record<string, string> = {
  success: 'bg-green-500/20 text-green-400 border border-green-500/30',
  failure: 'bg-red-500/20 text-red-400 border border-red-500/30',
  running: 'bg-blue-500/20 text-blue-400 border border-blue-500/30',
  pending: 'bg-yellow-500/20 text-yellow-400 border border-yellow-500/30',
  cancelled: 'bg-gray-500/20 text-gray-400 border border-gray-500/30',
};

export default function AutomationPage() {
  const [activeTab, setActiveTab] = useState<Tab>('playbooks');
  const [playbooks, setPlaybooks] = useState<Playbook[]>([]);
  const [playbooksLoading, setPlaybooksLoading] = useState(false);

  const [showPlaybookModal, setShowPlaybookModal] = useState(false);
  const [editingPlaybook, setEditingPlaybook] = useState<Playbook | null>(null);
  const [form, setForm] = useState<PlaybookForm>(emptyForm);
  const [saving, setSaving] = useState(false);
  const [formError, setFormError] = useState('');

  const [showExecuteModal, setShowExecuteModal] = useState<Playbook | null>(null);
  const [executeContext, setExecuteContext] = useState({ alert_id: '', incident_id: '' });
  const [executing, setExecuting] = useState(false);

  const [executions, setExecutions] = useState<PlaybookExecutionLog[]>([]);
  const [executionsLoading, setExecutionsLoading] = useState(false);
  const [viewExecution, setViewExecution] = useState<PlaybookExecutionLog | null>(null);

  const [notifySettings, setNotifySettings] = useState({ email: '', slack_webhook: '', teams_webhook: '' });
  const [testResult, setTestResult] = useState<'success' | 'failure' | null>(null);
  const [testLoading, setTestLoading] = useState(false);

  const fetchPlaybooks = useCallback(async () => {
    setPlaybooksLoading(true);
    try {
      const data = await fetchApi<PaginatedResponse<Playbook>>('/playbooks');
      setPlaybooks(data.items || []);
    } catch {
      setPlaybooks([]);
    } finally {
      setPlaybooksLoading(false);
    }
  }, []);

  const fetchExecutions = useCallback(async () => {
    setExecutionsLoading(true);
    try {
      const data = await fetchApi<PaginatedResponse<PlaybookExecutionLog>>('/playbooks/executions');
      setExecutions(data.items || []);
    } catch {
      setExecutions([]);
    } finally {
      setExecutionsLoading(false);
    }
  }, []);

  useEffect(() => {
    if (activeTab === 'playbooks') fetchPlaybooks();
    if (activeTab === 'executions') fetchExecutions();
  }, [activeTab, fetchPlaybooks, fetchExecutions]);

  const openCreateModal = () => {
    setEditingPlaybook(null);
    setForm(emptyForm);
    setFormError('');
    setShowPlaybookModal(true);
  };

  const openEditModal = (pb: Playbook) => {
    setEditingPlaybook(pb);
    setForm({
      name: pb.name,
      description: pb.description,
      trigger_type: pb.trigger_type,
      trigger_value: pb.trigger_value,
      actions: [...pb.actions],
    });
    setFormError('');
    setShowPlaybookModal(true);
  };

  const handleSavePlaybook = async () => {
    setFormError('');
    if (!form.name.trim()) {
      setFormError('Name is required');
      return;
    }
    setSaving(true);
    try {
      const body = {
        name: form.name,
        description: form.description,
        trigger_type: form.trigger_type,
        trigger_value: form.trigger_value,
        actions: form.actions.map((a, i) => ({ ...a, order: i + 1 })),
        is_enabled: editingPlaybook?.is_enabled ?? true,
      };
      if (editingPlaybook) {
        await fetchApi(`/playbooks/${editingPlaybook.id}`, { method: 'PUT', body: JSON.stringify(body) });
      } else {
        await fetchApi('/playbooks', { method: 'POST', body: JSON.stringify(body) });
      }
      setShowPlaybookModal(false);
      fetchPlaybooks();
    } catch (err) {
      setFormError(err instanceof Error ? err.message : 'Failed to save');
    } finally {
      setSaving(false);
    }
  };

  const handleTogglePlaybook = async (pb: Playbook) => {
    try {
      await fetchApi(`/playbooks/${pb.id}`, {
        method: 'PATCH',
        body: JSON.stringify({ is_enabled: !pb.is_enabled }),
      });
      fetchPlaybooks();
    } catch {
      // silent
    }
  };

  const handleDeletePlaybook = async (id: number) => {
    if (!confirm('Delete this playbook?')) return;
    try {
      await fetchApi(`/playbooks/${id}`, { method: 'DELETE' });
      fetchPlaybooks();
    } catch {
      // silent
    }
  };

  const handleExecute = async () => {
    if (!showExecuteModal) return;
    setExecuting(true);
    try {
      const body: Record<string, unknown> = {};
      if (executeContext.alert_id) body.alert_id = parseInt(executeContext.alert_id);
      if (executeContext.incident_id) body.incident_id = parseInt(executeContext.incident_id);
      await fetchApi(`/playbooks/${showExecuteModal.id}/execute`, { method: 'POST', body: JSON.stringify(body) });
      setShowExecuteModal(false);
      setExecuteContext({ alert_id: '', incident_id: '' });
      fetchPlaybooks();
    } catch {
      // silent
    } finally {
      setExecuting(false);
    }
  };

  const addAction = () => {
    setForm({
      ...form,
      actions: [...form.actions, { order: form.actions.length + 1, type: 'send_notification', parameters: {} }],
    });
  };

  const removeAction = (index: number) => {
    setForm({
      ...form,
      actions: form.actions.filter((_, i) => i !== index),
    });
  };

  const updateAction = (index: number, field: string, value: string) => {
    const updated = [...form.actions];
    if (field === 'type') {
      updated[index] = { ...updated[index], type: value };
    } else {
      updated[index] = { ...updated[index], parameters: { ...updated[index].parameters, [field]: value } };
    }
    setForm({ ...form, actions: updated });
  };

  const moveAction = (index: number, direction: -1 | 1) => {
    const newIndex = index + direction;
    if (newIndex < 0 || newIndex >= form.actions.length) return;
    const updated = [...form.actions];
    [updated[index], updated[newIndex]] = [updated[newIndex], updated[index]];
    setForm({ ...form, actions: updated });
  };

  const handleTestNotification = async () => {
    setTestLoading(true);
    setTestResult(null);
    try {
      await fetchApi('/settings/notifications/test', { method: 'POST', body: JSON.stringify(notifySettings) });
      setTestResult('success');
    } catch {
      setTestResult('failure');
    } finally {
      setTestLoading(false);
      setTimeout(() => setTestResult(null), 4000);
    }
  };

  const formatDate = (s: string | null) => {
    if (!s) return '—';
    return new Date(s).toLocaleString();
  };

  const tabs: { key: Tab; label: string; icon: React.ReactNode }[] = [
    { key: 'playbooks', label: 'Playbooks', icon: <Zap size={16} /> },
    { key: 'executions', label: 'Executions', icon: <Clock size={16} /> },
    { key: 'settings', label: 'Settings', icon: <Settings size={16} /> },
  ];

  return (
    <div className="p-6 space-y-6 max-w-7xl mx-auto">
      <div>
        <h1 className="text-2xl font-bold text-white">Automation</h1>
        <p className="text-sm text-gray-400 mt-1">Manage playbooks, executions, and automation settings</p>
      </div>

      {/* Tabs */}
      <div className="flex gap-1 bg-gray-900 border border-gray-800 rounded-lg p-1 w-fit">
        {tabs.map((tab) => (
          <button
            key={tab.key}
            onClick={() => setActiveTab(tab.key)}
            className={`flex items-center gap-2 px-4 py-2 rounded-md text-sm font-medium transition-colors ${
              activeTab === tab.key
                ? 'bg-blue-600/20 text-blue-400'
                : 'text-gray-400 hover:text-gray-200 hover:bg-gray-800/50'
            }`}
          >
            {tab.icon}
            {tab.label}
          </button>
        ))}
      </div>

      {/* Playbooks Tab */}
      {activeTab === 'playbooks' && (
        <div>
          <div className="flex justify-end mb-4">
            <button onClick={openCreateModal} className="btn-primary flex items-center gap-2">
              <Plus size={16} />
              Create Playbook
            </button>
          </div>

          {playbooksLoading ? (
            <div className="flex items-center justify-center py-12">
              <Loader2 size={24} className="animate-spin text-gray-500" />
            </div>
          ) : playbooks.length === 0 ? (
            <div className="card text-center py-12">
              <Zap size={40} className="mx-auto text-gray-700 mb-3" />
              <p className="text-gray-400">No playbooks created yet</p>
              <button onClick={openCreateModal} className="btn-primary mt-4 text-sm">
                Create your first playbook
              </button>
            </div>
          ) : (
            <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-4">
              {playbooks.map((pb) => (
                <div key={pb.id} className="card flex flex-col">
                  <div className="flex items-start justify-between mb-3">
                    <div className="flex-1 min-w-0">
                      <h3 className="text-sm font-semibold text-white truncate">{pb.name}</h3>
                      <p className="text-xs text-gray-400 mt-1 line-clamp-2">{pb.description || 'No description'}</p>
                    </div>
                    <button
                      onClick={() => handleTogglePlaybook(pb)}
                      className={`ml-2 shrink-0 relative inline-flex h-5 w-9 items-center rounded-full transition-colors ${
                        pb.is_enabled ? 'bg-blue-600' : 'bg-gray-700'
                      }`}
                    >
                      <span
                        className={`inline-block h-3.5 w-3.5 rounded-full bg-white transition-transform ${
                          pb.is_enabled ? 'translate-x-4.5' : 'translate-x-0.5'
                        }`}
                        style={{ transform: `translateX(${pb.is_enabled ? '18px' : '2px'})` }}
                      />
                    </button>
                  </div>

                  <div className="flex items-center gap-2 mb-3 flex-wrap">
                    <span className="text-[10px] font-medium px-2 py-0.5 rounded-full bg-gray-800 text-gray-400 border border-gray-700">
                      {pb.trigger_type}
                    </span>
                    <span className="text-[10px] text-gray-500">{pb.actions.length} actions</span>
                    <span className="text-[10px] text-gray-500">Run {pb.execution_count}x</span>
                  </div>

                  <div className="text-[11px] text-gray-500 mb-3">
                    Created {formatDate(pb.created_at)}
                  </div>

                  <div className="flex items-center gap-2 mt-auto pt-3 border-t border-gray-800">
                    <button
                      onClick={() => openEditModal(pb)}
                      className="flex items-center gap-1.5 px-2.5 py-1.5 rounded text-xs text-gray-400 hover:text-white hover:bg-gray-800 transition-colors"
                    >
                      <Edit2 size={12} />
                      Edit
                    </button>
                    <button
                      onClick={() => {
                        setShowExecuteModal(pb);
                        setExecuteContext({ alert_id: '', incident_id: '' });
                      }}
                      className="flex items-center gap-1.5 px-2.5 py-1.5 rounded text-xs text-green-400 hover:text-green-300 hover:bg-green-500/10 transition-colors"
                    >
                      <Play size={12} />
                      Execute
                    </button>
                    <button
                      onClick={() => handleDeletePlaybook(pb.id)}
                      className="ml-auto flex items-center gap-1.5 px-2.5 py-1.5 rounded text-xs text-gray-500 hover:text-red-400 hover:bg-red-500/10 transition-colors"
                    >
                      <Trash2 size={12} />
                      Delete
                    </button>
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>
      )}

      {/* Executions Tab */}
      {activeTab === 'executions' && (
        <div>
          {executionsLoading ? (
            <div className="flex items-center justify-center py-12">
              <Loader2 size={24} className="animate-spin text-gray-500" />
            </div>
          ) : executions.length === 0 ? (
            <div className="card text-center py-12">
              <Clock size={40} className="mx-auto text-gray-700 mb-3" />
              <p className="text-gray-400">No executions yet</p>
            </div>
          ) : (
            <div className="card overflow-x-auto">
              <table className="w-full text-sm">
                <thead>
                  <tr className="border-b border-gray-800">
                    <th className="text-left py-3 px-4 text-gray-400 font-medium">Playbook</th>
                    <th className="text-left py-3 px-4 text-gray-400 font-medium">Trigger</th>
                    <th className="text-left py-3 px-4 text-gray-400 font-medium">Status</th>
                    <th className="text-left py-3 px-4 text-gray-400 font-medium">Started</th>
                    <th className="text-left py-3 px-4 text-gray-400 font-medium">Completed</th>
                    <th className="text-left py-3 px-4 text-gray-400 font-medium">Executed By</th>
                    <th className="text-left py-3 px-4 text-gray-400 font-medium">Actions</th>
                  </tr>
                </thead>
                <tbody>
                  {executions.map((ex) => (
                    <tr key={ex.id} className="border-b border-gray-800/50 hover:bg-gray-800/30">
                      <td className="py-3 px-4 text-gray-200">{ex.playbook?.name || `#${ex.playbook_id}`}</td>
                      <td className="py-3 px-4 text-gray-400 text-xs">{ex.triggered_by || '—'}</td>
                      <td className="py-3 px-4">
                        <span className={`text-xs font-medium px-2 py-0.5 rounded-full ${EXECUTION_STATUS_COLORS[ex.status] || ''}`}>
                          {ex.status}
                        </span>
                      </td>
                      <td className="py-3 px-4 text-gray-400 text-xs">{formatDate(ex.started_at)}</td>
                      <td className="py-3 px-4 text-gray-400 text-xs">{formatDate(ex.completed_at)}</td>
                      <td className="py-3 px-4 text-gray-400 text-xs">{ex.triggered_by || '—'}</td>
                      <td className="py-3 px-4">
                        <button
                          onClick={() => setViewExecution(ex)}
                          className="p-1.5 rounded text-gray-400 hover:text-white hover:bg-gray-800 transition-colors"
                        >
                          <Eye size={14} />
                        </button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>
      )}

      {/* Settings Tab */}
      {activeTab === 'settings' && (
        <div className="max-w-2xl space-y-6">
          <div className="card space-y-4">
            <h2 className="text-lg font-semibold text-white">Notification Channels</h2>
            <div>
              <label className="block text-sm font-medium text-gray-300 mb-1.5">Email Address</label>
              <input
                type="email"
                value={notifySettings.email}
                onChange={(e) => setNotifySettings({ ...notifySettings, email: e.target.value })}
                className="input-field w-full"
                placeholder="admin@example.com"
              />
            </div>
            <div>
              <label className="block text-sm font-medium text-gray-300 mb-1.5">Slack Webhook URL</label>
              <input
                type="text"
                value={notifySettings.slack_webhook}
                onChange={(e) => setNotifySettings({ ...notifySettings, slack_webhook: e.target.value })}
                className="input-field w-full font-mono text-sm"
                placeholder="https://hooks.slack.com/services/..."
              />
            </div>
            <div>
              <label className="block text-sm font-medium text-gray-300 mb-1.5">Microsoft Teams Webhook URL</label>
              <input
                type="text"
                value={notifySettings.teams_webhook}
                onChange={(e) => setNotifySettings({ ...notifySettings, teams_webhook: e.target.value })}
                className="input-field w-full font-mono text-sm"
                placeholder="https://outlook.office.com/webhook/..."
              />
            </div>
            <div className="flex items-center gap-3">
              <button onClick={handleTestNotification} disabled={testLoading} className="btn-primary flex items-center gap-2 text-sm">
                {testLoading ? <Loader2 size={14} className="animate-spin" /> : <Send size={14} />}
                Test Notification
              </button>
              {testResult === 'success' && (
                <span className="flex items-center gap-1.5 text-sm text-green-400">
                  <CheckCircle2 size={14} /> Sent successfully
                </span>
              )}
              {testResult === 'failure' && (
                <span className="flex items-center gap-1.5 text-sm text-red-400">
                  <XCircle size={14} /> Failed to send
                </span>
              )}
            </div>
          </div>
        </div>
      )}

      {/* Create/Edit Playbook Modal */}
      {showPlaybookModal && (
        <div className="fixed inset-0 z-50 flex items-center justify-center">
          <div className="absolute inset-0 bg-black/60 backdrop-blur-sm" onClick={() => setShowPlaybookModal(false)} />
          <div className="relative bg-gray-900 border border-gray-800 rounded-xl shadow-2xl w-full max-w-2xl mx-4 max-h-[90vh] overflow-y-auto">
            <div className="sticky top-0 bg-gray-900 border-b border-gray-800 px-6 py-4 flex items-center justify-between z-10">
              <h2 className="text-lg font-semibold text-white">
                {editingPlaybook ? 'Edit Playbook' : 'Create Playbook'}
              </h2>
              <button onClick={() => setShowPlaybookModal(false)} className="p-1.5 rounded-lg text-gray-400 hover:text-white hover:bg-gray-800 transition-colors">
                <X size={18} />
              </button>
            </div>

            <div className="p-6 space-y-5">
              {formError && (
                <div className="bg-red-500/10 border border-red-500/30 rounded-lg px-4 py-3 text-sm text-red-400">
                  {formError}
                </div>
              )}

              <div>
                <label className="block text-sm font-medium text-gray-300 mb-1.5">Name *</label>
                <input
                  type="text"
                  value={form.name}
                  onChange={(e) => setForm({ ...form, name: e.target.value })}
                  className="input-field w-full"
                  placeholder="Playbook name"
                />
              </div>

              <div>
                <label className="block text-sm font-medium text-gray-300 mb-1.5">Description</label>
                <textarea
                  value={form.description}
                  onChange={(e) => setForm({ ...form, description: e.target.value })}
                  className="input-field w-full h-20 resize-none"
                  placeholder="What does this playbook do?"
                />
              </div>

              <div className="grid grid-cols-2 gap-4">
                <div>
                  <label className="block text-sm font-medium text-gray-300 mb-1.5">Trigger Type</label>
                  <select
                    value={form.trigger_type}
                    onChange={(e) => setForm({ ...form, trigger_type: e.target.value })}
                    className="input-field w-full"
                  >
                    {TRIGGER_TYPES.map((t) => (
                      <option key={t} value={t}>{t}</option>
                    ))}
                  </select>
                </div>
                <div>
                  <label className="block text-sm font-medium text-gray-300 mb-1.5">Trigger Condition</label>
                  <input
                    type="text"
                    value={form.trigger_value}
                    onChange={(e) => setForm({ ...form, trigger_value: e.target.value })}
                    className="input-field w-full font-mono text-sm"
                    placeholder='e.g. severity == "critical"'
                  />
                </div>
              </div>

              {/* Actions */}
              <div>
                <div className="flex items-center justify-between mb-3">
                  <label className="text-sm font-medium text-gray-300">Actions</label>
                  <button onClick={addAction} className="flex items-center gap-1.5 text-xs text-blue-400 hover:text-blue-300 transition-colors">
                    <Plus size={14} />
                    Add Action
                  </button>
                </div>

                {form.actions.length === 0 ? (
                  <p className="text-sm text-gray-500 text-center py-6 border border-dashed border-gray-800 rounded-lg">
                    No actions added
                  </p>
                ) : (
                  <div className="space-y-3">
                    {form.actions.map((action, idx) => (
                      <div key={idx} className="flex items-start gap-2 p-3 bg-gray-800/40 rounded-lg border border-gray-800/50">
                        <div className="flex flex-col gap-1 pt-1">
                          <button
                            onClick={() => moveAction(idx, -1)}
                            disabled={idx === 0}
                            className="p-0.5 text-gray-500 hover:text-gray-200 disabled:opacity-30"
                          >
                            <ChevronUp size={12} />
                          </button>
                          <button
                            onClick={() => moveAction(idx, 1)}
                            disabled={idx === form.actions.length - 1}
                            className="p-0.5 text-gray-500 hover:text-gray-200 disabled:opacity-30"
                          >
                            <ChevronDown size={12} />
                          </button>
                        </div>
                        <span className="text-[10px] text-gray-500 font-mono mt-1.5 w-4">{idx + 1}</span>
                        <div className="flex-1 space-y-2">
                          <select
                            value={action.type}
                            onChange={(e) => updateAction(idx, 'type', e.target.value)}
                            className="input-field w-full text-sm"
                          >
                            {ACTION_TYPES.map((at) => (
                              <option key={at.value} value={at.value}>{at.label}</option>
                            ))}
                          </select>
                          <input
                            type="text"
                            value={(action.parameters.target as string) || ''}
                            onChange={(e) => updateAction(idx, 'target', e.target.value)}
                            className="input-field w-full text-xs"
                            placeholder="Target parameter (IP, hostname, etc.)"
                          />
                        </div>
                        <button
                          onClick={() => removeAction(idx)}
                          className="p-1.5 rounded text-gray-500 hover:text-red-400 hover:bg-gray-800 transition-colors mt-0.5"
                        >
                          <Trash2 size={14} />
                        </button>
                      </div>
                    ))}
                  </div>
                )}
              </div>
            </div>

            <div className="sticky bottom-0 bg-gray-900 border-t border-gray-800 px-6 py-4 flex justify-end gap-3">
              <button onClick={() => setShowPlaybookModal(false)} className="btn-secondary text-sm">
                Cancel
              </button>
              <button onClick={handleSavePlaybook} disabled={saving} className="btn-primary flex items-center gap-2 text-sm">
                {saving ? <Loader2 size={14} className="animate-spin" /> : null}
                {editingPlaybook ? 'Update' : 'Create'}
              </button>
            </div>
          </div>
        </div>
      )}

      {/* Execute Confirmation Modal */}
      {showExecuteModal && (
        <div className="fixed inset-0 z-50 flex items-center justify-center">
          <div className="absolute inset-0 bg-black/60 backdrop-blur-sm" onClick={() => !executing && setShowExecuteModal(null)} />
          <div className="relative bg-gray-900 border border-gray-800 rounded-xl shadow-2xl w-full max-w-md mx-4 p-6">
            <h2 className="text-lg font-semibold text-white mb-2">Execute Playbook</h2>
            <p className="text-sm text-gray-400 mb-4">
              Run <span className="text-gray-200 font-medium">{showExecuteModal.name}</span>?
            </p>

            <div className="space-y-3 mb-4">
              <div>
                <label className="block text-xs font-medium text-gray-400 mb-1">Alert ID (optional)</label>
                <input
                  type="text"
                  value={executeContext.alert_id}
                  onChange={(e) => setExecuteContext({ ...executeContext, alert_id: e.target.value })}
                  className="input-field w-full text-sm"
                  placeholder="e.g. 42"
                />
              </div>
              <div>
                <label className="block text-xs font-medium text-gray-400 mb-1">Incident ID (optional)</label>
                <input
                  type="text"
                  value={executeContext.incident_id}
                  onChange={(e) => setExecuteContext({ ...executeContext, incident_id: e.target.value })}
                  className="input-field w-full text-sm"
                  placeholder="e.g. 7"
                />
              </div>
            </div>

            <div className="flex justify-end gap-3">
              <button onClick={() => setShowExecuteModal(null)} disabled={executing} className="btn-secondary text-sm">
                Cancel
              </button>
              <button onClick={handleExecute} disabled={executing} className="btn-primary flex items-center gap-2 text-sm">
                {executing ? <Loader2 size={14} className="animate-spin" /> : <Play size={14} />}
                Execute
              </button>
            </div>
          </div>
        </div>
      )}

      {/* Execution Detail Modal */}
      {viewExecution && (
        <div className="fixed inset-0 z-50 flex items-center justify-center">
          <div className="absolute inset-0 bg-black/60 backdrop-blur-sm" onClick={() => setViewExecution(null)} />
          <div className="relative bg-gray-900 border border-gray-800 rounded-xl shadow-2xl w-full max-w-lg mx-4 p-6">
            <div className="flex items-center justify-between mb-4">
              <h2 className="text-lg font-semibold text-white">Execution Details</h2>
              <button onClick={() => setViewExecution(null)} className="p-1.5 rounded-lg text-gray-400 hover:text-white hover:bg-gray-800 transition-colors">
                <X size={18} />
              </button>
            </div>

            <div className="space-y-3 text-sm">
              <div className="grid grid-cols-2 gap-3">
                <div>
                  <span className="text-gray-500 text-xs">Playbook</span>
                  <p className="text-gray-200">{viewExecution.playbook?.name || `#${viewExecution.playbook_id}`}</p>
                </div>
                <div>
                  <span className="text-gray-500 text-xs">Status</span>
                  <p>
                    <span className={`text-xs font-medium px-2 py-0.5 rounded-full ${EXECUTION_STATUS_COLORS[viewExecution.status] || ''}`}>
                      {viewExecution.status}
                    </span>
                  </p>
                </div>
                <div>
                  <span className="text-gray-500 text-xs">Started</span>
                  <p className="text-gray-200">{formatDate(viewExecution.started_at)}</p>
                </div>
                <div>
                  <span className="text-gray-500 text-xs">Completed</span>
                  <p className="text-gray-200">{formatDate(viewExecution.completed_at)}</p>
                </div>
                <div>
                  <span className="text-gray-500 text-xs">Triggered By</span>
                  <p className="text-gray-200">{viewExecution.triggered_by || '—'}</p>
                </div>
              </div>

              {viewExecution.error_message && (
                <div className="p-3 bg-red-500/10 border border-red-500/30 rounded-lg">
                  <p className="text-xs text-red-400 font-medium mb-1">Error</p>
                  <p className="text-xs text-red-300">{viewExecution.error_message}</p>
                </div>
              )}

              {viewExecution.result && (
                <div className="p-3 bg-gray-800/50 rounded-lg border border-gray-800">
                  <p className="text-xs text-gray-400 mb-2 font-medium">Result</p>
                  <pre className="text-xs text-gray-300 font-mono whitespace-pre-wrap">
                    {JSON.stringify(viewExecution.result, null, 2)}
                  </pre>
                </div>
              )}
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
