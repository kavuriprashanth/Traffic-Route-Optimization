export default function PageHeader({ title, subtitle, badge }) {
  return (
    <header className="mb-5 flex flex-wrap items-start justify-between gap-3">
      <div>
        <h1 className="text-[22px] font-semibold leading-tight tracking-tight text-ink">
          {title}
        </h1>
        {subtitle && <p className="mt-1 text-[14px] text-muted">{subtitle}</p>}
      </div>
      {badge && (
        <span className="inline-flex items-center rounded-control border border-border bg-surface px-2.5 py-1 text-[12px] font-medium text-muted">
          {badge}
        </span>
      )}
    </header>
  );
}
