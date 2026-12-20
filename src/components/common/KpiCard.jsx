import SourceTag from './SourceTag.jsx';

export default function KpiCard({ label, value, caption, formula, source }) {
  return (
    <div
      className="rounded-panel border border-border bg-surface px-4 py-3.5"
      title={formula || undefined}
    >
      <div className="flex items-start justify-between gap-2">
        <p className="text-[12px] font-medium text-muted">{label}</p>
        {source && <SourceTag source={source} />}
      </div>
      <p className="mt-1 text-[22px] font-semibold leading-tight tracking-tight tabular-nums text-ink">
        {value}
      </p>
      {caption && <p className="mt-1 text-[12px] text-muted">{caption}</p>}
    </div>
  );
}
