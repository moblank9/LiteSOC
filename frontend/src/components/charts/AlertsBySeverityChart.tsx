import { PieChart, Pie, Cell, Tooltip, ResponsiveContainer, Legend } from 'recharts';

interface AlertsBySeverityChartProps {
  data: { severity: string; count: number }[];
}

const COLORS: Record<string, string> = {
  critical: '#ef4444',
  high: '#f97316',
  medium: '#eab308',
  low: '#3b82f6',
  info: '#6b7280',
};

function CustomTooltip({ active, payload }: { active?: boolean; payload?: Array<{ name: string; value: number }> }) {
  if (!active || !payload?.length) return null;
  return (
    <div className="bg-gray-800 border border-gray-700 rounded-lg px-3 py-2 shadow-xl">
      <p className="text-sm font-medium text-gray-200 capitalize">{payload[0].name}</p>
      <p className="text-sm text-gray-400">{payload[0].value} alerts</p>
    </div>
  );
}

export default function AlertsBySeverityChart({ data }: AlertsBySeverityChartProps) {
  if (!data.length) {
    return (
      <div className="rounded-xl border border-gray-800 bg-gray-900 p-6 h-full">
        <h3 className="text-sm font-semibold text-gray-300 mb-4">Alerts by Severity</h3>
        <div className="flex items-center justify-center h-48 text-sm text-gray-500">No data</div>
      </div>
    );
  }

  const total = data.reduce((sum, d) => sum + d.count, 0);

  return (
    <div className="rounded-xl border border-gray-800 bg-gray-900 p-6 h-full">
      <h3 className="text-sm font-semibold text-gray-300 mb-4">Alerts by Severity</h3>
      <ResponsiveContainer width="100%" height={240}>
        <PieChart>
          <Pie
            data={data}
            dataKey="count"
            nameKey="severity"
            cx="50%"
            cy="50%"
            innerRadius={55}
            outerRadius={85}
            strokeWidth={0}
          >
            {data.map((entry) => (
              <Cell key={entry.severity} fill={COLORS[entry.severity] ?? '#6b7280'} />
            ))}
          </Pie>
          <Tooltip content={<CustomTooltip />} />
          <Legend
            verticalAlign="bottom"
            height={36}
            formatter={(value: string) => (
              <span className="text-xs text-gray-400 capitalize">{value}</span>
            )}
          />
          <text x="50%" y="45%" textAnchor="middle" className="fill-gray-100 text-xl font-bold">
            {total}
          </text>
          <text x="50%" y="55%" textAnchor="middle" className="fill-gray-500 text-xs">
            Total
          </text>
        </PieChart>
      </ResponsiveContainer>
    </div>
  );
}
