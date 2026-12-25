import React, { useEffect, useRef, useState } from 'react';
import { Link, NavLink, useNavigate } from 'react-router-dom';
import {
  Activity,
  BarChart2,
  Bell,
  Bot,
  ChevronDown,
  ClipboardList,
  GitCompare,
  Home,
  LogIn,
  LogOut,
  MessageSquare,
  Play,
  Radio,
  Search,
  Settings,
  Shield,
  Target,
  Trophy,
  User,
  Wifi,
  WifiOff,
  X,
} from 'lucide-react';
import { useAuth } from '../context/AuthContext';
import { useMatch } from '../context/MatchContext';
import { matchApi } from '../api/client';
import { AuthModal } from './AuthModal';

const PRIMARY_NAV = [
  { to: '/', label: 'Home', end: true },
  { to: '/scorecard', label: 'Cricket' },
  { to: '/live', label: 'Live', liveDot: true },
  { to: '/predictions', label: 'Matches' },
  { to: '/fantasy', label: 'Fantasy' },
];

const MORE_MENU = [
  { to: '/analytics', label: 'Analytics', desc: 'Charts & worm progression', icon: BarChart2 },
  { to: '/compare', label: 'Player Comparison', desc: 'Head-to-head stats', icon: GitCompare },
  { to: '/leaderboard', label: 'Leaderboard', desc: 'Top match predictors', icon: Trophy },
  { to: '/fan-zone', label: 'Fan Zone', desc: 'Live chat & fan polls', icon: MessageSquare },
  { to: '/ask-ai', label: 'Ask the Match AI', desc: 'Voice & Telugu assistant', icon: Bot },
  { to: '/scorecard', label: 'Full Scorecard', desc: 'Batting, bowling & extras', icon: ClipboardList },
  { to: '/settings', label: 'Settings', desc: 'Stream & AI status', icon: Settings },
];

const MOBILE_NAV = [
  { to: '/', label: 'Home', icon: Home },
  { to: '/live', label: 'Live', icon: Radio },
  { to: '/scorecard', label: 'Scorecard', icon: ClipboardList },
  { to: '/fantasy', label: 'Fantasy', icon: Shield },
  { to: '/ask-ai', label: 'Ask AI', icon: Bot },
];

