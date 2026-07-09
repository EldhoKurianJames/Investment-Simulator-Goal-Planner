import { useEffect, useState } from 'react';
import { Bookmark, Trash2, Loader2, TrendingUp, BarChart2, Shuffle, Target } from 'lucide-react';
import { api } from '../utils/api';
import { formatCompact } from '../utils/formatting';
import PageHeader from '../components/PageHeader';

const TYPE_META = {
  sip:            { label: 'SIP Simulator',    color: 'bg-indigo-50 text-indigo-700',  Icon: TrendingUp },
  lumpsum_vs_sip: { label: 'Lumpsum vs SIP',   color: 'bg-emerald-50 text-emerald-700', Icon: BarChart2  },
  monte_carlo:    { label: 'Monte Carlo',       color: 'bg-amber-50 text-amber-700',    Icon: Shuffle    },
  goal_planner:   { label: 'Goal Planner',      color: 'bg-rose-50 text-rose-700',      Icon: Target     },
};

function getKeyMetric(type, result) {
  try {
    switch (type) {
      case 'sip':
        return `Corpus ${formatCompact(result.final_corpus)} · XIRR ${result.xirr?.toFixed(2)}%`;
      case 'lumpsum_vs_sip':
        return `SIP ${formatCompact(result.sip?.final_corpus)} vs Lumpsum ${formatCompact(result.lumpsum?.final_corpus)}`;
      case 'monte_carlo':
        return `Median ${formatCompact(result.final_corpus?.p50)} · Range ${formatCompact(result.final_corpus?.p10)}–${formatCompact(result.final_corpus?.p90)}`;
      case 'goal_planner':
        return `Monthly SIP ${formatCompact(result.nominal?.required_monthly_sip)} for ${result.years} yrs`;
      default:
        return '';
    }
  } catch {
    return '';
  }
}

function formatDate(iso) {
  if (!iso) return '';
  return new Date(iso).toLocaleString('en-IN', {
    day: '2-digit', month: 'short', year: 'numeric',
    hour: '2-digit', minute: '2-digit',
  });
}

export default function SavedScenarios() {
  const [scenarios, setScenarios] = useState([]);
  const [loading,   setLoading]   = useState(true);
  const [deleting,  setDeleting]  = useState(null); // id being deleted
  const [error,     setError]     = useState('');

  async function load() {
    setLoading(true);
    try {
      const data = await api.listScenarios();
      setScenarios(data.scenarios);
    } catch (e) {
      setError(e.message);
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => { load(); }, []);

  async function handleDelete(id) {
    setDeleting(id);
    try {
      await api.deleteScenario(id);
      setScenarios((prev) => prev.filter((s) => s.id !== id));
    } catch (e) {
      setError(e.message);
    } finally {
      setDeleting(null);
    }
  }

  return (
    <div className="max-w-7xl mx-auto px-4 sm:px-6 py-8">
      <PageHeader
        title="Saved Scenarios"
        subtitle="All simulation results you've saved — stored locally in SQLite"
        icon={Bookmark}
      />

      {error && (
        <div className="mb-4 text-sm text-rose-600 bg-rose-50 border border-rose-200 rounded-lg px-4 py-3">
          {error}
        </div>
      )}

      {loading ? (
        <div className="flex items-center justify-center h-48 text-slate-400">
          <Loader2 size={20} className="animate-spin mr-2" /> Loading scenarios…
        </div>
      ) : scenarios.length === 0 ? (
        <div className="bg-white rounded-xl border border-slate-100 shadow-sm flex flex-col items-center justify-center py-20 text-center gap-3">
          <Bookmark size={36} className="text-slate-200" />
          <p className="text-slate-500 font-medium">No saved scenarios yet</p>
          <p className="text-slate-400 text-sm max-w-xs">
            Run a simulation on any page and use the "Save" bar below the results to save it here.
          </p>
        </div>
      ) : (
        <div className="flex flex-col gap-3">
          {scenarios.map((s) => {
            const meta = TYPE_META[s.scenario_type] || { label: s.scenario_type, color: 'bg-slate-50 text-slate-700', Icon: Bookmark };
            const { Icon } = meta;
            return (
              <div
                key={s.id}
                className="bg-white rounded-xl border border-slate-100 shadow-sm px-5 py-4 flex items-start justify-between gap-4"
              >
                <div className="flex items-start gap-4 min-w-0">
                  {/* Type icon */}
                  <div className={`w-9 h-9 rounded-lg ${meta.color} flex items-center justify-center shrink-0 mt-0.5`}>
                    <Icon size={16} />
                  </div>

                  <div className="min-w-0">
                    <div className="flex items-center gap-2 flex-wrap">
                      <p className="font-semibold text-slate-900 truncate">{s.name}</p>
                      <span className={`text-xs font-medium px-2 py-0.5 rounded-full ${meta.color}`}>
                        {meta.label}
                      </span>
                    </div>
                    <p className="text-sm text-slate-500 mt-0.5 truncate">{getKeyMetric(s.scenario_type, s.result)}</p>
                    <p className="text-xs text-slate-400 mt-1">{formatDate(s.created_at)}</p>
                  </div>
                </div>

                {/* Delete button */}
                <button
                  onClick={() => handleDelete(s.id)}
                  disabled={deleting === s.id}
                  className="text-slate-300 hover:text-rose-500 transition-colors shrink-0 p-1.5 rounded-lg hover:bg-rose-50"
                  title="Delete scenario"
                >
                  {deleting === s.id
                    ? <Loader2 size={15} className="animate-spin" />
                    : <Trash2 size={15} />}
                </button>
              </div>
            );
          })}

          <p className="text-xs text-center text-slate-400 pt-2">
            {scenarios.length} scenario{scenarios.length !== 1 ? 's' : ''} saved
          </p>
        </div>
      )}
    </div>
  );
}
