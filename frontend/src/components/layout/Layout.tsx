import { useState, useEffect } from 'react';
import { Outlet } from 'react-router-dom';
import Sidebar from './Sidebar';
import Header from './Header';

interface LayoutProps {
  wsConnected?: boolean;
  notificationCount?: number;
}

export default function Layout({ wsConnected = true, notificationCount = 0 }: LayoutProps) {
  const [sidebarCollapsed, setSidebarCollapsed] = useState(false);

  return (
    <div className="min-h-screen bg-gray-950 text-gray-100">
      <Sidebar />

      <div className="lg:ml-64 flex flex-col min-h-screen">
        <Header wsConnected={wsConnected} notificationCount={notificationCount} />

        <main className="flex-1 p-6 overflow-auto">
          <Outlet />
        </main>
      </div>
    </div>
  );
}
