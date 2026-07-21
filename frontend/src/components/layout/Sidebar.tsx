import { useState, useContext } from 'react';
import { NavLink } from 'react-router-dom';
import {
  LayoutDashboard,
  AlertTriangle,
  FileWarning,
  Server,
  Monitor,
  Crosshair,
  ScrollText,
  BarChart3,
  Zap,
  Users,
  Settings,
  Shield,
  LogOut,
  Menu,
  X,
} from 'lucide-react';
import { AuthContext } from '../../contexts/AuthContext';

interface NavItem {
  to: string;
  label: string;
  icon: React.ReactNode;
  adminOnly?: boolean;
}

const navItems: NavItem[] = [
  { to: '/dashboard', label: 'Dashboard', icon: <LayoutDashboard size={20} /> },
  { to: '/alerts', label: 'Alerts', icon: <AlertTriangle size={20} /> },
  { to: '/incidents', label: 'Incidents', icon: <FileWarning size={20} /> },
  { to: '/assets', label: 'Assets', icon: <Server size={20} /> },
  { to: '/agents', label: 'Agents', icon: <Monitor size={20} /> },
  { to: '/threat-hunting', label: 'Threat Hunting', icon: <Crosshair size={20} /> },
  { to: '/logs', label: 'Logs', icon: <ScrollText size={20} /> },
  { to: '/reports', label: 'Reports', icon: <BarChart3 size={20} /> },
  { to: '/automation', label: 'Automation', icon: <Zap size={20} /> },
  { to: '/users', label: 'Users', icon: <Users size={20} />, adminOnly: true },
  { to: '/settings', label: 'Settings', icon: <Settings size={20} /> },
];

const roleBadgeColors: Record<string, string> = {
  admin: 'bg-red-500/20 text-red-400 border border-red-500/30',
  analyst: 'bg-blue-500/20 text-blue-400 border border-blue-500/30',
  viewer: 'bg-gray-500/20 text-gray-400 border border-gray-500/30',
};

export default function Sidebar() {
  const [mobileOpen, setMobileOpen] = useState(false);
  const auth = useContext(AuthContext);

  const user = auth?.user;
  const logout = auth?.logout;
  const isAdmin = user?.role === 'admin';

  const filteredItems = navItems.filter((item) => !item.adminOnly || isAdmin);

  const sidebarContent = (
    <div className="flex flex-col h-full">
      <div className="flex items-center gap-3 px-6 py-5 border-b border-gray-800">
        <div className="flex items-center justify-center w-9 h-9 bg-blue-600 rounded-lg">
          <Shield size={22} className="text-white" />
        </div>
        <div>
          <h1 className="text-lg font-bold text-white tracking-tight">LiteSOC</h1>
          <p className="text-[11px] text-gray-500 -mt-0.5">Security Operations</p>
        </div>
      </div>

      <nav className="flex-1 px-3 py-4 space-y-1 overflow-y-auto">
        {filteredItems.map((item) => (
          <NavLink
            key={item.to}
            to={item.to}
            onClick={() => setMobileOpen(false)}
            className={({ isActive }) =>
              `flex items-center gap-3 px-3 py-2.5 rounded-lg text-sm font-medium transition-all duration-150 ${
                isActive
                  ? 'bg-blue-600/20 text-blue-400 border border-blue-500/30'
                  : 'text-gray-400 hover:bg-gray-800/60 hover:text-gray-200 border border-transparent'
              }`
            }
          >
            {item.icon}
            {item.label}
          </NavLink>
        ))}
      </nav>

      <div className="px-3 py-4 border-t border-gray-800">
        <div className="flex items-center gap-3 px-3 py-2">
          <div className="flex items-center justify-center w-9 h-9 rounded-full bg-gray-700 text-gray-300 text-sm font-semibold uppercase">
            {user?.username?.[0] ?? 'U'}
          </div>
          <div className="flex-1 min-w-0">
            <p className="text-sm font-medium text-gray-200 truncate">
              {user?.username ?? 'Unknown'}
            </p>
            <span
              className={`inline-block text-[10px] font-medium px-1.5 py-0.5 rounded-full mt-0.5 ${
                roleBadgeColors[user?.role ?? ''] ?? roleBadgeColors.viewer
              }`}
            >
              {user?.role ?? 'viewer'}
            </span>
          </div>
          <button
            onClick={logout}
            className="p-1.5 rounded-lg text-gray-500 hover:text-red-400 hover:bg-gray-800 transition-colors"
            title="Logout"
          >
            <LogOut size={18} />
          </button>
        </div>
      </div>
    </div>
  );

  return (
    <>
      <button
        onClick={() => setMobileOpen(true)}
        className="fixed top-4 left-4 z-50 p-2 rounded-lg bg-gray-800 text-gray-300 lg:hidden hover:bg-gray-700 transition-colors"
      >
        <Menu size={22} />
      </button>

      <aside className="hidden lg:flex flex-col w-64 bg-slate-900 border-r border-gray-800 h-screen fixed top-0 left-0 z-40">
        {sidebarContent}
      </aside>

      {mobileOpen && (
        <div className="fixed inset-0 z-50 lg:hidden">
          <div
            className="absolute inset-0 bg-black/60 backdrop-blur-sm"
            onClick={() => setMobileOpen(false)}
          />
          <aside className="relative flex flex-col w-64 bg-slate-900 h-full shadow-2xl">
            <button
              onClick={() => setMobileOpen(false)}
              className="absolute top-4 right-4 p-1.5 rounded-lg text-gray-400 hover:text-white hover:bg-gray-800 transition-colors"
            >
              <X size={18} />
            </button>
            {sidebarContent}
          </aside>
        </div>
      )}
    </>
  );
}
