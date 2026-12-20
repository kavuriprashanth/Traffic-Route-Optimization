export default function KpiCard({ label, value, caption, formula }) {
  return (
    <div
      className="rounded-panel border border-border bg-surface px-4 py-3.5"
      title={formula || undefined}
    >
      <p className="text-[12px] font-medium text-muted">{label}</p>
      <p className="mt-1 text-[22px] font-semibold leading-tight tracking-tight tabular-nums text-ink">
        {value}
      </p>
      {caption && <p className="mt-1 text-[12px] text-muted">{caption}</p>}
    </div>
  );
}
