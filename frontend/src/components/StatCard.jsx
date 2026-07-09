/**
 * StatCard — displays a single metric (label + value + optional sub-label).
 * accent prop: 'default' | 'green' | 'red' | 'blue'
 */
export default function StatCard({ label, value, sub, accent = 'default' }) {
  const valueColors = {
    default: 'text-slate-900',
    green:   'text-emerald-600',
    red:     'text-rose-600',
    blue:    'text-indigo-600',
  };

  return (
    <div className="bg-white rounded-xl p-5 shadow-sm border border-slate-100 flex flex-col gap-1">
      <p className="text-xs font-semibold text-slate-400 uppercase tracking-wider">{label}</p>
      <p className={`text-2xl font-bold leading-tight ${valueColors[accent]}`}>{value}</p>
      {sub && <p className="text-xs text-slate-400">{sub}</p>}
    </div>
  );
}
