/**
 * SaveBar — inline "Name this scenario + Save" strip shown below any results panel.
 * Also renders an optional "Export CSV" button when onExport is provided.
 */
import { useState } from 'react';
import { Save, Check, Download } from 'lucide-react';
import { api } from '../utils/api';

export default function SaveBar({ type, params, result, onExport, exportLabel = 'Export CSV' }) {
  const [name,   setName]   = useState('');
  const [status, setStatus] = useState('idle'); // idle | saving | saved | error
  const [errMsg, setErrMsg] = useState('');

  async function handleSave() {
    const trimmed = name.trim();
    if (!trimmed) return;
    setStatus('saving');
    try {
      await api.saveScenario({
        name: trimmed,
        scenario_type: type,
        parameters: params,
        result,
      });
      setStatus('saved');
    } catch (e) {
      setStatus('error');
      setErrMsg(e.message || 'Save failed');
    }
  }

  function handleKeyDown(e) {
    if (e.key === 'Enter') handleSave();
    if (status !== 'idle') setStatus('idle');
  }

  return (
    <div className="flex flex-wrap items-center gap-2 bg-white rounded-xl border border-slate-100 shadow-sm px-4 py-3">
      <Save size={14} className="text-slate-400 shrink-0" />

      <input
        type="text"
        placeholder="Name this scenario to save…"
        value={name}
        onChange={(e) => { setName(e.target.value); if (status !== 'idle') setStatus('idle'); }}
        onKeyDown={handleKeyDown}
        className="flex-1 min-w-32 text-sm border-none outline-none bg-transparent text-slate-700 placeholder-slate-300"
        disabled={status === 'saving'}
      />

      {status === 'saved' ? (
        <span className="flex items-center gap-1 text-xs font-medium text-emerald-600">
          <Check size={13} /> Saved!
        </span>
      ) : (
        <button
          onClick={handleSave}
          disabled={!name.trim() || status === 'saving'}
          className="text-xs bg-indigo-600 hover:bg-indigo-700 disabled:bg-indigo-300 text-white px-3 py-1.5 rounded-md font-semibold transition-colors"
        >
          {status === 'saving' ? 'Saving…' : 'Save'}
        </button>
      )}

      {status === 'error' && (
        <span className="text-xs text-rose-500">{errMsg}</span>
      )}

      {onExport && (
        <>
          <div className="w-px h-4 bg-slate-200 mx-1" />
          <button
            onClick={onExport}
            className="flex items-center gap-1.5 text-xs text-slate-600 hover:text-indigo-600 font-medium transition-colors"
          >
            <Download size={13} />
            {exportLabel}
          </button>
        </>
      )}
    </div>
  );
}
