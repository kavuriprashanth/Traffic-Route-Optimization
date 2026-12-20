import { useState } from 'react';
import { Outlet, useLocation } from 'react-router-dom';
import { Menu, Moon, RefreshCw, Sun, X } from 'lucide-react';
import Sidebar from './Sidebar.jsx';
import { useTheme } from '../../hooks/themeContext.js';
import { useLiveTraffic } from '../../hooks/liveTrafficContext.js';
import { formatTimestampShort } from '../../lib/dataHelpers.js';

const CONNECTION_BADGE = {
  live: { label: 'LIVE', dot: 'bg-[#16A34A]', text: 'text-[#15803D] dark:text-[#4ADE80]' },
  partial: { label: 'PARTIAL', dot: 'bg-[#D97706]', text: 'text-[#B45309] dark:text-[#FBBF24]' },
  stale: { label: 'STALE', dot: 'bg-[#EA580C]', text: 'text-[#C2410C] dark:text-[#FB923C]' },
  not_configured: { label: 'MODELLED', dot: 'bg-accent', text: 'text-accent' },
  auth_error: { label: 'AUTH ERR', dot: 'bg-[#DC2626]', text: 'text-[#B91C1C] dark:text-[#F87171]' },
  rate_limited: { label: 'LIMITED', dot: 'bg-[#EA580C]', text: 'text-[#C2410C] dark:text-[#FB923C]' },
  unavailable: { label: 'UNAVAIL', dot: 'bg-[#DC2626]', text: 'text-[#B91C1C] dark:text-[#F87171]' },
  offline: { label: 'OFFLINE', dot: 'bg-[#64748B]', text: 'text-muted' },
  loading: { label: 'CHECKING', dot: 'bg-[#64748B]', text: 'text-muted' },
};

export default function AppShell() {
  const [sidebarOpen, setSidebarOpen] = useState(false);
  const { pathname } = useLocation();
  const isFullBleed = pathname === '/planner';
  const { isDark, toggleTheme } = useTheme();
  const live = useLiveTraffic();

  const statusMeta = CONNECTION_BADGE[live.connectionState] || CONNECTION_BADGE.loading;
  const themeLabel = isDark ? 'Switch to light mode' : 'Switch to dark mode';

  return (
    <div className="flex min-h-screen bg-page text-ink">
      <Sidebar isOpen={sidebarOpen} onNavigate={() => setSidebarOpen(false)} />

      {sidebarOpen && (
        <button
          type="button"
          aria-label="Close navigation menu"
          className="fixed inset-0 z-[1050] bg-black/30 md:hidden"
          onClick={() => setSidebarOpen(false)}
        />
      )}

      <div className="flex min-w-0 flex-1 flex-col">
        {/* Global application header with live status, refresh, and mandatory light/dark toggle */}
        <header className="sticky top-0 z-[1030] flex h-14 shrink-0 items-center justify-between gap-3 border-b border-border bg-surface px-4 md:px-6">
          <div className="flex items-center gap-2.5 min-w-0">
            <button
              type="button"
              aria-label={sidebarOpen ? 'Close navigation menu' : 'Open navigation menu'}
              aria-expanded={sidebarOpen}
              onClick={() => setSidebarOpen((open) => !open)}
              className="inline-flex h-8 w-8 items-center justify-center rounded-control border border-border bg-surface text-ink hover:bg-page md:hidden"
            >
              {sidebarOpen ? <X size={16} /> : <Menu size={16} />}
            </button>
            <span className="text-[15px] font-semibold text-ink md:hidden">Meridian</span>
            <div
              className="hidden sm:flex items-center gap-2 text-[12px]"
              title={live.data?.message || live.error || 'Traffic data connection state'}
            >
              <span className={`inline-block h-2 w-2 rounded-full ${statusMeta.dot}`} />
              <span className={`font-semibold tracking-wide ${statusMeta.text}`}>
                {statusMeta.label}
              </span>
              {live.data?.last_updated_utc && (
                <span className="text-muted">
                  Updated {formatTimestampShort(live.data.last_updated_utc)}
                </span>
              )}
            </div>
          </div>

          <div className="flex items-center gap-2 shrink-0">
            <label htmlFor="meridian-refresh-interval" className="sr-only">
              Auto-refresh interval
            </label>
            <select
              id="meridian-refresh-interval"
              value={String(live.intervalSec)}
              onChange={(e) => live.setIntervalSec(Number(e.target.value))}
              className="hidden sm:block rounded-control border border-border bg-surface px-2 py-1 text-[12px] text-ink"
              title="Live traffic refresh interval"
            >
              <option value="30">30s</option>
              <option value="60">60s</option>
              <option value="120">2m</option>
              <option value="0">Manual</option>
            </select>

            <button
              type="button"
              onClick={() => live.refresh(true)}
              disabled={live.refreshing}
              title="Refresh traffic data now"
              aria-label="Refresh traffic data now"
              className="inline-flex h-8 items-center gap-1.5 rounded-control border border-border bg-surface px-2.5 text-[12px] font-medium text-ink hover:bg-page disabled:opacity-60"
            >
              <RefreshCw size={13} className={live.refreshing ? 'animate-spin' : ''} />
              <span className="hidden sm:inline">Refresh</span>
            </button>

            <button
              type="button"
              onClick={toggleTheme}
              title={themeLabel}
              aria-label={themeLabel}
              className="inline-flex h-8 w-8 items-center justify-center rounded-control border border-border bg-surface text-ink hover:bg-page"
            >
              {isDark ? <Sun size={15} /> : <Moon size={15} />}
            </button>
          </div>
        </header>

        <main
          className={
            isFullBleed
              ? 'relative min-w-0 flex-1 overflow-hidden'
              : 'min-w-0 flex-1 px-4 py-5 sm:px-6 md:px-7 md:py-6'
          }
        >
          <Outlet />
        </main>
      </div>
    </div>
  );
}
