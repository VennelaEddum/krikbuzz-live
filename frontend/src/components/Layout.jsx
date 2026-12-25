import React from 'react';
import { NavLink } from 'react-router-dom';
import {
  Activity,
  Bot,
  Home,
  LogIn,
  LogOut,
  MessageSquare,
  Radio,
  Settings,
  Target,
  Trophy,
  User,
  Wifi,
  WifiOff,
} from 'lucide-react';
import { useAuth } from '../context/AuthContext';
import { useMatch } from '../context/MatchContext';
import { AuthModal } from './AuthModal';

const NAV_ITEMS = [
  { to: '/', label: 'Home', icon: Home },
  { to: '/live', label: 'Live Matches', icon: Radio },
  { to: '/predictions', label: 'Predictions', icon: Target },
  { to: '/leaderboard', label: 'Leaderboard', icon: Trophy },
  { to: '/fan-zone', label: 'Fan Zone', icon: MessageSquare },
  { to: '/ask-ai', label: 'Ask AI', icon: Bot },
  { to: '/profile', label: 'Profile', icon: User },
  { to: '/settings', label: 'Settings', icon: Settings },
];

const MOBILE_NAV = NAV_ITEMS.slice(0, 6);

export function Layout({ children }) {
  const { user, isAuthenticated, logout, openAuthModal } = useAuth();
  const { wsStatus, matchDetail } = useMatch();
  const isLive = matchDetail?.status === 'live';

  const statusMeta =
    wsStatus === 'live'
      ? { text: 'Stream Connected', color: 'text-[#00D084]', icon: Wifi }
      : wsStatus === 'reconnecting'
      ? { text: 'Reconnecting...', color: 'text-[#FACC15]', icon: Activity }
      : { text: 'Offline', color: 'text-gray-400', icon: WifiOff };
  const StatusIcon = statusMeta.icon;

  return (
    <div className="min-h-screen bg-[#0B1220] text-white flex">
      {/* Desktop Sidebar */}
      <aside className="hidden lg:flex lg:flex-col lg:w-64 lg:fixed lg:inset-y-0 bg-[#121C2D] border-r border-[#1F2F49] z-30">
        <div className="px-5 py-5 border-b border-[#1F2F49]">
          <div className="flex items-center gap-3">
            <div className="w-10 h-10 rounded-xl bg-gradient-to-br from-[#00D084] to-[#00A86B] flex items-center justify-center shadow-lg shadow-[#00D084]/20">
              <Radio className="w-5 h-5 text-[#0B1220]" />
            </div>
            <div>
              <h1 className="text-lg font-extrabold tracking-tight leading-none">
                Krikbuzz <span className="text-[#00D084]">Live</span>
              </h1>
              <p className="text-[11px] text-[#9CA3AF] mt-1">AI Match Centre</p>
            </div>
          </div>
        </div>

        <nav className="flex-1 px-3 py-4 space-y-1 overflow-y-auto">
          {NAV_ITEMS.map(({ to, label, icon: Icon }) => (
            <NavLink
              key={to}
              to={to}
              end={to === '/'}
              className={({ isActive }) =>
                `flex items-center gap-3 px-3.5 py-2.5 rounded-xl text-sm font-medium transition-all ${
                  isActive
                    ? 'bg-[#00D084]/15 text-[#00D084] border border-[#00D084]/30'
                    : 'text-[#9CA3AF] hover:text-white hover:bg-[#182438] border border-transparent'
                }`
              }
            >
              <Icon className="w-4 h-4 shrink-0" />
              <span>{label}</span>
              {label === 'Live Matches' && isLive && (
                <span className="ml-auto inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-[10px] font-bold bg-[#EF4444]/20 text-[#FCA5A5] border border-[#EF4444]/40">
                  <span className="w-1.5 h-1.5 rounded-full bg-[#EF4444] animate-pulse" />
                  LIVE
                </span>
              )}
            </NavLink>
          ))}
        </nav>

        <div className="p-4 border-t border-[#1F2F49] space-y-3">
          <div className="flex items-center gap-2 text-xs px-2">
            <StatusIcon className={`w-3.5 h-3.5 ${statusMeta.color}`} />
            <span className={statusMeta.color}>{statusMeta.text}</span>
          </div>
          {isAuthenticated ? (
            <div className="bg-[#182438] rounded-xl p-3 border border-[#24344F]">
              <div className="flex items-center justify-between gap-2">
                <div className="min-w-0">
                  <p className="text-sm font-semibold truncate">{user.name}</p>
                  <p className="text-[11px] text-[#9CA3AF] truncate capitalize">{user.role}</p>
                </div>
                <button
                  onClick={logout}
                  title="Sign out"
                  className="p-2 rounded-lg text-[#9CA3AF] hover:text-[#EF4444] hover:bg-[#0B1220]/60 transition"
                >
                  <LogOut className="w-4 h-4" />
                </button>
              </div>
            </div>
          ) : (
            <button
              onClick={() => openAuthModal('login')}
              className="w-full flex items-center justify-center gap-2 px-4 py-2.5 rounded-xl bg-[#00D084] hover:bg-[#00A86B] text-[#0B1220] font-semibold text-sm transition"
            >
              <LogIn className="w-4 h-4" />
              Sign In / Join
            </button>
          )}
        </div>
      </aside>

      {/* Main Content Area */}
      <div className="flex-1 lg:pl-64 flex flex-col min-w-0">
        {/* Top Bar */}
        <header className="sticky top-0 z-20 bg-[#0B1220]/90 backdrop-blur-md border-b border-[#1F2F49]">
          <div className="max-w-7xl mx-auto px-4 sm:px-6 h-16 flex items-center justify-between gap-4">
            <div className="flex items-center gap-3 min-w-0">
              <div className="lg:hidden flex items-center gap-2">
                <div className="w-8 h-8 rounded-lg bg-[#00D084] flex items-center justify-center">
                  <Radio className="w-4 h-4 text-[#0B1220]" />
                </div>
                <span className="font-extrabold text-base">
                  Krikbuzz <span className="text-[#00D084]">Live</span>
                </span>
              </div>
              {matchDetail && (
                <div className="hidden sm:flex items-center gap-2.5 bg-[#121C2D] border border-[#1F2F49] rounded-full px-3.5 py-1.5 text-xs">
                  <span className="inline-flex items-center gap-1.5 font-bold text-[#EF4444]">
                    <span className="w-2 h-2 rounded-full bg-[#EF4444] animate-pulse" />
                    LIVE
                  </span>
                  <span className="text-[#9CA3AF]">•</span>
                  <span className="font-semibold text-white">
                    {matchDetail.team_a_short} vs {matchDetail.team_b_short}
                  </span>
                  <span className="text-[#00D084] font-bold">
                    {matchDetail.total_runs}/{matchDetail.total_wickets} ({matchDetail.overs})
                  </span>
                </div>
              )}
            </div>

            <div className="flex items-center gap-3">
              <div className="sm:hidden inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full bg-[#EF4444]/15 border border-[#EF4444]/40 text-[#FCA5A5] text-[11px] font-bold">
                <span className="w-1.5 h-1.5 rounded-full bg-[#EF4444] animate-pulse" />
                LIVE
              </div>
              {isAuthenticated ? (
                <NavLink
                  to="/profile"
                  className="hidden sm:flex items-center gap-2 px-3 py-1.5 rounded-full bg-[#182438] border border-[#24344F] hover:border-[#00D084]/40 text-xs font-medium transition"
                >
                  <span className="w-6 h-6 rounded-full bg-[#00D084]/20 text-[#00D084] font-bold flex items-center justify-center">
                    {user.name.slice(0, 1).toUpperCase()}
                  </span>
                  <span>{user.name}</span>
                </NavLink>
              ) : (
                <button
                  onClick={() => openAuthModal('login')}
                  className="px-3.5 py-1.5 rounded-lg bg-[#00D084] hover:bg-[#00A86B] text-[#0B1220] text-xs font-bold transition"
                >
                  Sign In
                </button>
              )}
            </div>
          </div>
        </header>

        <main className="flex-1 max-w-7xl w-full mx-auto px-4 sm:px-6 py-6 pb-24 lg:pb-8">
          {children}
        </main>
      </div>

      {/* Mobile Bottom Navigation */}
      <nav className="lg:hidden fixed bottom-0 inset-x-0 bg-[#121C2D]/95 backdrop-blur-md border-t border-[#1F2F49] z-30">
        <div className="grid grid-cols-6 h-16">
          {MOBILE_NAV.map(({ to, label, icon: Icon }) => (
            <NavLink
              key={to}
              to={to}
              end={to === '/'}
              className={({ isActive }) =>
                `flex flex-col items-center justify-center gap-1 text-[10px] font-medium transition ${
                  isActive ? 'text-[#00D084]' : 'text-[#9CA3AF]'
                }`
              }
            >
              <Icon className="w-5 h-5" />
              <span className="truncate max-w-[58px]">{label === 'Live Matches' ? 'Live' : label}</span>
            </NavLink>
          ))}
        </div>
      </nav>

      <AuthModal />
    </div>
  );
}
