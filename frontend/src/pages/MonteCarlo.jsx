import { useState } from 'react';
import { Shuffle, Loader2, Info } from 'lucide-react';
import {
  ComposedChart, Area, Line, XAxis, YAxis, CartesianGrid, Tooltip, Legend, ResponsiveContainer,
} from 'recharts';
import { api } from '../utils/api';
import { formatCompact, formatCurrency, downloadCSV } from '../utils/formatting';
import SaveBar from '../components/SaveBar';
import StatCard from '../components/StatCard';
import FormField from '../components/FormField';
import PageHeader from '../components/PageHeader';

function validate(f) {
  const e = {};
  if (!f.monthly_investment || f.monthly_investment <= 0) e.monthly_investment = 'Enter a positive amount';
  if (!f.years || f.years < 1 || f.years > 50) e.years = '1–50 years';
  if (f.num_simulations < 100 || f.num_simulations > 5000) e.num_simulations = '100–5000';
  return e;
}

export default function MonteCarlo() {
  const [form, setForm] = useState({ monthly_investment: 10000, years: 15, num_simulations: 1000 });
  const [errors, setErrors] = useState({});
  const [loading, setLoading] = useState(false);
  const [result, setResult] = useState(null);
  const [apiError, setApiError] = useState('');

  function set(key, val) { setForm((f) => ({ ...f, [key]: val })); }

  async function handleSubmit(e) {
    e.preventDefault();
    const errs = validate(form);
    setErrors(errs);
    if (Object.keys(errs).length) return;

    setLoading(true); setApiError(''); setResult(null);
    try {
      const data = await api.simulateMonteCarlo({
        monthly_investment: Number(form.monthly_investment),
        years: Number(form.years),
        num_simulations: Number(form.num_simulations),
      });
      setResult(data);
    } catch (err) {
      setApiError(err.message);
    } finally {
      setLoading(false);
    }
  }

  // Transform yearly_data into chart-friendly format and add a "band width" for fill
  const chartData = result
    ? result.yearly_data.years.map((yr, i) => ({
        year: `Yr ${yr}`,
        p10: result.yearly_data.p10[i],
        p50: result.yearly_data.p50[i],
        p90: result.yearly_data.p90[i],
        // For the stacked area "band": base = p10, band = p90 - p10
        base: result.yearly_data.p10[i],
        band: result.yearly_data.p90[i] - result.yearly_data.p10[i],
      }))
    : [];

  const totalInvested = result ? result.total_invested : null;

  return (
    <div className="max-w-7xl mx-auto px-4 sm:px-6 py-8">
      <PageHeader
        title="Monte Carlo Projection"
        subtitle="See a realistic range of outcomes — not just one number"
        icon={Shuffle}
      />

      <div className="grid lg:grid-cols-3 gap-6">
        {/* Form */}
        <div className="bg-white rounded-xl shadow-sm border border-slate-100 p-6">
          <h2 className="font-semibold text-slate-800 mb-5">Projection Parameters</h2>
          <form onSubmit={handleSubmit} className="flex flex-col gap-4">
            <FormField
              label="Monthly Investment (₹)"
              type="number" min="100" step="100"
              value={form.monthly_investment}
              onChange={(e) => set('monthly_investment', e.target.value)}
              error={errors.monthly_investment}
            />
            <FormField
              label="Years to Project"
              hint="1–50 years"
              type="number" min="1" max="50"
              value={form.years}
              onChange={(e) => set('years', e.target.value)}
              error={errors.years}
            />
            <FormField
              label="Number of Simulations"
              hint="Higher = more accurate, slower"
              type="number" min="100" max="5000" step="100"
              value={form.num_simulations}
              onChange={(e) => set('num_simulations', e.target.value)}
              error={errors.num_simulations}
            />

            {/* Info box */}
            <div className="flex gap-2 bg-amber-50 border border-amber-200 rounded-lg px-3 py-2.5 text-xs text-amber-700">
              <Info size={13} className="mt-0.5 shrink-0" />
              <span>Uses the actual distribution of historical Nifty monthly returns — not a fixed assumed rate.</span>
            </div>

            {apiError && (
              <div className="text-xs text-rose-600 bg-rose-50 border border-rose-200 rounded-lg px-3 py-2">{apiError}</div>
            )}
            <button
              type="submit" disabled={loading}
              className="flex items-center justify-center gap-2 w-full py-2.5 bg-indigo-600 hover:bg-indigo-700 disabled:bg-indigo-400 text-white font-semibold rounded-lg transition-colors text-sm"
            >
              {loading ? <><Loader2 size={15} className="animate-spin" /> Simulating…</> : `Run ${form.num_simulations} Simulations`}
            </button>
          </form>
        </div>

        {/* Results */}
        <div className="lg:col-span-2 flex flex-col gap-5">
          {result ? (
            <>
              {/* Percentile stat cards */}
              <div className="grid grid-cols-3 gap-3">
                <StatCard
                  label="Pessimistic (p10)"
                  value={formatCompact(result.final_corpus.p10)}
                  sub="10% of scenarios ended worse"
                  accent="red"
                />
                <StatCard
                  label="Median (p50)"
                  value={formatCompact(result.final_corpus.p50)}
                  sub="Half above, half below"
                  accent="blue"
                />
                <StatCard
                  label="Optimistic (p90)"
                  value={formatCompact(result.final_corpus.p90)}
                  sub="10% of scenarios ended better"
                  accent="green"
                />
              </div>

              {/* Interpretation */}
              <div className="bg-indigo-50 border border-indigo-100 rounded-xl px-5 py-4 text-sm text-indigo-800">
                <p className="font-semibold mb-1">What this means</p>
                <p>
                  After investing {formatCompact(Number(form.monthly_investment))}/month for {form.years} years
                  (total {formatCompact(totalInvested)}), in <strong>80% of historical scenarios</strong> your
                  corpus falls between{' '}
                  <strong>{formatCompact(result.final_corpus.p10)}</strong> and{' '}
                  <strong>{formatCompact(result.final_corpus.p90)}</strong>.
                  The median outcome is{' '}
                  <strong>{formatCompact(result.final_corpus.p50)}</strong>.
                </p>
              </div>

              {/* Fan chart */}
              <div className="bg-white rounded-xl shadow-sm border border-slate-100 p-5">
                <p className="text-sm font-semibold text-slate-700 mb-1">Projected Corpus Range (Fan Chart)</p>
                <p className="text-xs text-slate-400 mb-4">Shaded band = p10 to p90 range · Line = median (p50)</p>
                <ResponsiveContainer width="100%" height={280}>
                  <ComposedChart data={chartData} margin={{ top: 5, right: 10, bottom: 5, left: 10 }}>
                    <defs>
                      <linearGradient id="bandFill" x1="0" y1="0" x2="0" y2="1">
                        <stop offset="5%"  stopColor="#4F46E5" stopOpacity={0.2} />
                        <stop offset="95%" stopColor="#4F46E5" stopOpacity={0.05} />
                      </linearGradient>
                    </defs>
                    <CartesianGrid strokeDasharray="3 3" stroke="#F1F5F9" />
                    <XAxis dataKey="year" tick={{ fontSize: 11, fill: '#94A3B8' }} tickLine={false} axisLine={false} />
                    <YAxis tickFormatter={(v) => formatCompact(v)} tick={{ fontSize: 11, fill: '#94A3B8' }} tickLine={false} axisLine={false} width={72} />
                    <Tooltip
                      formatter={(v, name) => {
                        if (name === 'base')  return [formatCurrency(v), 'P10 (Pessimistic)'];
                        if (name === 'band')  return [formatCurrency(v + (chartData.find(d => d.year === name)?.base || 0)), 'P90 (Optimistic)'];
                        if (name === 'p50')   return [formatCurrency(v), 'Median (P50)'];
                        return [formatCurrency(v), name];
                      }}
                      contentStyle={{ fontSize: 12, borderRadius: 8, border: '1px solid #E2E8F0' }}
                    />
                    {/* Stacked areas: base (p10) + band (p90-p10) = outer fill */}
                    <Area type="monotone" dataKey="base" stackId="fan" stroke="none" fill="#E0E7FF" fillOpacity={0.8} dot={false} legendType="none" />
                    <Area type="monotone" dataKey="band" stackId="fan" stroke="#818CF8" fill="url(#bandFill)" fillOpacity={1} dot={false} name="P10–P90 range" />
                    <Line type="monotone" dataKey="p50" stroke="#4F46E5" strokeWidth={2.5} dot={false} name="Median (P50)" />
                  </ComposedChart>
                </ResponsiveContainer>
              </div>

              {/* Distribution params */}
              <div className="bg-slate-50 rounded-xl border border-slate-200 px-5 py-3.5 text-xs text-slate-500 flex gap-6">
                <span>Mean monthly return used: <strong className="text-slate-700">{result.distribution_params.mean_monthly_return_pct}%</strong></span>
                <span>Std dev: <strong className="text-slate-700">{result.distribution_params.std_monthly_return_pct}%</strong></span>
                <span>Simulations: <strong className="text-slate-700">{result.num_simulations.toLocaleString()}</strong></span>
              </div>
              <SaveBar
                type="monte_carlo"
                params={form}
                result={result}
                onExport={() =>
                  downloadCSV(
                    `monte_carlo_${form.years}yr.csv`,
                    ['Year', 'P10 Pessimistic (INR)', 'Median P50 (INR)', 'P90 Optimistic (INR)'],
                    result.yearly_data.years.map((yr, i) => [
                      yr,
                      Math.round(result.yearly_data.p10[i]),
                      Math.round(result.yearly_data.p50[i]),
                      Math.round(result.yearly_data.p90[i]),
                    ])
                  )
                }
              />
            </>
          ) : (
            <div className="bg-white rounded-xl shadow-sm border border-slate-100 flex items-center justify-center h-64 text-slate-400 text-sm">
              {loading
                ? <span className="flex items-center gap-2"><Loader2 size={16} className="animate-spin" /> Running {form.num_simulations} simulations…</span>
                : 'Configure the projection and click Run Simulations'}
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
