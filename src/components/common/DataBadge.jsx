export default function DataBadge({ tone = 'neutral', children, className = '' }) {
  const styles = {
    neutral: 'border-border bg-surface-muted text-muted',
    accent: 'border-accent-border bg-accent-soft text-accent',
    free: 'border-[#BBF7D0] bg-[#F0FDF4] text-[#15803D] dark:border-[#166534] dark:bg-[#052E16] dark:text-[#4ADE80]',
    moderate: 'border-[#FDE68A] bg-[#FFFBEB] text-[#B45309] dark:border-[#854D0E] dark:bg-[#422006] dark:text-[#FBBF24]',
    heavy: 'border-[#FED7AA] bg-[#FFF7ED] text-[#C2410C] dark:border-[#9A3412] dark:bg-[#431407] dark:text-[#FB923C]',
    severe: 'border-[#FECACA] bg-[#FEF2F2] text-[#B91C1C] dark:border-[#991B1B] dark:bg-[#450A0A] dark:text-[#F87171]',
  };
  return (
    <span
      className={`inline-flex items-center rounded-control border px-2 py-0.5 text-[12px] font-medium whitespace-nowrap ${styles[tone] || styles.neutral} ${className}`}
    >
      {children}
    </span>
  );
}
