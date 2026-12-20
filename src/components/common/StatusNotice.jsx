export default function StatusNotice({ tone = 'neutral', title, children }) {
  const toneStyles = {
    neutral: 'bg-surface border-border text-ink',
    info: 'bg-accent-soft border-[#C8DDFB] text-ink',
    warning: 'bg-[#FFFBEB] border-[#FDE68A] text-[#92400E]',
  };

  return (
    <section
      className={`rounded-panel border px-4 py-3 text-sm ${toneStyles[tone] || toneStyles.neutral}`}
      role="status"
    >
      {title && <h2 className="text-[14px] font-semibold mb-1">{title}</h2>}
      <div className="text-muted text-[13px] leading-relaxed">{children}</div>
    </section>
  );
}
