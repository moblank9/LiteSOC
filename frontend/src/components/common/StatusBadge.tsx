interface StatusBadgeProps {
  status: string;
}

const statusStyles: Record<string, { bg: string; text: string; label: string }> = {
  new: { bg: 'bg-blue-500/15 border-blue-500/30', text: 'text-blue-400', label: 'New' },
  investigating: {
    bg: 'bg-yellow-500/15 border-yellow-500/30',
    text: 'text-yellow-400',
    label: 'Investigating',
  },
  resolved: {
    bg: 'bg-green-500/15 border-green-500/30',
    text: 'text-green-400',
    label: 'Resolved',
  },
  false_positive: {
    bg: 'bg-gray-500/15 border-gray-500/30',
    text: 'text-gray-400',
    label: 'False Positive',
  },
  open: { bg: 'bg-blue-500/15 border-blue-500/30', text: 'text-blue-400', label: 'Open' },
  contained: {
    bg: 'bg-orange-500/15 border-orange-500/30',
    text: 'text-orange-400',
    label: 'Contained',
  },
  eradicated: {
    bg: 'bg-red-500/15 border-red-500/30',
    text: 'text-red-400',
    label: 'Eradicated',
  },
  recovered: {
    bg: 'bg-green-500/15 border-green-500/30',
    text: 'text-green-400',
    label: 'Recovered',
  },
  closed: { bg: 'bg-gray-500/15 border-gray-500/30', text: 'text-gray-400', label: 'Closed' },
  online: {
    bg: 'bg-green-500/15 border-green-500/30',
    text: 'text-green-400',
    label: 'Online',
  },
  offline: { bg: 'bg-red-500/15 border-red-500/30', text: 'text-red-400', label: 'Offline' },
};

export default function StatusBadge({ status }: StatusBadgeProps) {
  const normalized = status.toLowerCase().replace(/\s+/g, '_');
  const config = statusStyles[normalized] ?? {
    bg: 'bg-gray-500/15 border-gray-500/30',
    text: 'text-gray-400',
    label: status,
  };

  return (
    <span
      className={`inline-flex items-center px-2.5 py-0.5 text-xs font-medium rounded-full border ${config.bg} ${config.text}`}
    >
      {config.label}
    </span>
  );
}
