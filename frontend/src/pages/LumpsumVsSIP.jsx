import { useState } from 'react';
import { BarChart2, Loader2 } from 'lucide-react';
import {
  BarChart, Bar, XAxis, YAxis, CartesianGrid, Tooltip, Legend, ResponsiveContainer, Cell,
} from 'recharts';
import { api } from '../utils/api';
import { formatCurrency, formatCompact, formatPct, formatPctPA, downloadCSV } from '../utils/formatting';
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
  return e;
}

export default function LumpsumVsSIP() {
  const [form, setForm] = useState({
    monthly_investment: 10000,
    start_date: '2015-01-01',
    end_date: '2025-01-01',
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
      const data = await api.simulateLumpsumVsSip({
        monthly_investment: Number(form.monthly_investment),
        start_date: form.start_date,
        end_date: form.end_date,
      });
      setResult(data);
    } catch (err) {
      setApiError(err.message);
    } finally {
      setLoading(false);
    }
  }

  const barData = result
    ? [
        { name: 'SIP',     corpus: result.sip.final_corpus,     invested: result.total_capital },
        { name: 'Lumpsum', corpus: result.lumpsum.final_corpus, invested: result.total_capital },
      ]
    : [];

  const sipWon = result && result.sip.final_corpus > result.lumpsum.final_corpus;

  return (
    <div className="max-w-7xl mx-auto px-4 sm:px-6 py-8">
      <PageHeader
        title="Lumpsum vs SIP Comparison"
        subtitle="Same total capital — which strategy wins historically?"
        icon={BarChart2}
      />

      <div className="grid lg:grid-cols-3 gap-6">
        {/* Form */}
        <div className="bg-white rounded-xl shadow-sm border border-slate-100 p-6">
          <h2 className="font-semibold text-slate-800 mb-5">Parameters</h2>
          <form onSubmit={handleSubmit} className="flex flex-col gap-4">
            <FormField
              label="Monthly SIP Amount (₹)"
              hint="Lumpsum will use the same total capital"
              type="number" min="100" step="100"
              value={form.monthly_investment}
              onChange={(e) => set('monthly_investment', e.target.value)}
              error={errors.monthly_investment}
            />
            <FormField
              label="Start Date"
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

            {apiError && (
              <div className="text-xs text-rose-600 bg-rose-50 border border-rose-200 rounded-lg px-3 py-2">{apiError}</div>
            )}
            <button
              type="submit" disabled={loading}
              className="flex items-center justify-center gap-2 w-full py-2.5 bg-indigo-600 hover:bg-indigo-700 disabled:bg-indigo-400 text-white font-semibold rounded-lg transition-colors text-sm"
            >
              {loading ? <><Loader2 size={15} className="animate-spin" /> Comparing…</> : 'Compare Strategies'}
            </button>
          </form>
        </div>

        {/* Results */}
        <div className="lg:col-span-2 flex flex-col gap-5">
          {result ? (
            <>
              {/* Winner banner */}
              <div className={`rounded-xl px-5 py-3.5 text-sm font-semibold border ${sipWon ? 'bg-indigo-50 border-indigo-200 text-indigo-700' : 'bg-emerald-50 border-emerald-200 text-emerald-700'}`}>
                {sipWon
                  ? `SIP outperformed lumpsum by ${formatCompact(result.sip.final_corpus - result.lumpsum.final_corpus)}`
                  : `Lumpsum outperformed SIP by ${formatCompact(result.lumpsum.final_corpus - result.sip.final_corpus)}`}
                <span className="font-normal text-slate-500 ml-2">on {formatCompact(result.total_capital)} total capital</span>
              </div>

              {/* Side-by-side stat cards */}
              <div className="grid sm:grid-cols-2 gap-4">
                {/* SIP column */}
                <div className="bg-white rounded-xl border border-indigo-100 shadow-sm p-4">
                  <p className="text-xs font-bold text-indigo-600 uppercase tracking-wider mb-3">SIP Strategy</p>
                  <div className="flex flex-col gap-2.5">
                    <div className="flex justify-between text-sm"><span className="text-slate-500">Total Invested</span><span className="font-semibold">{formatCompact(result.sip.total_invested)}</span></div>
                    <div className="flex justify-between text-sm"><span className="text-slate-500">Final Corpus</span><span className="font-bold text-indigo-600">{formatCompact(result.sip.final_corpus)}</span></div>
                    <div className="flex justify-between text-sm"><span className="text-slate-500">Absolute Return</span><span className={`font-semibold ${result.sip.absolute_returns >= 0 ? 'text-emerald-600' : 'text-rose-600'}`}>{formatPct(result.sip.absolute_returns)}</span></div>
                    <div className="flex justify-between text-sm"><span className="text-slate-500">CAGR</span><span className="font-semibold">{formatPctPA(result.sip.cagr)}</span></div>
                    <div className="flex justify-between text-sm"><span className="text-slate-500">XIRR</span><span className="font-semibold text-indigo-600">{formatPctPA(result.sip.xirr)}</span></div>
                  </div>
                </div>

                {/* Lumpsum column */}
                <div className="bg-white rounded-xl border border-emerald-100 shadow-sm p-4">
                  <p className="text-xs font-bold text-emerald-600 uppercase tracking-wider mb-3">Lumpsum Strategy</p>
                  <div className="flex flex-col gap-2.5">
                    <div className="flex justify-between text-sm"><span className="text-slate-500">Total Invested</span><span className="font-semibold">{formatCompact(result.lumpsum.total_invested)}</span></div>
                    <div className="flex justify-between text-sm"><span className="text-slate-500">Final Corpus</span><span className="font-bold text-emerald-600">{formatCompact(result.lumpsum.final_corpus)}</span></div>
                    <div className="flex justify-between text-sm"><span className="text-slate-500">Absolute Return</span><span className={`font-semibold ${result.lumpsum.absolute_returns >= 0 ? 'text-emerald-600' : 'text-rose-600'}`}>{formatPct(result.lumpsum.absolute_returns)}</span></div>
                    <div className="flex justify-between text-sm"><span className="text-slate-500">CAGR</span><span className="font-semibold">{formatPctPA(result.lumpsum.cagr)}</span></div>
                    <div className="flex justify-between text-sm"><span className="text-slate-500">XIRR</span><span className="font-semibold text-emerald-600">{formatPctPA(result.lumpsum.xirr)}</span></div>
                  </div>
                </div>
              </div>

              {/* Bar chart */}
              <div className="bg-white rounded-xl shadow-sm border border-slate-100 p-5">
                <p className="text-sm font-semibold text-slate-700 mb-4">Final Corpus Comparison</p>
                <ResponsiveContainer width="100%" height={220}>
                  <BarChart data={barData} barCategoryGap="40%" margin={{ top: 5, right: 20, bottom: 5, left: 10 }}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#F1F5F9" vertical={false} />
                    <XAxis dataKey="name" tick={{ fontSize: 12, fill: '#64748B' }} axisLine={false} tickLine={false} />
                    <YAxis tickFormatter={(v) => formatCompact(v)} tick={{ fontSize: 11, fill: '#94A3B8' }} axisLine={false} tickLine={false} width={72} />
                    <Tooltip formatter={(v, n) => [formatCurrency(v), n === 'corpus' ? 'Final Corpus' : 'Invested']} contentStyle={{ fontSize: 12, borderRadius: 8, border: '1px solid #E2E8F0' }} />
                    <Legend iconType="circle" iconSize={8} wrapperStyle={{ fontSize: 12 }} />
                    <Bar dataKey="invested" name="Invested" fill="#E2E8F0" radius={[4, 4, 0, 0]} />
                    <Bar dataKey="corpus" name="Final Corpus" radius={[4, 4, 0, 0]}>
                      <Cell fill="#4F46E5" />
                      <Cell fill="#10B981" />
                    </Bar>
                  </BarChart>
                </ResponsiveContainer>
              </div>
              <SaveBar
                type="lumpsum_vs_sip"
                params={form}
                result={result}
                onExport={() =>
                  downloadCSV(
                    `lumpsum_vs_sip_${form.start_date}_${form.end_date}.csv`,
                    ['Strategy', 'Total Capital (INR)', 'Final Corpus (INR)', 'Absolute Return (%)', 'CAGR (%)', 'XIRR (%)'],
                    [
                      ['SIP',     Math.round(result.total_capital), Math.round(result.sip.final_corpus),     result.sip.absolute_returns.toFixed(2),     result.sip.cagr.toFixed(2),     result.sip.xirr.toFixed(2)],
                      ['Lumpsum', Math.round(result.total_capital), Math.round(result.lumpsum.final_corpus), result.lumpsum.absolute_returns.toFixed(2), result.lumpsum.cagr.toFixed(2), result.lumpsum.xirr.toFixed(2)],
                    ]
                  )
                }
              />
            </>
          ) : (
            <div className="bg-white rounded-xl shadow-sm border border-slate-100 flex items-center justify-center h-64 text-slate-400 text-sm">
              {loading
                ? <span className="flex items-center gap-2"><Loader2 size={16} className="animate-spin" /> Comparing…</span>
                : 'Fill in the form to compare strategies'}
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
