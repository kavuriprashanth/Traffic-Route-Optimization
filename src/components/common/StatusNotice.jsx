export default function StatusNotice({ tone = 'neutral', title, children }) {
  const toneStyles = {
    neutral: 'bg-surface border-border text-ink',
    info: 'bg-accent-soft border-accent-border text-ink',
    warning:
      'bg-[#FFFBEB] border-[#FDE68A] text-[#92400E] dark:bg-[#422006]/60 dark:border-[#854D0E] dark:text-[#FDE68A]',
  };

  return (
    <section
      className={`rounded-panel border px-4 py-3 text-sm ${toneStyles[tone] || toneStyles.neutral}`}
      role="status"
    >
      {title && <h2 className="mb-1 text-[14px] font-semibold">{title}</h2>}
      <div className="text-[13px] leading-relaxed text-muted dark:text-ink/80">{children}</div>
    </section>
  );
}
