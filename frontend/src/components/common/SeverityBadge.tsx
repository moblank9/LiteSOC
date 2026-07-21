interface SeverityBadgeProps {
  severity: 'critical' | 'high' | 'medium' | 'low' | 'info';
}

const severityConfig: Record<string, { bg: string; text: string; dot: string }> = {
  critical: {
    bg: 'bg-red-500/15 border-red-500/30',
    text: 'text-red-400',
    dot: 'bg-red-400',
  },
  high: {
    bg: 'bg-orange-500/15 border-orange-500/30',
    text: 'text-orange-400',
    dot: 'bg-orange-400',
  },
  medium: {
    bg: 'bg-yellow-500/15 border-yellow-500/30',
    text: 'text-yellow-400',
    dot: 'bg-yellow-400',
  },
  low: {
    bg: 'bg-blue-500/15 border-blue-500/30',
    text: 'text-blue-400',
    dot: 'bg-blue-400',
  },
  info: {
    bg: 'bg-cyan-500/15 border-cyan-500/30',
    text: 'text-cyan-400',
    dot: 'bg-cyan-400',
  },
};

export default function SeverityBadge({ severity }: SeverityBadgeProps) {
  const config = severityConfig[severity] ?? severityConfig.info;

  return (
    <span
      className={`inline-flex items-center gap-1.5 px-2 py-0.5 text-[10px] font-bold uppercase tracking-wider rounded-full border ${config.bg} ${config.text}`}
    >
      <span className={`w-1.5 h-1.5 rounded-full ${config.dot}`} />
      {severity}
    </span>
  );
}
