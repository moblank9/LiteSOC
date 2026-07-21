import { useState, useEffect } from 'react';
import { useLocation } from 'react-router-dom';
import { Bell, Search, ChevronRight } from 'lucide-react';

const routeTitles: Record<string, string> = {
  '/dashboard': 'Dashboard',
  '/alerts': 'Alerts',
  '/incidents': 'Incidents',
  '/assets': 'Assets',
  '/agents': 'Agents',
  '/threat-hunting': 'Threat Hunting',
  '/logs': 'Logs',
  '/reports': 'Reports',
  '/automation': 'Automation',
  '/users': 'Users',
  '/settings': 'Settings',
};

interface HeaderProps {
  wsConnected?: boolean;
  notificationCount?: number;
}

export default function Header({ wsConnected = true, notificationCount = 0 }: HeaderProps) {
  const location = useLocation();
  const [searchOpen, setSearchOpen] = useState(false);
  const [searchValue, setSearchValue] = useState('');

  const pageTitle = routeTitles[location.pathname] ?? 'LiteSOC';

  const breadcrumbs = location.pathname
    .split('/')
    .filter(Boolean)
    .map((segment, index, arr) => ({
      label: routeTitles[`/${segment}`] ?? segment.charAt(0).toUpperCase() + segment.slice(1),
      path: '/' + arr.slice(0, index + 1).join('/'),
      isLast: index === arr.length - 1,
    }));

  useEffect(() => {
    const handler = (e: KeyboardEvent) => {
      if ((e.ctrlKey || e.metaKey) && e.key === 'k') {
        e.preventDefault();
        setSearchOpen((prev) => !prev);
      }
    };
    window.addEventListener('keydown', handler);
    return () => window.removeEventListener('keydown', handler);
  }, []);

  return (
    <header className="sticky top-0 z-30 bg-gray-900/80 backdrop-blur-md border-b border-gray-800">
      <div className="flex items-center justify-between px-6 py-3">
        <div className="flex items-center gap-4 min-w-0 lg:pl-0 pl-12">
          <div>
            <nav className="flex items-center gap-1.5 text-xs text-gray-500 mb-0.5">
              <span className="hover:text-gray-300 cursor-pointer transition-colors">LiteSOC</span>
              {breadcrumbs.map((crumb) => (
                <span key={crumb.path} className="flex items-center gap-1.5">
                  <ChevronRight size={12} />
                  <span className={crumb.isLast ? 'text-gray-300' : 'hover:text-gray-300 cursor-pointer'}>
                    {crumb.label}
                  </span>
                </span>
              ))}
            </nav>
            <h2 className="text-lg font-semibold text-white">{pageTitle}</h2>
          </div>
        </div>

        <div className="hidden md:flex flex-1 max-w-md mx-8">
          <div className="relative w-full">
            <Search size={16} className="absolute left-3 top-1/2 -translate-y-1/2 text-gray-500" />
            <input
              type="text"
              value={searchValue}
              onChange={(e) => setSearchValue(e.target.value)}
              placeholder="Search..."
              className="w-full pl-9 pr-16 py-2 bg-gray-800/60 border border-gray-700 rounded-lg text-sm text-gray-200 placeholder-gray-500 focus:outline-none focus:border-blue-500 focus:ring-1 focus:ring-blue-500/30 transition-colors"
            />
            <kbd className="absolute right-3 top-1/2 -translate-y-1/2 px-1.5 py-0.5 text-[10px] font-medium text-gray-500 bg-gray-700/50 rounded border border-gray-600">
              Ctrl+K
            </kbd>
          </div>
        </div>

        <div className="flex items-center gap-3">
          <div className="flex items-center gap-2 mr-2">
            <div
              className={`w-2 h-2 rounded-full ${
                wsConnected ? 'bg-green-400 animate-pulse' : 'bg-red-400'
              }`}
            />
            <span className="text-xs text-gray-500 hidden sm:inline">
              {wsConnected ? 'Live' : 'Offline'}
            </span>
          </div>

          <button className="relative p-2 rounded-lg text-gray-400 hover:text-gray-200 hover:bg-gray-800 transition-colors">
            <Bell size={20} />
            {notificationCount > 0 && (
              <span className="absolute -top-0.5 -right-0.5 flex items-center justify-center min-w-[18px] h-[18px] px-1 text-[10px] font-bold text-white bg-red-500 rounded-full">
                {notificationCount > 99 ? '99+' : notificationCount}
              </span>
            )}
          </button>

          <div className="hidden sm:flex items-center gap-2.5 pl-3 border-l border-gray-800">
            <div className="flex items-center justify-center w-8 h-8 rounded-full bg-gray-700 text-gray-300 text-xs font-semibold uppercase">
              A
            </div>
            <span className="text-sm font-medium text-gray-300">Admin</span>
          </div>
        </div>
      </div>

      {searchOpen && (
        <div className="fixed inset-0 z-50 flex items-start justify-center pt-[15vh]">
          <div className="absolute inset-0 bg-black/50" onClick={() => setSearchOpen(false)} />
          <div className="relative w-full max-w-lg mx-4 bg-gray-900 border border-gray-700 rounded-xl shadow-2xl overflow-hidden">
            <div className="flex items-center gap-3 px-4 py-3 border-b border-gray-800">
              <Search size={18} className="text-gray-500" />
              <input
                type="text"
                autoFocus
                value={searchValue}
                onChange={(e) => setSearchValue(e.target.value)}
                placeholder="Search alerts, incidents, assets..."
                className="flex-1 bg-transparent text-gray-200 placeholder-gray-500 text-sm focus:outline-none"
              />
              <kbd className="px-1.5 py-0.5 text-[10px] text-gray-500 bg-gray-800 rounded border border-gray-700">
                ESC
              </kbd>
            </div>
            <div className="px-4 py-8 text-center text-sm text-gray-500">
              Start typing to search across all resources...
            </div>
          </div>
        </div>
      )}
    </header>
  );
}
