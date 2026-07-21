import { type ReactNode } from 'react';
import { clsx } from 'clsx';

interface StatCardProps {
  label: string;
  value: number | string;
  icon: ReactNode;
  color: 'red' | 'green' | 'blue' | 'orange' | 'yellow' | 'purple';
  subtitle?: string;
}

const colorClasses: Record<string, { bg: string; icon: string; ring: string }> = {
  red: { bg: 'bg-red-500/10', icon: 'text-red-400', ring: 'ring-red-500/20' },
  green: { bg: 'bg-green-500/10', icon: 'text-green-400', ring: 'ring-green-500/20' },
  blue: { bg: 'bg-blue-500/10', icon: 'text-blue-400', ring: 'ring-blue-500/20' },
  orange: { bg: 'bg-orange-500/10', icon: 'text-orange-400', ring: 'ring-orange-500/20' },
  yellow: { bg: 'bg-yellow-500/10', icon: 'text-yellow-400', ring: 'ring-yellow-500/20' },
  purple: { bg: 'bg-purple-500/10', icon: 'text-purple-400', ring: 'ring-purple-500/20' },
};

export default function StatCard({ label, value, icon, color, subtitle }: StatCardProps) {
  const c = colorClasses[color] ?? colorClasses.blue;
  return (
    <div className={clsx('rounded-xl border border-gray-800 bg-gray-900 p-5 ring-1 transition-all hover:ring-2', c.ring)}>
      <div className="flex items-center justify-between">
        <div className="min-w-0 flex-1">
          <p className="text-sm font-medium text-gray-400 truncate">{label}</p>
          <p className="mt-1 text-2xl font-bold text-gray-100">{value}</p>
          {subtitle && <p className="mt-0.5 text-xs text-gray-500">{subtitle}</p>}
        </div>
        <div className={clsx('flex-shrink-0 flex items-center justify-center w-12 h-12 rounded-lg', c.bg)}>
          <span className={c.icon}>{icon}</span>
        </div>
      </div>
    </div>
  );
}
