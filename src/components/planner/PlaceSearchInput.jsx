import { useEffect, useId, useRef, useState } from 'react';
import { X } from 'lucide-react';
import { geocodePlaces } from '../../api/client.js';

export default function PlaceSearchInput({
  label,
  placeholder,
  value,
  onSelect,
  onClear,
}) {
  const inputId = useId();
  const containerRef = useRef(null);
  // null means "show the selected value's label"; string means user is actively typing.
  const [draft, setDraft] = useState(null);
  const [results, setResults] = useState([]);
  const [open, setOpen] = useState(false);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);

  const displayValue = draft !== null ? draft : value?.short_name || value?.name || '';

  useEffect(() => {
    const handleOutside = (event) => {
      if (containerRef.current && !containerRef.current.contains(event.target)) {
        setOpen(false);
        setDraft(null);
      }
    };
    document.addEventListener('mousedown', handleOutside);
    return () => document.removeEventListener('mousedown', handleOutside);
  }, []);

  useEffect(() => {
    if (!open || draft === null) return undefined;
    const trimmed = draft.trim();
    if (trimmed.length < 2) return undefined;

    const controller = new AbortController();
    const timer = setTimeout(async () => {
      setLoading(true);
      setError(null);
      try {
        const res = await geocodePlaces(trimmed, 6, controller.signal);
        setResults(res.results || []);
      } catch (err) {
        if (err.name !== 'AbortError') {
          setError(err.message || 'Search failed');
          setResults([]);
        }
      } finally {
        setLoading(false);
      }
    }, 280);

    return () => {
      clearTimeout(timer);
      controller.abort();
    };
  }, [draft, open]);

  return (
    <div ref={containerRef} className="relative">
      <label htmlFor={inputId} className="mb-1 block text-[12px] font-medium text-muted">
        {label}
      </label>
      <div className="relative">
        <input
          id={inputId}
          type="text"
          value={displayValue}
          placeholder={placeholder}
          autoComplete="off"
          onFocus={() => setOpen(true)}
          onChange={(e) => {
            const next = e.target.value;
            setDraft(next);
            setOpen(true);
            if (next.trim().length < 2) {
              setResults([]);
              setError(null);
              setLoading(false);
            }
          }}
          onKeyDown={(e) => {
            if (e.key === 'Escape') {
              setOpen(false);
              setDraft(null);
            }
          }}
          className="w-full rounded-control border border-border bg-surface py-1.5 pr-7 pl-2.5 text-[13px] text-ink placeholder:text-muted/70 focus:border-accent"
        />
        {(displayValue || value) && (
          <button
            type="button"
            aria-label={`Clear ${label.toLowerCase()}`}
            onClick={() => {
              setDraft('');
              setResults([]);
              setError(null);
              setOpen(false);
              onClear();
            }}
            className="absolute top-1/2 right-1.5 -translate-y-1/2 rounded p-0.5 text-muted hover:text-ink"
          >
            <X size={13} />
          </button>
        )}
      </div>

      {open && (loading || error || results.length > 0) && (
        <div
          role="listbox"
          aria-label={`${label} suggestions`}
          className="absolute top-full right-0 left-0 z-[1020] mt-1 max-h-52 overflow-y-auto rounded-control border border-border bg-surface shadow-sm"
        >
          {loading && <p className="px-3 py-2 text-[12px] text-muted">Searching...</p>}
          {error && <p className="px-3 py-2 text-[12px] text-[#B91C1C] dark:text-[#FCA5A5]">{error}</p>}
          {!loading &&
            !error &&
            results.map((item) => (
              <button
                key={item.id}
                type="button"
                role="option"
                aria-selected={value?.id === item.id}
                onClick={() => {
                  onSelect(item);
                  setDraft(null);
                  setOpen(false);
                }}
                className="flex w-full items-start justify-between gap-2 border-b border-border px-3 py-2 text-left last:border-b-0 hover:bg-page"
              >
                <div className="min-w-0">
                  <p className="truncate text-[13px] font-medium text-ink">{item.short_name}</p>
                  <p className="truncate text-[11px] text-muted">{item.name}</p>
                </div>
                <span className="shrink-0 text-[10px] font-medium uppercase tracking-wide text-muted">
                  {item.source === 'hyderabad_hubs_local' ? 'hub' : 'osm'}
                </span>
              </button>
            ))}
        </div>
      )}
    </div>
  );
}
