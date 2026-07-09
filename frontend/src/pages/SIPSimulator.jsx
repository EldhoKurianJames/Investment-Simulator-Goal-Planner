import { useState } from 'react';
import { TrendingUp, Loader2 } from 'lucide-react';
import {
  AreaChart, Area, XAxis, YAxis, CartesianGrid, Tooltip, Legend, ResponsiveContainer,
} from 'recharts';
import { api } from '../utils/api';
import { formatCurrency, formatCompact, formatPct, formatPctPA, formatDateShort, downsample, downloadCSV } from '../utils/formatting';
import StatCard from '../components/StatCard';
import FormField from '../components/FormField';
import PageHeader from '../components/PageHeader';
import SaveBar from '../components/SaveBar';

const DATA_START = '2007-10-01';
const DATA_END   = new Date().toISOString().slice(0, 10);

function validate(f) {
  const e = {};
  if (!f.monthly_investment || f.monthly_investment <= 0) e.monthly_investment = 'Enter a positive amount';
  if (!f.start_date) e.start_date = 'Required';
  if (!f.end_date)   e.end_date   = 'Required';
  if (f.start_date && f.end_date && f.start_date >= f.end_date) e.end_date = 'Must be after start date';
  if (f.step_up && (f.step_up_percent < 0 || f.step_up_percent > 100)) e.step_up_percent = '0–100 %';
  return e;
}