export function Layout({ children }) {
  const { user, isAuthenticated, logout, openAuthModal } = useAuth();
  const { matchId, matches, setMatchId, matchDetail, wsStatus, unreadCount, toasts, dismissToast } = useMatch();
  const navigate = useNavigate();

  const [moreOpen, setMoreOpen] = useState(false);
  const [searchOpen, setSearchOpen] = useState(false);
  const [query, setQuery] = useState('');
  const [players, setPlayers] = useState([]);
  const [profileOpen, setProfileOpen] = useState(false);
  const moreRef = useRef(null);
  const profileRef = useRef(null);

  const isLive = matchDetail?.status === 'live';

  useEffect(() => {
    const onDocClick = (e) => {
      if (moreRef.current && !moreRef.current.contains(e.target)) setMoreOpen(false);
      if (profileRef.current && !profileRef.current.contains(e.target)) setProfileOpen(false);
    };
    document.addEventListener('mousedown', onDocClick);
    return () => document.removeEventListener('mousedown', onDocClick);
  }, []);

  useEffect(() => {
    if (!searchOpen || players.length) return;
    matchApi
      .players(matchId)
      .then((d) => setPlayers(d.players || []))
      .catch(() => {});
  }, [searchOpen, matchId, players.length]);

  const statusMeta =
    wsStatus === 'live'
      ? { text: 'Live', color: 'text-[#60A5FA]', icon: Wifi }
      : wsStatus === 'reconnecting'
      ? { text: 'Syncing', color: 'text-[#FACC15]', icon: Activity }
      : { text: 'Offline', color: 'text-[#A8B5CC]', icon: WifiOff };
  const StatusIcon = statusMeta.icon;

  const q = query.trim().toLowerCase();
  const matchedMatches = q
    ? matches.filter(
        (m) =>
          m.team_a.toLowerCase().includes(q) ||
          m.team_b.toLowerCase().includes(q) ||
          m.venue.toLowerCase().includes(q)
      )
    : matches;
  const matchedPlayers = q
    ? players.filter((p) => p.name.toLowerCase().includes(q) || p.team.toLowerCase().includes(q)).slice(0, 8)
    : [];

  return (
    <div className="min-h-screen bg-[#050914] text-white flex flex-col">
      {/* Premium Horizontal OTT Top Navigation */}
      <header className="sticky top-0 z-40 bg-[#0B1428]/92 backdrop-blur-md border-b border-[#263754]/80">
        <div className="max-w-[1440px] mx-auto px-4 sm:px-6 lg:px-8 h-16 flex items-center justify-between gap-4">
          {/* Left: Brand + Horizontal Links */}
          <div className="flex items-center gap-6 lg:gap-8 min-w-0">
            <NavLink to="/" className="flex items-center gap-2.5 shrink-0 group">
              <div className="w-9 h-9 rounded-xl bg-gradient-to-br from-[#1769FF] to-[#0D47C9] flex items-center justify-center shadow-lg shadow-[#1769FF]/30 group-hover:scale-105 transition-transform">
                <Play className="w-4 h-4 text-white fill-white ml-0.5" />
              </div>
              <div className="leading-none">
                <span className="font-display font-extrabold text-2xl tracking-wide text-white">
                  KRIK<span className="text-[#60A5FA]">BUZZ</span>
                </span>
                <span className="hidden sm:block text-[9px] font-bold tracking-[0.22em] text-[#A8B5CC] uppercase -mt-0.5">
                  Live Sports
                </span>
              </div>
            </NavLink>

            <nav className="hidden md:flex items-center gap-1" aria-label="Main navigation">
              {PRIMARY_NAV.map(({ to, label, end, liveDot }) => (
                <NavLink
                  key={to}
                  to={to}
                  end={end}
                  className={({ isActive }) =>
                    `px-3.5 py-2 rounded-lg text-[13px] font-semibold transition flex items-center gap-1.5 ${
                      isActive ? 'text-white bg-[#17294A]' : 'text-[#A8B5CC] hover:text-white hover:bg-[#101D35]'
                    }`
                  }
                >
                  {liveDot && isLive && (
                    <span className="w-1.5 h-1.5 rounded-full bg-[#EF4444] animate-live-ring" />
                  )}
                  {label}
                </NavLink>
              ))}

              {/* More Dropdown */}
              <div className="relative" ref={moreRef}>
                <button
                  onClick={() => setMoreOpen((v) => !v)}
                  className="px-3.5 py-2 rounded-lg text-[13px] font-semibold text-[#A8B5CC] hover:text-white hover:bg-[#101D35] transition flex items-center gap-1"
                  aria-expanded={moreOpen}
                >
                  More <ChevronDown className={`w-3.5 h-3.5 transition-transform ${moreOpen ? 'rotate-180' : ''}`} />
                </button>
                {moreOpen && (
                  <div className="absolute left-0 mt-2 w-72 rounded-2xl bg-[#0B1428] border border-[#263754] shadow-2xl shadow-black/80 p-2 z-50">
                    {MORE_MENU.map(({ to, label, desc, icon: Icon }) => (
                      <Link
                        key={to}
                        to={to}
                        onClick={() => setMoreOpen(false)}
                        className="flex items-start gap-3 px-3 py-2.5 rounded-xl hover:bg-[#17294A] transition"
                      >
                        <div className="w-8 h-8 rounded-lg bg-[#101D35] border border-[#263754] flex items-center justify-center text-[#60A5FA] shrink-0">
                          <Icon className="w-4 h-4" />
                        </div>
                        <div className="min-w-0">
                          <p className="text-xs font-bold text-white">{label}</p>
                          <p className="text-[11px] text-[#A8B5CC]">{desc}</p>
                        </div>
                      </Link>
                    ))}
                  </div>
                )}
              </div>
            </nav>
          </div>

          {/* Right: Stream Status + Search + Notifications + Profile */}
          <div className="flex items-center gap-2 sm:gap-3 shrink-0">
            <span className={`hidden xl:inline-flex items-center gap-1.5 text-[11px] font-semibold px-2.5 py-1 rounded-full bg-[#101D35] border border-[#263754] ${statusMeta.color}`}>
              <StatusIcon className="w-3 h-3" />
              {statusMeta.text}
            </span>

            <button
              onClick={() => setSearchOpen(true)}
              aria-label="Search matches and players"
              className="p-2 rounded-full text-[#A8B5CC] hover:text-white hover:bg-[#17294A] transition"
            >
              <Search className="w-5 h-5" />
            </button>

            <NavLink
              to="/notifications"
              aria-label="Notifications"
              className="relative p-2 rounded-full text-[#A8B5CC] hover:text-white hover:bg-[#17294A] transition"
            >
              <Bell className="w-5 h-5" />
              {unreadCount > 0 && (
                <span className="absolute top-0.5 right-0.5 min-w-[16px] h-4 px-1 rounded-full bg-[#EF4444] text-white text-[9px] font-extrabold flex items-center justify-center">
                  {unreadCount > 9 ? '9+' : unreadCount}
                </span>
              )}
            </NavLink>

            {isAuthenticated ? (
              <div className="relative" ref={profileRef}>
                <button
                  onClick={() => setProfileOpen((v) => !v)}
                  className="flex items-center gap-2 pl-1 pr-2.5 py-1 rounded-full bg-[#101D35] border border-[#263754] hover:border-[#60A5FA]/50 transition"
                >
                  <span className="w-7 h-7 rounded-full bg-gradient-to-br from-[#1769FF] to-[#3B82F6] text-white text-xs font-extrabold flex items-center justify-center">
                    {user.name.slice(0, 1).toUpperCase()}
                  </span>
                  <span className="hidden sm:inline text-xs font-semibold max-w-[90px] truncate">{user.name}</span>
                </button>
                {profileOpen && (
                  <div className="absolute right-0 mt-2 w-52 rounded-2xl bg-[#0B1428] border border-[#263754] shadow-2xl shadow-black/80 p-2 z-50">
                    <div className="px-3 py-2 border-b border-[#263754] mb-1">
                      <p className="text-xs font-bold text-white truncate">{user.name}</p>
                      <p className="text-[10px] text-[#60A5FA] uppercase font-semibold">{user.role}</p>
                    </div>
                    <Link to="/profile" onClick={() => setProfileOpen(false)} className="flex items-center gap-2 px-3 py-2 rounded-lg text-xs text-[#A8B5CC] hover:text-white hover:bg-[#17294A]">
                      <User className="w-3.5 h-3.5" /> Profile
                    </Link>
                    <Link to="/settings" onClick={() => setProfileOpen(false)} className="flex items-center gap-2 px-3 py-2 rounded-lg text-xs text-[#A8B5CC] hover:text-white hover:bg-[#17294A]">
                      <Settings className="w-3.5 h-3.5" /> Settings
                    </Link>
                    <button
                      onClick={() => {
                        setProfileOpen(false);
                        logout();
                      }}
                      className="w-full flex items-center gap-2 px-3 py-2 rounded-lg text-xs text-[#F43F5E] hover:bg-[#F43F5E]/10"
                    >
                      <LogOut className="w-3.5 h-3.5" /> Sign Out
                    </button>
                  </div>
                )}
              </div>
            ) : (
              <button
                onClick={() => openAuthModal('login')}
                className="inline-flex items-center gap-1.5 px-4 py-2 rounded-lg bg-[#1769FF] hover:bg-[#3B82F6] text-white text-xs font-bold transition shadow-md shadow-[#1769FF]/25"
              >
                <LogIn className="w-3.5 h-3.5" />
                <span>Sign In</span>
              </button>
            )}
          </div>
        </div>
      </header>

      {/* Main Content */}
      <main className="flex-1 w-full pb-24 md:pb-12">{children}</main>

      {/* Subtle OTT Footer */}
      <footer className="hidden md:block border-t border-[#263754]/60 bg-[#080F20]">
        <div className="max-w-[1440px] mx-auto px-6 lg:px-8 py-6 flex flex-wrap items-center justify-between gap-4 text-xs text-[#A8B5CC]">
          <p className="font-semibold">
            <span className="text-white font-display tracking-wide text-sm">KRIKBUZZ LIVE</span> · AI-Powered Real-Time Cricket Streaming &amp; Match Centre
          </p>
          <div className="flex items-center gap-5">
            <Link to="/live" className="hover:text-white transition">Live</Link>
            <Link to="/analytics" className="hover:text-white transition">Analytics</Link>
            <Link to="/fantasy" className="hover:text-white transition">Fantasy</Link>
            <Link to="/predictions" className="hover:text-white transition">Predictions</Link>
            <Link to="/ask-ai" className="hover:text-white transition">Ask AI</Link>
          </div>
        </div>
      </footer>

      {/* Search Overlay Modal */}
      {searchOpen && (
        <div className="fixed inset-0 z-50 bg-black/75 backdrop-blur-sm flex items-start justify-center pt-20 p-4">
          <div className="w-full max-w-xl rounded-2xl bg-[#0B1428] border border-[#263754] shadow-2xl overflow-hidden">
            <div className="flex items-center gap-3 px-4 py-3 border-b border-[#263754]">
              <Search className="w-5 h-5 text-[#60A5FA]" />
              <input
                type="text"
                autoFocus
                value={query}
                onChange={(e) => setQuery(e.target.value)}
                placeholder="Search matches, teams, venues, or players..."
                className="flex-1 bg-transparent text-sm text-white placeholder-[#A8B5CC] focus:outline-none"
              />
              <button onClick={() => setSearchOpen(false)} aria-label="Close search" className="p-1 text-[#A8B5CC] hover:text-white">
                <X className="w-5 h-5" />
              </button>
            </div>
            <div className="p-4 max-h-[60vh] overflow-y-auto space-y-4">
              <div>
                <p className="text-[10px] font-bold uppercase tracking-wider text-[#A8B5CC] mb-2">Matches</p>
                {matchedMatches.length === 0 ? (
                  <p className="text-xs text-[#A8B5CC]">No matches found.</p>
                ) : (
                  <div className="space-y-1.5">
                    {matchedMatches.map((m) => (
                      <button
                        key={m.id}
                        onClick={() => {
                          setMatchId(m.id);
                          setSearchOpen(false);
                          navigate('/live');
                        }}
                        className="w-full text-left px-3 py-2.5 rounded-xl bg-[#101D35] hover:bg-[#17294A] flex items-center justify-between text-xs transition"
                      >
                        <span className="font-bold text-white">{m.team_a} vs {m.team_b}</span>
                        <span className="text-[#60A5FA] font-semibold">{m.total_runs}/{m.total_wickets} ({m.overs})</span>
                      </button>
                    ))}
                  </div>
                )}
              </div>

              {matchedPlayers.length > 0 && (
                <div>
                  <p className="text-[10px] font-bold uppercase tracking-wider text-[#A8B5CC] mb-2">Players</p>
                  <div className="grid grid-cols-2 gap-1.5">
                    {matchedPlayers.map((p) => (
                      <button
                        key={p.id}
                        onClick={() => {
                          setSearchOpen(false);
                          navigate('/compare');
                        }}
                        className="text-left px-3 py-2 rounded-xl bg-[#101D35] hover:bg-[#17294A] text-xs transition"
                      >
                        <p className="font-semibold text-white truncate">{p.name}</p>
                        <p className="text-[10px] text-[#A8B5CC] truncate">{p.team}</p>
                      </button>
                    ))}
                  </div>
                </div>
              )}
            </div>
          </div>
        </div>
      )}

      {/* Toast Notifications */}
      <div className="fixed bottom-20 md:bottom-5 right-4 z-50 space-y-2 max-w-sm w-full pointer-events-none" role="status" aria-live="polite">
        {toasts.map((t) => (
          <div
            key={t.id}
            className={`pointer-events-auto bg-[#101D35] rounded-xl p-3.5 shadow-2xl shadow-black/80 flex items-start gap-3 animate-ball-in border ${
              t.category === 'wicket' ? 'border-[#EF4444]/70' : 'border-[#3B82F6]/70'
            }`}
          >
            <Bell className={`w-4 h-4 shrink-0 mt-0.5 ${t.category === 'wicket' ? 'text-[#EF4444]' : 'text-[#60A5FA]'}`} />
            <div className="min-w-0 flex-1">
              <p className="text-xs font-bold text-white">{t.title}</p>
              <p className="text-[11px] text-[#A8B5CC] mt-0.5">{t.message}</p>
            </div>
            <button onClick={() => dismissToast(t.id)} aria-label="Dismiss notification" className="text-[#A8B5CC] hover:text-white">
              <X className="w-3.5 h-3.5" />
            </button>
          </div>
        ))}
      </div>

      {/* Mobile Bottom Navigation */}
      <nav className="md:hidden fixed bottom-0 inset-x-0 bg-[#0B1428]/96 backdrop-blur-md border-t border-[#263754] z-30" aria-label="Mobile navigation">
        <div className="grid grid-cols-5 h-16">
          {MOBILE_NAV.map(({ to, label, icon: Icon }) => (
            <NavLink
              key={to}
              to={to}
              end={to === '/'}
              className={({ isActive }) =>
                `flex flex-col items-center justify-center gap-1 text-[10px] font-semibold transition ${
                  isActive ? 'text-[#60A5FA]' : 'text-[#A8B5CC]'
                }`
              }
            >
              <Icon className="w-5 h-5" />
              <span>{label}</span>
            </NavLink>
          ))}
        </div>
      </nav>

      <AuthModal />
    </div>
  );
}
