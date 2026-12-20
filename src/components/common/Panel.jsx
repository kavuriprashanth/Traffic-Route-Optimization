export default function Panel({ title, action, children, className = '', bodyClassName = '' }) {
  return (
    <section
      className={`rounded-panel border border-border bg-surface ${className}`}
    >
      {(title || action) && (
        <div className="flex items-center justify-between gap-3 border-b border-border px-4 py-3">
          {title && <h2 className="text-[14px] font-semibold text-ink">{title}</h2>}
          {action && <div className="shrink-0">{action}</div>}
        </div>
      )}
      <div className={bodyClassName || 'p-4'}>{children}</div>
    </section>
  );
}
