import { useState, useEffect, useCallback } from 'react';
import {
  Plus,
  X,
  Loader2,
  Edit2,
  Trash2,
  Shield,
  Clock,
  Search,
  ChevronLeft,
  ChevronRight,
} from 'lucide-react';
import { fetchApi } from '@/utils/api';
import { User, AuditLog, PaginatedResponse, UserRole } from '@/types';
import { useAuth } from '@/context/AuthContext';

interface UserForm {
  username: string;
  email: string;
  full_name: string;
  password: string;
  role: UserRole;
  is_active: boolean;
}

const emptyForm: UserForm = {
  username: '',
  email: '',
  full_name: '',
  password: '',
  role: 'analyst',
  is_active: true,
};

const ROLE_BADGES: Record<string, string> = {
  admin: 'bg-red-500/20 text-red-400 border border-red-500/30',
  analyst: 'bg-blue-500/20 text-blue-400 border border-blue-500/30',
  auditor: 'bg-yellow-500/20 text-yellow-400 border border-yellow-500/30',
  viewer: 'bg-gray-500/20 text-gray-400 border border-gray-500/30',
};

export default function UsersPage() {
  const { user: currentUser } = useAuth();
  const [users, setUsers] = useState<User[]>([]);
  const [usersLoading, setUsersLoading] = useState(false);

  const [showModal, setShowModal] = useState(false);
  const [editingUser, setEditingUser] = useState<User | null>(null);
  const [form, setForm] = useState<UserForm>(emptyForm);
  const [saving, setSaving] = useState(false);
  const [formError, setFormError] = useState('');

  const [auditLogs, setAuditLogs] = useState<AuditLog[]>([]);
  const [auditLoading, setAuditLoading] = useState(false);
  const [auditPage, setAuditPage] = useState(1);
  const [auditTotal, setAuditTotal] = useState(0);
  const [auditUserFilter, setAuditUserFilter] = useState('');
  const [auditActionFilter, setAuditActionFilter] = useState('');
  const [showAudit, setShowAudit] = useState(false);

  const [changingRole, setChangingRole] = useState<number | null>(null);

  const fetchUsers = useCallback(async () => {
    setUsersLoading(true);
    try {
      const data = await fetchApi<PaginatedResponse<User>>('/users');
      setUsers(data.items || []);
    } catch {
      setUsers([]);
    } finally {
      setUsersLoading(false);
    }
  }, []);

  const fetchAuditLogs = useCallback(async () => {
    setAuditLoading(true);
    try {
      const params = new URLSearchParams({ page: String(auditPage), page_size: '15' });
      if (auditUserFilter) params.set('user_id', auditUserFilter);
      if (auditActionFilter) params.set('action', auditActionFilter);
      const data = await fetchApi<PaginatedResponse<AuditLog>>(`/audit-logs?${params.toString()}`);
      setAuditLogs(data.items || []);
      setAuditTotal(data.total || 0);
    } catch {
      setAuditLogs([]);
    } finally {
      setAuditLoading(false);
    }
  }, [auditPage, auditUserFilter, auditActionFilter]);

  useEffect(() => {
    fetchUsers();
  }, [fetchUsers]);

  useEffect(() => {
    if (showAudit) fetchAuditLogs();
  }, [showAudit, fetchAuditLogs]);

  const openCreateModal = () => {
    setEditingUser(null);
    setForm(emptyForm);
    setFormError('');
    setShowModal(true);
  };

  const openEditModal = (u: User) => {
    setEditingUser(u);
    setForm({
      username: u.username,
      email: u.email,
      full_name: u.full_name,
      password: '',
      role: u.role,
      is_active: u.is_active,
    });
    setFormError('');
    setShowModal(true);
  };

  const handleSave = async () => {
    setFormError('');
    if (!form.username.trim() || !form.email.trim()) {
      setFormError('Username and email are required');
      return;
    }
    if (!editingUser && !form.password) {
      setFormError('Password is required for new users');
      return;
    }
    setSaving(true);
    try {
      const body: Record<string, unknown> = {
        username: form.username,
        email: form.email,
        full_name: form.full_name,
        role: form.role,
        is_active: form.is_active,
      };
      if (form.password) body.password = form.password;

      if (editingUser) {
        await fetchApi(`/users/${editingUser.id}`, { method: 'PUT', body: JSON.stringify(body) });
      } else {
        await fetchApi('/users', { method: 'POST', body: JSON.stringify(body) });
      }
      setShowModal(false);
      fetchUsers();
    } catch (err) {
      setFormError(err instanceof Error ? err.message : 'Failed to save');
    } finally {
      setSaving(false);
    }
  };

  const handleDeleteUser = async (id: number) => {
    if (!confirm('Delete this user?')) return;
    try {
      await fetchApi(`/users/${id}`, { method: 'DELETE' });
      fetchUsers();
    } catch {
      // silent
    }
  };

  const handleToggleActive = async (u: User) => {
    try {
      await fetchApi(`/users/${u.id}`, {
        method: 'PATCH',
        body: JSON.stringify({ is_active: !u.is_active }),
      });
      fetchUsers();
    } catch {
      // silent
    }
  };

  const handleChangeRole = async (u: User, newRole: UserRole) => {
    setChangingRole(u.id);
    try {
      await fetchApi(`/users/${u.id}`, {
        method: 'PATCH',
        body: JSON.stringify({ role: newRole }),
      });
      fetchUsers();
    } catch {
      // silent
    } finally {
      setChangingRole(null);
    }
  };

  const formatDate = (s: string | null) => {
    if (!s) return '—';
    return new Date(s).toLocaleString();
  };

  const totalPages = Math.ceil(auditTotal / 15);

  return (
    <div className="p-6 space-y-6 max-w-7xl mx-auto">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-bold text-white">User Management</h1>
          <p className="text-sm text-gray-400 mt-1">Manage users, roles, and audit logs</p>
        </div>
        <div className="flex gap-2">
          <button
            onClick={() => setShowAudit(!showAudit)}
            className="btn-secondary flex items-center gap-2 text-sm"
          >
            <Clock size={14} />
            {showAudit ? 'Hide' : 'Show'} Audit Logs
          </button>
          {currentUser?.role === 'admin' && (
            <button onClick={openCreateModal} className="btn-primary flex items-center gap-2">
              <Plus size={16} />
              Add User
            </button>
          )}
        </div>
      </div>

      {/* Users Table */}
      <div className="card overflow-x-auto">
        {usersLoading ? (
          <div className="flex items-center justify-center py-12">
            <Loader2 size={24} className="animate-spin text-gray-500" />
          </div>
        ) : users.length === 0 ? (
          <div className="text-center py-12">
            <Shield size={40} className="mx-auto text-gray-700 mb-3" />
            <p className="text-gray-400">No users found</p>
          </div>
        ) : (
          <table className="w-full text-sm">
            <thead>
              <tr className="border-b border-gray-800">
                <th className="text-left py-3 px-4 text-gray-400 font-medium">Username</th>
                <th className="text-left py-3 px-4 text-gray-400 font-medium">Full Name</th>
                <th className="text-left py-3 px-4 text-gray-400 font-medium">Email</th>
                <th className="text-left py-3 px-4 text-gray-400 font-medium">Role</th>
                <th className="text-left py-3 px-4 text-gray-400 font-medium">Status</th>
                <th className="text-left py-3 px-4 text-gray-400 font-medium">Last Login</th>
                <th className="text-left py-3 px-4 text-gray-400 font-medium">Created</th>
                <th className="text-left py-3 px-4 text-gray-400 font-medium">Actions</th>
              </tr>
            </thead>
            <tbody>
              {users.map((u) => (
                <tr key={u.id} className="border-b border-gray-800/50 hover:bg-gray-800/30">
                  <td className="py-3 px-4">
                    <div className="flex items-center gap-2">
                      <div className="w-7 h-7 rounded-full bg-gray-700 flex items-center justify-center text-xs text-gray-300 font-semibold uppercase">
                        {u.username[0]}
                      </div>
                      <span className="text-gray-200 font-medium">{u.username}</span>
                    </div>
                  </td>
                  <td className="py-3 px-4 text-gray-300">{u.full_name || '—'}</td>
                  <td className="py-3 px-4 text-gray-400 text-xs">{u.email}</td>
                  <td className="py-3 px-4">
                    {changingRole === u.id ? (
                      <Loader2 size={14} className="animate-spin text-gray-500" />
                    ) : (
                      <div className="relative group">
                        <button
                          className={`text-xs font-medium px-2 py-0.5 rounded-full cursor-pointer transition-colors ${ROLE_BADGES[u.role] || ROLE_BADGES.viewer}`}
                        >
                          {u.role}
                        </button>
                        <div className="absolute top-full left-0 mt-1 hidden group-hover:block z-20 bg-gray-800 border border-gray-700 rounded-lg shadow-xl py-1 min-w-[100px]">
                          {(['admin', 'analyst', 'auditor', 'viewer'] as UserRole[]).map((r) => (
                            <button
                              key={r}
                              onClick={() => handleChangeRole(u, r)}
                              disabled={u.role === r}
                              className="w-full text-left px-3 py-1.5 text-xs text-gray-300 hover:bg-gray-700 disabled:opacity-40"
                            >
                              {r}
                            </button>
                          ))}
                        </div>
                      </div>
                    )}
                  </td>
                  <td className="py-3 px-4">
                    <button
                      onClick={() => handleToggleActive(u)}
                      className={`relative inline-flex h-5 w-9 items-center rounded-full transition-colors ${
                        u.is_active ? 'bg-green-600' : 'bg-gray-700'
                      }`}
                    >
                      <span
                        className="inline-block h-3.5 w-3.5 rounded-full bg-white transition-transform"
                        style={{ transform: `translateX(${u.is_active ? '18px' : '2px'})` }}
                      />
                    </button>
                  </td>
                  <td className="py-3 px-4 text-gray-400 text-xs">{formatDate(u.last_login)}</td>
                  <td className="py-3 px-4 text-gray-400 text-xs">{formatDate(u.created_at)}</td>
                  <td className="py-3 px-4">
                    <div className="flex items-center gap-1">
                      <button
                        onClick={() => openEditModal(u)}
                        className="p-1.5 rounded text-gray-400 hover:text-white hover:bg-gray-800 transition-colors"
                      >
                        <Edit2 size={14} />
                      </button>
                      {u.id !== currentUser?.id && (
                        <button
                          onClick={() => handleDeleteUser(u.id)}
                          className="p-1.5 rounded text-gray-400 hover:text-red-400 hover:bg-red-500/10 transition-colors"
                        >
                          <Trash2 size={14} />
                        </button>
                      )}
                    </div>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </div>

      {/* Audit Logs Section */}
      {showAudit && (
        <div className="card space-y-4">
          <h2 className="text-lg font-semibold text-white">Audit Logs</h2>

          <div className="flex gap-3">
            <input
              type="text"
              value={auditUserFilter}
              onChange={(e) => { setAuditUserFilter(e.target.value); setAuditPage(1); }}
              className="input-field text-sm"
              placeholder="Filter by user ID"
            />
            <input
              type="text"
              value={auditActionFilter}
              onChange={(e) => { setAuditActionFilter(e.target.value); setAuditPage(1); }}
              className="input-field text-sm"
              placeholder="Filter by action"
            />
          </div>

          {auditLoading ? (
            <div className="flex items-center justify-center py-8">
              <Loader2 size={20} className="animate-spin text-gray-500" />
            </div>
          ) : auditLogs.length === 0 ? (
            <p className="text-sm text-gray-500 text-center py-8">No audit logs found</p>
          ) : (
            <>
              <div className="overflow-x-auto">
                <table className="w-full text-sm">
                  <thead>
                    <tr className="border-b border-gray-800">
                      <th className="text-left py-3 px-4 text-gray-400 font-medium">Timestamp</th>
                      <th className="text-left py-3 px-4 text-gray-400 font-medium">User</th>
                      <th className="text-left py-3 px-4 text-gray-400 font-medium">Action</th>
                      <th className="text-left py-3 px-4 text-gray-400 font-medium">Resource</th>
                      <th className="text-left py-3 px-4 text-gray-400 font-medium">Details</th>
                      <th className="text-left py-3 px-4 text-gray-400 font-medium">IP</th>
                    </tr>
                  </thead>
                  <tbody>
                    {auditLogs.map((log) => (
                      <tr key={log.id} className="border-b border-gray-800/50 hover:bg-gray-800/30">
                        <td className="py-3 px-4 text-gray-400 text-xs">{formatDate(log.timestamp)}</td>
                        <td className="py-3 px-4 text-gray-200 text-xs">{log.user?.username || `#${log.user_id}`}</td>
                        <td className="py-3 px-4">
                          <span className="text-xs font-medium px-2 py-0.5 rounded-full bg-gray-800 text-gray-300 border border-gray-700">
                            {log.action}
                          </span>
                        </td>
                        <td className="py-3 px-4 text-gray-400 text-xs">{log.resource_type} #{log.resource_id}</td>
                        <td className="py-3 px-4 text-gray-400 text-xs max-w-[200px] truncate">
                          {JSON.stringify(log.details)}
                        </td>
                        <td className="py-3 px-4 text-gray-400 text-xs font-mono">{log.ip_address}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>

              {totalPages > 1 && (
                <div className="flex items-center justify-between pt-2">
                  <span className="text-xs text-gray-500">
                    Page {auditPage} of {totalPages} ({auditTotal} entries)
                  </span>
                  <div className="flex gap-2">
                    <button
                      onClick={() => setAuditPage(Math.max(1, auditPage - 1))}
                      disabled={auditPage === 1}
                      className="p-1.5 rounded text-gray-400 hover:text-white hover:bg-gray-800 disabled:opacity-30 transition-colors"
                    >
                      <ChevronLeft size={16} />
                    </button>
                    <button
                      onClick={() => setAuditPage(Math.min(totalPages, auditPage + 1))}
                      disabled={auditPage === totalPages}
                      className="p-1.5 rounded text-gray-400 hover:text-white hover:bg-gray-800 disabled:opacity-30 transition-colors"
                    >
                      <ChevronRight size={16} />
                    </button>
                  </div>
                </div>
              )}
            </>
          )}
        </div>
      )}

      {/* Add/Edit User Modal */}
      {showModal && (
        <div className="fixed inset-0 z-50 flex items-center justify-center">
          <div className="absolute inset-0 bg-black/60 backdrop-blur-sm" onClick={() => setShowModal(false)} />
          <div className="relative bg-gray-900 border border-gray-800 rounded-xl shadow-2xl w-full max-w-md mx-4 p-6">
            <div className="flex items-center justify-between mb-6">
              <h2 className="text-lg font-semibold text-white">
                {editingUser ? 'Edit User' : 'Add User'}
              </h2>
              <button onClick={() => setShowModal(false)} className="p-1.5 rounded-lg text-gray-400 hover:text-white hover:bg-gray-800 transition-colors">
                <X size={18} />
              </button>
            </div>

            {formError && (
              <div className="bg-red-500/10 border border-red-500/30 rounded-lg px-4 py-3 text-sm text-red-400 mb-4">
                {formError}
              </div>
            )}

            <div className="space-y-4">
              <div>
                <label className="block text-sm font-medium text-gray-300 mb-1.5">Username *</label>
                <input
                  type="text"
                  value={form.username}
                  onChange={(e) => setForm({ ...form, username: e.target.value })}
                  className="input-field w-full"
                  placeholder="jdoe"
                />
              </div>
              <div>
                <label className="block text-sm font-medium text-gray-300 mb-1.5">Email *</label>
                <input
                  type="email"
                  value={form.email}
                  onChange={(e) => setForm({ ...form, email: e.target.value })}
                  className="input-field w-full"
                  placeholder="jdoe@example.com"
                />
              </div>
              <div>
                <label className="block text-sm font-medium text-gray-300 mb-1.5">Full Name</label>
                <input
                  type="text"
                  value={form.full_name}
                  onChange={(e) => setForm({ ...form, full_name: e.target.value })}
                  className="input-field w-full"
                  placeholder="John Doe"
                />
              </div>
              {!editingUser && (
                <div>
                  <label className="block text-sm font-medium text-gray-300 mb-1.5">Password *</label>
                  <input
                    type="password"
                    value={form.password}
                    onChange={(e) => setForm({ ...form, password: e.target.value })}
                    className="input-field w-full"
                    placeholder="••••••••"
                  />
                </div>
              )}
              <div>
                <label className="block text-sm font-medium text-gray-300 mb-1.5">Role</label>
                <select
                  value={form.role}
                  onChange={(e) => setForm({ ...form, role: e.target.value as UserRole })}
                  className="input-field w-full"
                >
                  <option value="admin">Admin</option>
                  <option value="analyst">Analyst</option>
                  <option value="auditor">Auditor</option>
                  <option value="viewer">Read Only</option>
                </select>
              </div>
              <div className="flex items-center justify-between">
                <span className="text-sm text-gray-300">Active</span>
                <button
                  onClick={() => setForm({ ...form, is_active: !form.is_active })}
                  className={`relative inline-flex h-6 w-11 items-center rounded-full transition-colors ${
                    form.is_active ? 'bg-green-600' : 'bg-gray-700'
                  }`}
                >
                  <span
                    className="inline-block h-4 w-4 rounded-full bg-white transition-transform"
                    style={{ transform: `translateX(${form.is_active ? '22px' : '4px'})` }}
                  />
                </button>
              </div>
            </div>

            <div className="flex justify-end gap-3 mt-6">
              <button onClick={() => setShowModal(false)} className="btn-secondary text-sm">Cancel</button>
              <button onClick={handleSave} disabled={saving} className="btn-primary flex items-center gap-2 text-sm">
                {saving ? <Loader2 size={14} className="animate-spin" /> : null}
                {editingUser ? 'Update' : 'Create'}
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
