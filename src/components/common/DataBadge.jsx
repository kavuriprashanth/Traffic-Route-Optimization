export default function DataBadge({ tone = 'neutral', children, className = '' }) {
  const styles = {
    neutral: 'border-border bg-surface text-muted',
    accent: 'border-[#C8DDFB] bg-accent-soft text-accent',
    free: 'border-[#BBF7D0] bg-[#F0FDF4] text-[#15803D]',
    moderate: 'border-[#FDE68A] bg-[#FFFBEB] text-[#B45309]',
    heavy: 'border-[#FED7AA] bg-[#FFF7ED] text-[#C2410C]',
    severe: 'border-[#FECACA] bg-[#FEF2F2] text-[#B91C1C]',
  };
  return (
    <span
      className={`inline-flex items-center rounded-control border px-2 py-0.5 text-[12px] font-medium whitespace-nowrap ${styles[tone] || styles.neutral} ${className}`}
    >
      {children}
    </span>
  );
}
