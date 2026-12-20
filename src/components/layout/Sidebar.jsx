import { NavLink } from 'react-router-dom';
import { NAV_ITEMS } from '../../lib/constants.js';
import { useLiveTraffic } from '../../hooks/liveTrafficContext.js';

export default function Sidebar({ isOpen, onNavigate }) {
  const { connectionState } = useLiveTraffic();
  const isLive = connectionState === 'live' || connectionState === 'partial';

  return (
    <aside
      aria-label="Primary navigation"
      className={[
        'fixed inset-y-0 left-0 z-[1100] flex w-52 shrink-0 flex-col border-r border-border bg-surface transition-transform duration-150',
        'md:static md:z-auto md:translate-x-0',
        isOpen ? 'translate-x-0' : '-translate-x-full',
      ].join(' ')}
    >
      <div className="flex h-14 items-center px-5 border-b border-border">
        <span className="text-[18px] font-semibold tracking-tight text-ink">Meridian</span>
      </div>

      <nav className="flex-1 space-y-0.5 px-3 py-4">
        {NAV_ITEMS.map((item) => (
          <NavLink
            key={item.path}
            to={item.path}
            end={item.path === '/'}
            onClick={onNavigate}
            className={({ isActive }) =>
              [
                'block rounded-control px-3 py-2 text-[14px] font-medium transition-colors',
                isActive
                  ? 'bg-accent-soft text-accent'
                  : 'text-muted hover:bg-page hover:text-ink',
              ].join(' ')
            }
          >
            {item.label}
          </NavLink>
        ))}
      </nav>

      <div className="border-t border-border px-5 py-4">
        <p className="text-[12px] leading-snug text-muted">
          {isLive
            ? 'Live TomTom feed active with BPR modelling layer.'
            : 'Simulated BPR model when live feed is unavailable.'}
        </p>
      </div>
    </aside>
  );
}
