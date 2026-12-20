import { useState } from 'react';
import { Outlet, useLocation } from 'react-router-dom';
import { Menu, X } from 'lucide-react';
import Sidebar from './Sidebar.jsx';

export default function AppShell() {
  const [sidebarOpen, setSidebarOpen] = useState(false);
  const { pathname } = useLocation();
  const isFullBleed = pathname === '/planner';

  return (
    <div className="flex min-h-screen bg-page text-ink">
      <Sidebar isOpen={sidebarOpen} onNavigate={() => setSidebarOpen(false)} />

      {sidebarOpen && (
        <button
          type="button"
          aria-label="Close navigation menu"
          className="fixed inset-0 z-[1050] bg-black/20 md:hidden"
          onClick={() => setSidebarOpen(false)}
        />
      )}

      <div className="flex min-w-0 flex-1 flex-col">
        <div className="flex items-center justify-between border-b border-border bg-surface px-4 py-3 md:hidden">
          <span className="text-[16px] font-semibold text-ink">Meridian</span>
          <button
            type="button"
            aria-label={sidebarOpen ? 'Close navigation menu' : 'Open navigation menu'}
            aria-expanded={sidebarOpen}
            onClick={() => setSidebarOpen((open) => !open)}
            className="inline-flex h-8 w-8 items-center justify-center rounded-control border border-border text-ink hover:bg-page"
          >
            {sidebarOpen ? <X size={16} /> : <Menu size={16} />}
          </button>
        </div>

        <main
          className={
            isFullBleed
              ? 'relative min-w-0 flex-1 overflow-hidden'
              : 'min-w-0 flex-1 px-5 py-5 md:px-7 md:py-6'
          }
        >
          <Outlet />
        </main>
      </div>
    </div>
  );
}
