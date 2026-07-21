import { AreaChart, Area, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer } from 'recharts';
import { format, parseISO } from 'date-fns';

interface EventsTimelineChartProps {
  data: { timestamp: string; count: number; severity: string }[];
}

const SEVERITY_COLORS: Record<string, string> = {
  critical: '#ef4444',
  high: '#f97316',
  medium: '#eab308',
  low: '#3b82f6',
  info: '#6b7280',
};

function CustomTooltip({ active, payload, label }: { active?: boolean; payload?: Array<{ name: string; value: number; color: string }>; label?: string }) {
  if (!active || !payload?.length) return null;
  const ts = label ? (() => { try { return format(parseISO(label), 'MMM d, HH:mm'); } catch { return label; } })() : '';
  return (
    <div className="bg-gray-800 border border-gray-700 rounded-lg px-3 py-2 shadow-xl">
      <p className="text-xs text-gray-400 mb-1">{ts}</p>
      {payload.map((p) => (
        <p key={p.name} className="text-sm capitalize" style={{ color: p.color }}>
          {p.name}: {p.value}
        </p>
      ))}
    </div>
  );
}

export default function EventsTimelineChart({ data }: EventsTimelineChartProps) {
  if (!data.length) {
    return (
      <div className="rounded-xl border border-gray-800 bg-gray-900 p-6 h-full">
        <h3 className="text-sm font-semibold text-gray-300 mb-4">Events Timeline (24h)</h3>
        <div className="flex items-center justify-center h-64 text-sm text-gray-500">No event data</div>
      </div>
    );
  }

  const severityOrder = ['critical', 'high', 'medium', 'low', 'info'];
  const uniqueSeverities = severityOrder.filter((s) => data.some((d) => d.severity === s));

  const aggregated = data.reduce<Record<string, { timestamp: string; [key: string]: string | number }>>((acc, d) => {
    if (!acc[d.timestamp]) acc[d.timestamp] = { timestamp: d.timestamp };
    acc[d.timestamp][d.severity] = d.count;
    return acc;
  }, {});
  const chartData = Object.values(aggregated).sort((a, b) =>
    String(a.timestamp).localeCompare(String(b.timestamp))
  );

  return (
    <div className="rounded-xl border border-gray-800 bg-gray-900 p-6 h-full">
      <h3 className="text-sm font-semibold text-gray-300 mb-4">Events Timeline (24h)</h3>
      <ResponsiveContainer width="100%" height={260}>
        <AreaChart data={chartData} margin={{ top: 5, right: 10, left: 0, bottom: 0 }}>
          <defs>
            {uniqueSeverities.map((s) => (
              <linearGradient key={s} id={`grad-${s}`} x1="0" y1="0" x2="0" y2="1">
                <stop offset="5%" stopColor={SEVERITY_COLORS[s]} stopOpacity={0.3} />
                <stop offset="95%" stopColor={SEVERITY_COLORS[s]} stopOpacity={0} />
              </linearGradient>
            ))}
          </defs>
          <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
          <XAxis
            dataKey="timestamp"
            tick={{ fontSize: 11, fill: '#6b7280' }}
            tickFormatter={(v: string) => { try { return format(parseISO(v), 'HH:mm'); } catch { return v; } }}
            stroke="#1e293b"
          />
          <YAxis tick={{ fontSize: 11, fill: '#6b7280' }} stroke="#1e293b" allowDecimals={false} />
          <Tooltip content={<CustomTooltip />} />
          {uniqueSeverities.map((s) => (
            <Area
              key={s}
              type="monotone"
              dataKey={s}
              stackId="1"
              stroke={SEVERITY_COLORS[s]}
              fill={`url(#grad-${s})`}
              strokeWidth={2}
            />
          ))}
        </AreaChart>
      </ResponsiveContainer>
    </div>
  );
}