export default function SIPSimulator() {
  const [form, setForm] = useState({
    monthly_investment: 10000,
    start_date: '2015-01-01',
    end_date: '2025-01-01',
    step_up: false,
    step_up_percent: 10,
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
      const data = await api.simulateSip({
        monthly_investment: Number(form.monthly_investment),
        start_date: form.start_date,
        end_date: form.end_date,
        step_up_percent: form.step_up ? Number(form.step_up_percent) : 0,
      });
      setResult(data);
    } catch (err) {
      setApiError(err.message);
    } finally {
      setLoading(false);
    }
  }

  const chartData = result
    ? downsample(result.monthly_data).map((d) => ({
        ...d,
        label: formatDateShort(d.date),
      }))
    : [];

  const gain = result ? result.final_corpus - result.total_invested : 0;

  return (
    <div className="max-w-7xl mx-auto px-4 sm:px-6 py-8">
      <PageHeader
        title="SIP Simulator"
        subtitle="Simulate monthly SIP returns on real Nifty 50 historical data"
        icon={TrendingUp}
      />

      <div className="grid lg:grid-cols-3 gap-6">
        {/* Form */}
        <div className="bg-white rounded-xl shadow-sm border border-slate-100 p-6 lg:col-span-1">
          <h2 className="font-semibold text-slate-800 mb-5">Simulation Parameters</h2>
          <form onSubmit={handleSubmit} className="flex flex-col gap-4">
            <FormField
              label="Monthly Investment (₹)"
              type="number" min="100" step="100"
              value={form.monthly_investment}
              onChange={(e) => set('monthly_investment', e.target.value)}
              error={errors.monthly_investment}
            />
            <FormField
              label="Start Date"
              hint={`Earliest available: ${DATA_START}`}
              type="date" min={DATA_START} max={DATA_END}
              value={form.start_date}
              onChange={(e) => set('start_date', e.target.value)}
              error={errors.start_date}
            />
            <FormField
              label="End Date"
              type="date" min={DATA_START} max={DATA_END}
              value={form.end_date}
              onChange={(e) => set('end_date', e.target.value)}
              error={errors.end_date}
            />

            {/* Step-up toggle */}
            <div className="flex items-center justify-between py-1">
              <div>
                <p className="text-sm font-medium text-slate-700">Annual Step-up</p>
                <p className="text-xs text-slate-400">Increase SIP by % every year</p>
              </div>
              <button
                type="button"
                onClick={() => set('step_up', !form.step_up)}
                className={`relative w-10 h-5 rounded-full transition-colors ${form.step_up ? 'bg-indigo-600' : 'bg-slate-200'}`}
              >
                <span className={`absolute top-0.5 w-4 h-4 bg-white rounded-full shadow transition-transform ${form.step_up ? 'translate-x-5' : 'translate-x-0.5'}`} />
              </button>
            </div>
            {form.step_up && (
              <FormField
                label="Step-up %"
                type="number" min="1" max="100" step="1"
                value={form.step_up_percent}
                onChange={(e) => set('step_up_percent', e.target.value)}
                error={errors.step_up_percent}
              />
            )}

            {apiError && (
              <div className="text-xs text-rose-600 bg-rose-50 border border-rose-200 rounded-lg px-3 py-2">
                {apiError}
              </div>
            )}

            <button
              type="submit"
              disabled={loading}
              className="mt-1 flex items-center justify-center gap-2 w-full py-2.5 bg-indigo-600 hover:bg-indigo-700 disabled:bg-indigo-400 text-white font-semibold rounded-lg transition-colors text-sm"
            >
              {loading ? <><Loader2 size={15} className="animate-spin" /> Calculating…</> : 'Calculate SIP Returns'}
            </button>
          </form>
        </div>

        {/* Results */}
        <div className="lg:col-span-2 flex flex-col gap-5">
          {result ? (
            <>
              {/* Stat cards */}
              <div className="grid grid-cols-2 sm:grid-cols-3 gap-3">
                <StatCard label="Total Invested" value={formatCompact(result.total_invested)} />
                <StatCard label="Final Corpus"   value={formatCompact(result.final_corpus)} accent="blue" />
                <StatCard label="Gains"          value={formatCompact(gain)} accent={gain >= 0 ? 'green' : 'red'} />
                <StatCard label="Absolute Return" value={formatPct(result.absolute_returns)} accent={result.absolute_returns >= 0 ? 'green' : 'red'} />
                <StatCard label="CAGR (approx)"  value={formatPctPA(result.cagr)} sub="Uses total invested as base" />
                <StatCard label="XIRR (true)"    value={formatPctPA(result.xirr)} sub="Accounts for exact timing" accent="blue" />
              </div>

              {/* Chart */}
              <div className="bg-white rounded-xl shadow-sm border border-slate-100 p-5">
                <p className="text-sm font-semibold text-slate-700 mb-4">Corpus Growth vs Total Invested</p>
                <ResponsiveContainer width="100%" height={280}>
                  <AreaChart data={chartData} margin={{ top: 5, right: 10, bottom: 5, left: 10 }}>
                    <defs>
                      <linearGradient id="colorCorpus" x1="0" y1="0" x2="0" y2="1">
                        <stop offset="5%"  stopColor="#4F46E5" stopOpacity={0.25} />
                        <stop offset="95%" stopColor="#4F46E5" stopOpacity={0.02} />
                      </linearGradient>
                      <linearGradient id="colorInvested" x1="0" y1="0" x2="0" y2="1">
                        <stop offset="5%"  stopColor="#94A3B8" stopOpacity={0.3} />
                        <stop offset="95%" stopColor="#94A3B8" stopOpacity={0.02} />
                      </linearGradient>
                    </defs>
                    <CartesianGrid strokeDasharray="3 3" stroke="#F1F5F9" />
                    <XAxis dataKey="label" tick={{ fontSize: 11, fill: '#94A3B8' }} tickLine={false} axisLine={false} interval="preserveStartEnd" />
                    <YAxis tickFormatter={(v) => formatCompact(v)} tick={{ fontSize: 11, fill: '#94A3B8' }} tickLine={false} axisLine={false} width={72} />
                    <Tooltip
                      formatter={(v, name) => [formatCurrency(v), name === 'corpus' ? 'Portfolio Value' : 'Total Invested']}
                      labelFormatter={(l) => `Date: ${l}`}
                      contentStyle={{ fontSize: 12, borderRadius: 8, border: '1px solid #E2E8F0' }}
                    />
                    <Legend formatter={(v) => v === 'corpus' ? 'Portfolio Value' : 'Total Invested'} iconType="circle" iconSize={8} wrapperStyle={{ fontSize: 12 }} />
                    <Area type="monotone" dataKey="invested" stroke="#94A3B8" fill="url(#colorInvested)" strokeWidth={1.5} dot={false} />
                    <Area type="monotone" dataKey="corpus"   stroke="#4F46E5" fill="url(#colorCorpus)"   strokeWidth={2}   dot={false} />
                  </AreaChart>
                </ResponsiveContainer>
              </div>
              <SaveBar
                type="sip"
                params={form}
                result={result}
                onExport={() =>
                  downloadCSV(
                    `sip_${form.start_date}_${form.end_date}.csv`,
                    ['Date', 'Total Invested (INR)', 'Portfolio Value (INR)', 'Gain/Loss (INR)'],
                    result.monthly_data.map((d) => [
                      d.date,
                      Math.round(d.invested),
                      Math.round(d.corpus),
                      Math.round(d.corpus - d.invested),
                    ])
                  )
                }
              />
            </>
          ) : (
            <div className="bg-white rounded-xl shadow-sm border border-slate-100 flex items-center justify-center h-64 text-slate-400 text-sm">
              {loading
                ? <span className="flex items-center gap-2"><Loader2 size={16} className="animate-spin" /> Running simulation…</span>
                : 'Fill in the form and click Calculate to see results'}
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
