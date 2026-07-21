import { PieChart, Pie, Cell, Tooltip, ResponsiveContainer } from 'recharts';

interface AgentStatusChartProps {
  online: number;
  offline: number;
  error: number;
}

const STATUS_DATA_KEY: Array<{ key: 'online' | 'offline' | 'error'; label: string; color: string }> = [
  { key: 'online', label: 'Online', color: '#22c55e' },
  { key: 'offline', label: 'Offline', color: '#6b7280' },
  { key: 'error', label: 'Error', color: '#ef4444' },
];

function CustomTooltip({ active, payload }: { active?: boolean; payload?: Array<{ name: string; value: number }> }) {
  if (!active || !payload?.length) return null;
  return (
    <div className="bg-gray-800 border border-gray-700 rounded-lg px-3 py-2 shadow-xl">
      <p className="text-sm text-gray-200">{payload[0].name}: {payload[0].value}</p>
    </div>
  );
}

export default function AgentStatusChart({ online, offline, error }: AgentStatusChartProps) {
  const total = online + offline + error;

  if (total === 0) {
    return (
      <div className="rounded-xl border border-gray-800 bg-gray-900 p-6">
        <h3 className="text-sm font-semibold text-gray-300 mb-4">Agent Status</h3>
        <div className="flex items-center justify-center h-40 text-sm text-gray-500">No agents</div>
      </div>
    );
  }

  const data = STATUS_DATA_KEY.filter((s) => s.key === 'online' ? online : s.key === 'offline' ? offline : error)
    .map((s) => ({ name: s.label, value: s.key === 'online' ? online : s.key === 'offline' ? offline : error }));

  return (
    <div className="rounded-xl border border-gray-800 bg-gray-900 p-6">
      <h3 className="text-sm font-semibold text-gray-300 mb-4">Agent Status</h3>
      <div className="flex items-center gap-6">
        <ResponsiveContainer width={140} height={140}>
          <PieChart>
            <Pie
              data={data}
              dataKey="value"
              nameKey="name"
              cx="50%"
              cy="50%"
              innerRadius={40}
              outerRadius={60}
              strokeWidth={0}
            >
              {data.map((entry) => {
                const cfg = STATUS_DATA_KEY.find((s) => s.label === entry.name);
                return <Cell key={entry.name} fill={cfg?.color ?? '#6b7280'} />;
              })}
            </Pie>
            <Tooltip content={<CustomTooltip />} />
          </PieChart>
        </ResponsiveContainer>
        <div className="flex flex-col gap-2 text-sm">
          {STATUS_DATA_KEY.map((s) => {
            const val = s.key === 'online' ? online : s.key === 'offline' ? offline : error;
            return (
              <div key={s.key} className="flex items-center gap-2">
                <span className="w-2.5 h-2.5 rounded-full" style={{ backgroundColor: s.color }} />
                <span className="text-gray-400">{s.label}</span>
                <span className="font-semibold text-gray-200 ml-auto">{val}</span>
              </div>
            );
          })}
        </div>
      </div>
    </div>
  );
}
