export default function PageHeader({ title, subtitle, icon: Icon }) {
  return (
    <div className="mb-8">
      <div className="flex items-center gap-3 mb-2">
        {Icon && (
          <div className="w-9 h-9 rounded-lg bg-indigo-50 flex items-center justify-center">
            <Icon size={18} className="text-indigo-600" />
          </div>
        )}
        <h1 className="text-2xl font-bold text-slate-900">{title}</h1>
      </div>
      {subtitle && <p className="text-slate-500 text-sm ml-12">{subtitle}</p>}
    </div>
  );
}
