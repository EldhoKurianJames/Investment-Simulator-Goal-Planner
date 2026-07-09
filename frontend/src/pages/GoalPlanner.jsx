import { useState } from 'react';
import { Target, Loader2, TrendingUp, AlertCircle } from 'lucide-react';
import { api } from '../utils/api';
import { formatCurrency, formatCompact } from '../utils/formatting';
import SaveBar from '../components/SaveBar';
import FormField from '../components/FormField';
import PageHeader from '../components/PageHeader';

function validate(f) {
  const e = {};
  if (!f.target_amount || f.target_amount <= 0) e.target_amount = 'Enter a positive amount';
  if (!f.years || f.years < 1 || f.years > 50) e.years = '1–50 years';
  if (!f.expected_return_rate || f.expected_return_rate <= 0 || f.expected_return_rate > 50) e.expected_return_rate = '0.1–50%';
  if (f.inflation_rate < 0 || f.inflation_rate > 30) e.inflation_rate = '0–30%';
  return e;
}

function ScenarioCard({ title, color, borderColor, result, isHighlighted }) {
  const gain = result.target_amount - result.total_invested;
  return (
    <div className={`rounded-xl border ${borderColor} p-5 ${isHighlighted ? 'bg-indigo-50' : 'bg-white'} shadow-sm`}>
      <p className={`text-xs font-bold uppercase tracking-wider mb-4 ${color}`}>{title}</p>
      <div className="flex flex-col gap-3">
        <div>
          <p className="text-xs text-slate-400 mb-0.5">Target Corpus</p>
          <p className="text-2xl font-bold text-slate-900">{formatCompact(result.target_amount)}</p>
        </div>
        <div className={`rounded-lg px-4 py-3 ${isHighlighted ? 'bg-indigo-600' : 'bg-slate-100'}`}>
          <p className={`text-xs font-semibold mb-0.5 ${isHighlighted ? 'text-indigo-100' : 'text-slate-500'}`}>Required Monthly SIP</p>
          <p className={`text-3xl font-bold ${isHighlighted ? 'text-white' : 'text-slate-900'}`}>{formatCompact(result.required_monthly_sip)}</p>
        </div>
        <div className="grid grid-cols-2 gap-2 text-sm">
          <div>
            <p className="text-xs text-slate-400">You'll invest</p>
            <p className="font-semibold text-slate-700">{formatCompact(result.total_invested)}</p>
          </div>
          <div>
            <p className="text-xs text-slate-400">Expected gains</p>
            <p className="font-semibold text-emerald-600">{formatCompact(gain)}</p>
          </div>
        </div>
      </div>
    </div>
  );
}

