import { BrowserRouter, Routes, Route } from 'react-router-dom';
import Navbar from './components/Navbar';
import Dashboard from './pages/Dashboard';
import SIPSimulator from './pages/SIPSimulator';
import LumpsumVsSIP from './pages/LumpsumVsSIP';
import MonteCarlo from './pages/MonteCarlo';
import GoalPlanner from './pages/GoalPlanner';
import SavedScenarios from './pages/SavedScenarios';

export default function App() {
  return (
    <BrowserRouter>
      <div className="min-h-screen bg-slate-50 flex flex-col">
        <Navbar />
        <main className="flex-1">
          <Routes>
            <Route path="/"           element={<Dashboard />} />
            <Route path="/sip"        element={<SIPSimulator />} />
            <Route path="/compare"    element={<LumpsumVsSIP />} />
            <Route path="/montecarlo" element={<MonteCarlo />} />
            <Route path="/goal"       element={<GoalPlanner />} />
            <Route path="/saved"      element={<SavedScenarios />} />
          </Routes>
        </main>
        <footer className="text-center text-xs text-slate-400 py-4 border-t border-slate-200 bg-white">
          Nifty SIP Simulator &mdash; data from Yahoo Finance (^NSEI) &mdash; for educational use only
        </footer>
      </div>
    </BrowserRouter>
  );
}
