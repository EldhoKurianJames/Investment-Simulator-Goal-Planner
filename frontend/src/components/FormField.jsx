/**
 * FormField — labelled input wrapper with optional error display.
 * Passes all extra props (type, min, max, step, value, onChange…) to the <input>.
 */
export default function FormField({ label, hint, error, ...inputProps }) {
  return (
    <div className="flex flex-col gap-1">
      <label className="text-sm font-medium text-slate-700">{label}</label>
      {hint && <p className="text-xs text-slate-400 -mt-0.5">{hint}</p>}
      <input
        className={`w-full px-3 py-2 rounded-lg border text-sm text-slate-900
          placeholder-slate-300 focus:outline-none focus:ring-2 focus:ring-indigo-500 focus:border-transparent
          transition-shadow ${error ? 'border-rose-400 bg-rose-50' : 'border-slate-200 bg-white'}`}
        {...inputProps}
      />
      {error && <p className="text-xs text-rose-500">{error}</p>}
    </div>
  );
}
