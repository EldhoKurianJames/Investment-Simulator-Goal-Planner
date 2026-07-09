import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { TrendingUp, BarChart2, Target, Shuffle, ArrowRight } from 'lucide-react';
import { api } from '../utils/api';
import { formatCompact, formatPct } from '../utils/formatting';

const features = [
  {
    to: '/sip',
    icon: TrendingUp,
    color: 'bg-indigo-50 text-indigo-600',
    title: 'SIP Simulator',
    desc: 'Simulate monthly SIP returns on real Nifty 50 data. Supports annual step-up and shows XIRR.',
  },
  {
    to: '/compare',
    icon: BarChart2,
    color: 'bg-emerald-50 text-emerald-600',
    title: 'Lumpsum vs SIP',
    desc: 'Compare both strategies on the same total capital and see which won historically.',
  },
  {
    to: '/montecarlo',
    icon: Shuffle,
    color: 'bg-amber-50 text-amber-600',
    title: 'Monte Carlo',
    desc: 'See a realistic range of future outcomes — not just one optimistic number.',
  },
  {
    to: '/goal',
    icon: Target,
    color: 'bg-rose-50 text-rose-600',
    title: 'Goal Planner',
    desc: 'Find the monthly SIP you need to hit a financial goal, adjusted for inflation.',
  },
];

export default function Dashboard() {
  const [stats, setStats] = useState(null);

  useEffect(() => {
    api.niftyData().then((d) => setStats(d.summary)).catch(() => {});
  }, []);

  return (
    <div className="max-w-7xl mx-auto px-4 sm:px-6 py-10">
      {/* Hero */}
      <div className="text-center mb-12">
        <div className="inline-flex items-center gap-2 bg-indigo-50 text-indigo-700 text-xs font-semibold px-3 py-1.5 rounded-full mb-4">
          <TrendingUp size={13} />
          Powered by real Nifty 50 data
        </div>
        <h1 className="text-4xl sm:text-5xl font-bold text-slate-900 mb-4 leading-tight">
          Simulate your SIP.<br className="hidden sm:block" />
          <span className="text-indigo-600"> See the real numbers.</span>
        </h1>
        <p className="text-slate-500 text-lg max-w-xl mx-auto">
          Use historical Nifty 50 index data to simulate SIP returns, compare strategies,
          and plan for your financial goals — no guesswork.
        </p>
        <div className="flex justify-center gap-3 mt-6">
          <Link
            to="/sip"
            className="inline-flex items-center gap-2 bg-indigo-600 hover:bg-indigo-700 text-white px-5 py-2.5 rounded-lg font-medium transition-colors text-sm"
          >
            Start Simulating <ArrowRight size={15} />
          </Link>
          <Link
            to="/goal"
            className="inline-flex items-center gap-2 bg-white border border-slate-200 hover:border-slate-300 text-slate-700 px-5 py-2.5 rounded-lg font-medium transition-colors text-sm"
          >
            Plan a Goal
          </Link>
        </div>
      </div>

      {/* Live Nifty stats bar */}
      {stats && (
        <div className="bg-white border border-slate-200 rounded-xl px-6 py-4 mb-10 flex flex-wrap gap-6 justify-between items-center shadow-sm">
          <div>
            <p className="text-xs text-slate-400 font-medium uppercase tracking-wider">Latest Close</p>
            <p className="text-xl font-bold text-slate-900">{formatCompact(stats.price_range.latest)}</p>
          </div>
          <div>
            <p className="text-xs text-slate-400 font-medium uppercase tracking-wider">Data Range</p>
            <p className="text-sm font-semibold text-slate-700">{stats.date_range.start} → {stats.date_range.end}</p>
          </div>
          <div>
            <p className="text-xs text-slate-400 font-medium uppercase tracking-wider">Avg Monthly Return</p>
            <p className="text-xl font-bold text-emerald-600">{formatPct(stats.return_stats.mean_monthly_return_pct)}</p>
          </div>
          <div>
            <p className="text-xs text-slate-400 font-medium uppercase tracking-wider">Best Month</p>
            <p className="text-xl font-bold text-emerald-600">{formatPct(stats.return_stats.best_month_pct)}</p>
          </div>
          <div>
            <p className="text-xs text-slate-400 font-medium uppercase tracking-wider">Worst Month</p>
            <p className="text-xl font-bold text-rose-600">{formatPct(stats.return_stats.worst_month_pct)}</p>
          </div>
          <div>
            <p className="text-xs text-slate-400 font-medium uppercase tracking-wider">Total Months</p>
            <p className="text-xl font-bold text-slate-900">{stats.total_months}</p>
          </div>
        </div>
      )}

      {/* Feature cards */}
      <div className="grid sm:grid-cols-2 lg:grid-cols-4 gap-4">
        {features.map(({ to, icon: Icon, color, title, desc }) => (
          <Link
            key={to}
            to={to}
            className="bg-white border border-slate-100 rounded-xl p-5 shadow-sm hover:shadow-md hover:border-slate-200 transition-all group"
          >
            <div className={`w-10 h-10 rounded-lg ${color} flex items-center justify-center mb-4`}>
              <Icon size={18} />
            </div>
            <h3 className="font-semibold text-slate-900 mb-1.5 group-hover:text-indigo-600 transition-colors">{title}</h3>
            <p className="text-sm text-slate-500 leading-relaxed">{desc}</p>
          </Link>
        ))}
      </div>
    </div>
  );
}