export default function GoalPlanner() {
  const [form, setForm] = useState({
    target_amount: 5000000,
    years: 15,
    expected_return_rate: 12,
    inflation_rate: 6,
  });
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
      const data = await api.goalPlanner({
        target_amount: Number(form.target_amount),
        years: Number(form.years),
        expected_return_rate: Number(form.expected_return_rate),
        inflation_rate: Number(form.inflation_rate),
      });
      setResult(data);
    } catch (err) {
      setApiError(err.message);
    } finally {
      setLoading(false);
    }
  }

  const inflationMultiple = result
    ? (result.inflation_adjusted.target_amount / result.nominal.target_amount).toFixed(2)
    : null;

  return (
    <div className="max-w-7xl mx-auto px-4 sm:px-6 py-8">
      <PageHeader
        title="Goal-Based Planner"
        subtitle="Find the monthly SIP needed to reach your financial goal"
        icon={Target}
      />

      <div className="grid lg:grid-cols-3 gap-6">
        {/* Form */}
        <div className="bg-white rounded-xl shadow-sm border border-slate-100 p-6">
          <h2 className="font-semibold text-slate-800 mb-5">Goal Parameters</h2>
          <form onSubmit={handleSubmit} className="flex flex-col gap-4">
            <FormField
              label="Target Corpus (₹)"
              hint="In today's purchasing power"
              type="number" min="10000" step="10000"
              value={form.target_amount}
              onChange={(e) => set('target_amount', e.target.value)}
              error={errors.target_amount}
            />
            <FormField
              label="Time Horizon (Years)"
              type="number" min="1" max="50"
              value={form.years}
              onChange={(e) => set('years', e.target.value)}
              error={errors.years}
            />
            <FormField
              label="Expected Annual Return (%)"
              hint="Nifty historical avg ≈ 12–14%"
              type="number" min="0.1" max="50" step="0.5"
              value={form.expected_return_rate}
              onChange={(e) => set('expected_return_rate', e.target.value)}
              error={errors.expected_return_rate}
            />
            <FormField
              label="Inflation Rate (%)"
              hint="India avg CPI ≈ 5–7%"
              type="number" min="0" max="30" step="0.5"
              value={form.inflation_rate}
              onChange={(e) => set('inflation_rate', e.target.value)}
              error={errors.inflation_rate}
            />

            {apiError && (
              <div className="text-xs text-rose-600 bg-rose-50 border border-rose-200 rounded-lg px-3 py-2">{apiError}</div>
            )}
            <button
              type="submit" disabled={loading}
              className="flex items-center justify-center gap-2 w-full py-2.5 bg-indigo-600 hover:bg-indigo-700 disabled:bg-indigo-400 text-white font-semibold rounded-lg transition-colors text-sm"
            >
              {loading ? <><Loader2 size={15} className="animate-spin" /> Calculating…</> : 'Calculate Required SIP'}
            </button>
          </form>

          {/* Formula note */}
          <div className="mt-4 bg-slate-50 rounded-lg px-3 py-2.5 text-xs text-slate-500">
            <p className="font-medium text-slate-600 mb-1">Formula used</p>
            <p className="font-mono">PMT = FV × r / ((1+r)ⁿ − 1)</p>
            <p className="mt-1">where r = annual_rate/12, n = years × 12</p>
          </div>
        </div>

        {/* Results */}
        <div className="lg:col-span-2 flex flex-col gap-5">
          {result ? (
            <>
              {/* Inflation warning */}
              {form.inflation_rate > 0 && (
                <div className="flex gap-3 bg-amber-50 border border-amber-200 rounded-xl px-5 py-4 text-sm text-amber-800">
                  <AlertCircle size={16} className="shrink-0 mt-0.5" />
                  <div>
                    <p className="font-semibold mb-1">Inflation impact over {form.years} years</p>
                    <p>
                      At {form.inflation_rate}% annual inflation, your target of{' '}
                      <strong>{formatCompact(result.nominal.target_amount)}</strong> today will need to be{' '}
                      <strong>{formatCompact(result.inflation_adjusted.target_amount)}</strong> in{' '}
                      {form.years} years to have the same purchasing power ({inflationMultiple}× more).
                    </p>
                  </div>
                </div>
              )}

              {/* Two scenario cards */}
              <div className="grid sm:grid-cols-2 gap-4">
                <ScenarioCard
                  title="Nominal Target"
                  color="text-indigo-600"
                  borderColor="border-indigo-100"
                  result={result.nominal}
                  isHighlighted={true}
                />
                <ScenarioCard
                  title="Inflation-Adjusted Target"
                  color="text-amber-600"
                  borderColor="border-amber-100"
                  result={result.inflation_adjusted}
                  isHighlighted={false}
                />
              </div>

              {/* Assumptions recap */}
              <div className="bg-white rounded-xl border border-slate-100 shadow-sm px-5 py-4 grid grid-cols-3 gap-4 text-center text-sm">
                <div>
                  <p className="text-xs text-slate-400 mb-0.5">Horizon</p>
                  <p className="font-bold text-slate-800">{result.years} years</p>
                </div>
                <div>
                  <p className="text-xs text-slate-400 mb-0.5">Expected Return</p>
                  <p className="font-bold text-emerald-600">{result.expected_return_rate}% p.a.</p>
                </div>
                <div>
                  <p className="text-xs text-slate-400 mb-0.5">Inflation</p>
                  <p className="font-bold text-amber-600">{result.inflation_rate}% p.a.</p>
                </div>
              </div>
              <SaveBar type="goal_planner" params={form} result={result} />
            </>
          ) : (
            <div className="bg-white rounded-xl shadow-sm border border-slate-100 flex items-center justify-center h-64 text-slate-400 text-sm">
              {loading
                ? <span className="flex items-center gap-2"><Loader2 size={16} className="animate-spin" /> Calculating…</span>
                : 'Enter your goal details and click Calculate'}
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
