const SOURCE_META = {
  LIVE: {
    label: 'LIVE',
    title: 'Obtained directly from an active traffic provider (TomTom).',
    cls: 'border-[#86EFAC] bg-[#F0FDF4] text-[#15803D] dark:border-[#166534] dark:bg-[#052E16] dark:text-[#4ADE80]',
  },
  ESTIMATED: {
    label: 'ESTIMATED',
    title: 'Derived from incomplete provider observations (e.g. speed-based congestion or CO₂ factor).',
    cls: 'border-[#FDE68A] bg-[#FFFBEB] text-[#B45309] dark:border-[#854D0E] dark:bg-[#422006] dark:text-[#FBBF24]',
  },
  MODELLED: {
    label: 'MODELLED',
    title: 'Calculated by the BPR simulation or optimization model, not live measurements.',
    cls: 'border-accent-border bg-accent-soft text-accent',
  },
  STALE: {
    label: 'STALE',
    title: 'Cached observation retained because the live provider was temporarily unreachable or rate-limited.',
    cls: 'border-[#FED7AA] bg-[#FFF7ED] text-[#C2410C] dark:border-[#9A3412] dark:bg-[#431407] dark:text-[#FB923C]',
  },
  UNAVAILABLE: {
    label: 'UNAVAILABLE',
    title: 'The provider did not supply this measurement.',
    cls: 'border-border bg-surface-muted text-muted',
  },
};

export default function SourceTag({ source = 'MODELLED', className = '' }) {
  const key = String(source || 'MODELLED').toUpperCase();
  const meta = SOURCE_META[key] || SOURCE_META.MODELLED;
  return (
    <span
      title={meta.title}
      className={`inline-flex items-center rounded border px-1.5 py-0.5 text-[10px] font-semibold tracking-wide uppercase whitespace-nowrap ${meta.cls} ${className}`}
    >
      {meta.label}
    </span>
  );
}
