import { NavLink } from 'react-router-dom';
import { TrendingUp } from 'lucide-react';

const links = [
  { to: '/', label: 'Dashboard', end: true },
  { to: '/sip', label: 'SIP Simulator' },
  { to: '/compare', label: 'Lumpsum vs SIP' },
  { to: '/montecarlo', label: 'Monte Carlo' },
  { to: '/goal',  label: 'Goal Planner' },
  { to: '/saved', label: 'Saved' },
];

export default function Navbar() {
  return (
    <header className="sticky top-0 z-50 bg-white border-b border-slate-200">
      <div className="max-w-7xl mx-auto px-4 sm:px-6">
        <div className="flex items-center justify-between h-16">
          {/* Logo */}
          <NavLink to="/" className="flex items-center gap-2 text-indigo-600">
            <TrendingUp size={22} strokeWidth={2.5} />
            <span className="font-bold text-lg text-slate-900 tracking-tight">
              Nifty<span className="text-indigo-600">SIP</span>
            </span>
          </NavLink>

          {/* Nav links */}
          <nav className="hidden sm:flex items-center gap-1">
            {links.map(({ to, label, end }) => (
              <NavLink
                key={to}
                to={to}
                end={end}
                className={({ isActive }) =>
                  `px-3 py-1.5 rounded-md text-sm font-medium transition-colors ${
                    isActive
                      ? 'bg-indigo-50 text-indigo-700'
                      : 'text-slate-600 hover:text-slate-900 hover:bg-slate-100'
                  }`
                }
              >
                {label}
              </NavLink>
            ))}
          </nav>

          {/* Mobile: just show short labels */}
          <nav className="flex sm:hidden items-center gap-1 overflow-x-auto">
            {links.map(({ to, label, end }) => (
              <NavLink
                key={to}
                to={to}
                end={end}
                className={({ isActive }) =>
                  `px-2 py-1 rounded text-xs font-medium whitespace-nowrap transition-colors ${
                    isActive ? 'bg-indigo-50 text-indigo-700' : 'text-slate-500'
                  }`
                }
              >
                {label}
              </NavLink>
            ))}
          </nav>
        </div>
      </div>
    </header>
  );
}
