import React, { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { Flame, Loader2, MapPin, Play, ShieldAlert, TrendingUp } from 'lucide-react';
import { getApiError, matchApi } from '../api/client';
import { useAuth } from '../context/AuthContext';
import { useMatch } from '../context/MatchContext';
import { TeamBadge } from '../components/TeamBadge';
import { BattingBowlingTables } from '../components/BattingBowlingTables';
import { BallByBallFeed } from '../components/BallByBallFeed';
import { ChatRoom } from '../components/ChatRoom';
import { WinProbabilityCard } from '../components/WinProbabilityCard';
import { MatchSummaryPanel } from '../components/MatchSummaryPanel';
import { RunsPerOverChart, ScoreProgressionChart } from '../components/Charts';
import { StadiumBackdrop } from '../components/StadiumBackdrop';
import { BallChip, LoadingState, deliveryBadgeText } from '../components/LoadingState';

const TABS = [
  { id: 'overview', label: 'OVERVIEW' },
  { id: 'scorecard', label: 'SCORECARD' },
  { id: 'commentary', label: 'COMMENTARY' },
  { id: 'analytics', label: 'ANALYTICS' },
  { id: 'players', label: 'PLAYERS' },
];

export function LiveMatchPage() {
  const { isAdmin } = useAuth();
  const {
    matchId,
    matches,
    setMatchId,
    matchDetail,
    balls,
    recentBalls,
    winProb,
    analyticsTick,
    loading,
    error,
    wsStatus,
  } = useMatch();

  const [activeTab, setActiveTab] = useState('overview');
  const [analytics, setAnalytics] = useState(null);
  const [players, setPlayers] = useState([]);
  const [simulating, setSimulating] = useState(false);
  const [simNotice, setSimNotice] = useState('');
  const [scoreFlash, setScoreFlash] = useState('');

  const latestBallSeq = recentBalls[0]?.seq ?? 0;

  useEffect(() => {
    const lb = recentBalls[0];
    if (!lb) return;
    if (lb.wicket) {
      setScoreFlash('animate-wicket-flash');
    } else if (Number(lb.runs) === 6) {
      setScoreFlash('animate-boundary-glow ring-1 ring-[#3B82F6]/60');
    } else if (Number(lb.runs) === 4) {
      setScoreFlash('animate-boundary-glow');
    } else {
      setScoreFlash('');
    }
    const timer = setTimeout(() => setScoreFlash(''), 1100);
    return () => clearTimeout(timer);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [latestBallSeq]);

  useEffect(() => {
    matchApi.analytics(matchId).then(setAnalytics).catch(() => {});
  }, [matchId, analyticsTick]);

  useEffect(() => {
    matchApi.players(matchId).then((d) => setPlayers(d.players || [])).catch(() => {});
  }, [matchId]);

  const handleAdminSimulate = async () => {
    setSimulating(true);
    setSimNotice('');
    try {
      const res = await matchApi.simulate(matchId, { count: 1 });
      setSimNotice(`Simulated ball #${res.latest_ball?.seq} (${res.latest_ball?.over}.${res.latest_ball?.ball}).`);
    } catch (err) {
      setSimNotice(getApiError(err, 'Simulation failed.'));
    } finally {
      setSimulating(false);
    }
  };

  if (loading && !matchDetail) return <LoadingState label="Opening live match stream..." />;

  const isBattingA = matchDetail?.batting_team === matchDetail?.team_a;
  const inn1 = matchDetail?.innings_summaries?.[0];
  const latestBall = recentBalls[0];
  const recentOvers = (analytics?.runs_per_over || []).slice(-6).reverse();
  const partnerships = analytics?.partnerships || [];
  const wickets = analytics?.wickets_timeline || [];
  const extras = matchDetail?.extras_breakdown || { wides: 0, no_balls: 0, byes: 0, leg_byes: 0 };

  return (
    <div className="space-y-6">
      {/* PREMIUM STADIUM HERO SCOREBOARD */}
      <section className={`ott-hero-backdrop relative w-full border-b border-[#263754] transition-all ${scoreFlash}`}>
        <StadiumBackdrop />
        <div className="ott-hero-overlay absolute inset-0" />

        <div className="relative z-10 max-w-[1440px] mx-auto px-4 sm:px-6 lg:px-8 pt-6 pb-7 space-y-6">
          {/* Top Bar */}
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div className="flex items-center gap-2.5 flex-wrap">
              <span className="inline-flex items-center gap-1.5 px-3 py-1 rounded-md bg-[#EF4444] text-white text-[11px] font-extrabold tracking-widest uppercase">
                <span className="w-2 h-2 rounded-full bg-white animate-live-ring" />
                {matchDetail?.status === 'live' ? 'LIVE NOW' : 'FINAL'}
              </span>
              {matchDetail && (
                <span
                  className={`px-2.5 py-1 rounded-md text-[10px] font-extrabold uppercase tracking-wider border ${
                    matchDetail.is_demo_data !== false
                      ? 'bg-[#FACC15]/10 text-[#FDE047] border-[#FACC15]/30'
                      : matchDetail.sync_status === 'delayed' || matchDetail.sync_status === 'stale' || matchDetail.sync_status === 'rate_limited'
                      ? 'bg-[#F59E0B]/15 text-[#FCD34D] border-[#F59E0B]/40'
                      : 'bg-[#10B981]/15 text-[#6EE7B7] border-[#10B981]/40'
                  }`}
                >
                  {matchDetail.source_label || (matchDetail.is_demo_data !== false ? 'DEMO SIMULATOR' : 'PROVIDER DATA')}
                </span>
              )}
              <span className="text-xs font-semibold text-[#A8B5CC]">
                Krikbuzz T20 · Innings {matchDetail?.current_innings} · Stream {wsStatus}
              </span>
              <span className="hidden sm:inline-flex items-center gap-1 text-xs text-[#A8B5CC]">
                <MapPin className="w-3.5 h-3.5 text-[#60A5FA]" /> {matchDetail?.venue}
              </span>
            </div>

            <div className="flex items-center gap-2">
              {matches.length > 1 && (
                <select
                  value={matchId}
                  onChange={(e) => setMatchId(e.target.value)}
                  className="px-3 py-1.5 rounded-lg bg-[#0B1428] border border-[#263754] text-xs font-semibold"
                >
                  {matches.map((m) => (
                    <option key={m.id} value={m.id}>
                      {m.team_a_short} vs {m.team_b_short} ({m.id})
                    </option>
                  ))}
                </select>
              )}
              {isAdmin && matchDetail?.is_demo_data !== false && (
                <button
                  onClick={handleAdminSimulate}
                  disabled={simulating}
                  className="inline-flex items-center gap-1.5 px-3.5 py-1.5 rounded-lg bg-[#FACC15] text-[#050914] text-xs font-extrabold uppercase tracking-wide transition disabled:opacity-60"
                >
                  {simulating ? <Loader2 className="w-3.5 h-3.5 animate-spin" /> : <Play className="w-3.5 h-3.5" />}
                  Simulate Ball
                </button>
              )}
            </div>
          </div>

          {matchDetail && (
            <div className="grid grid-cols-1 lg:grid-cols-12 gap-6 items-center">
              {/* Left: Teams & Giant Score */}
              <div className="lg:col-span-7 space-y-4">
                <div className="flex items-center justify-between gap-4">
                  <div className="flex items-center gap-3.5 min-w-0">
                    <TeamBadge short={isBattingA ? matchDetail.team_a_short : matchDetail.team_b_short} active size="lg" />
                    <div className="min-w-0">
                      <p className="text-[11px] font-bold uppercase tracking-widest text-[#60A5FA]">Batting Now</p>
                      <h1 className="font-display font-extrabold text-2xl sm:text-4xl text-white tracking-wide truncate">
                        {isBattingA ? matchDetail.team_a : matchDetail.team_b}
                      </h1>
                    </div>
                  </div>
                  <div className="text-right shrink-0">
                    <p
                      key={`${matchDetail.total_runs}-${matchDetail.total_wickets}`}
                      className="font-display font-extrabold text-5xl sm:text-7xl tabular-score leading-none text-white animate-score-pop"
                    >
                      {matchDetail.total_runs}
                      <span className="text-[#60A5FA]">/{matchDetail.total_wickets}</span>
                    </p>
                    <p className="text-xs sm:text-sm font-semibold text-[#A8B5CC] mt-1 tabular-score">
                      Overs {matchDetail.overs} / {matchDetail.overs_limit}.0
                    </p>
                  </div>
                </div>

                <div className="flex items-center justify-between text-sm text-[#A8B5CC] pt-3 border-t border-[#263754]/80">
                  <div className="flex items-center gap-2.5">
                    <TeamBadge short={isBattingA ? matchDetail.team_b_short : matchDetail.team_a_short} size="sm" />
                    <span className="font-semibold text-gray-200">
                      {isBattingA ? matchDetail.team_b : matchDetail.team_a}
                    </span>
                  </div>
                  <span className="font-semibold">
                    {!isBattingA && inn1
                      ? `${inn1.total_runs}/${inn1.total_wickets} (${inn1.overs})`
                      : 'Bowling'}
                  </span>
                </div>
              </div>

              {/* Right: Key Match Metrics */}
              <div className="lg:col-span-5 grid grid-cols-2 sm:grid-cols-4 lg:grid-cols-2 gap-3">
                <div className="rounded-xl bg-[#0B1428]/85 border border-[#263754] px-4 py-3">
                  <p className="text-[10px] font-bold uppercase tracking-wider text-[#A8B5CC] flex items-center gap-1">
                    <TrendingUp className="w-3 h-3 text-[#60A5FA]" /> Current RR
                  </p>
                  <p className="font-display font-extrabold text-3xl text-[#60A5FA] tabular-score">
                    {Number(matchDetail.run_rate || 0).toFixed(2)}
                  </p>
                </div>
                <div className="rounded-xl bg-[#0B1428]/85 border border-[#263754] px-4 py-3">
                  <p className="text-[10px] font-bold uppercase tracking-wider text-[#A8B5CC]">Required RR</p>
                  <p className="font-display font-extrabold text-3xl text-[#FACC15] tabular-score">
                    {matchDetail.required_run_rate != null ? Number(matchDetail.required_run_rate).toFixed(2) : '—'}
                  </p>
                </div>
                <div className="rounded-xl bg-[#0B1428]/85 border border-[#263754] px-4 py-3">
                  <p className="text-[10px] font-bold uppercase tracking-wider text-[#A8B5CC]">Target</p>
                  <p className="font-display font-extrabold text-3xl text-white tabular-score">
                    {matchDetail.target != null ? matchDetail.target : '—'}
                  </p>
                </div>
                <div className="rounded-xl bg-[#0B1428]/85 border border-[#263754] px-4 py-3">
                  <p className="text-[10px] font-bold uppercase tracking-wider text-[#A8B5CC]">Boundaries</p>
                  <p className="font-display font-extrabold text-3xl text-white tabular-score">
                    {matchDetail.total_fours ?? 0}<span className="text-sm text-[#A8B5CC]">×4 </span>
                    {matchDetail.total_sixes ?? 0}<span className="text-sm text-[#A8B5CC]">×6</span>
                  </p>
                </div>
              </div>
            </div>
          )}

          {/* Last Ball Ticker or Honest Scorecard-Only / Delayed Notice */}
          {latestBall ? (
            <div className="flex flex-wrap items-center gap-3 pt-1">
              <div className="flex items-center gap-1.5">
                {recentBalls.slice(0, 8).map((b) => (
                  <BallChip key={b.seq} ball={b} size="sm" />
                ))}
              </div>
              <span className="text-xs text-[#D6E1F3] truncate max-w-xl">
                <strong className={latestBall.wicket ? 'text-[#EF4444]' : 'text-[#60A5FA]'}>
                  {deliveryBadgeText(latestBall)}
                </strong>{' '}
                — {latestBall.commentary}
              </span>
            </div>
          ) : matchDetail?.is_demo_data === false && matchDetail?.has_ball_by_ball === false ? (
            <div className="text-xs text-[#FCD34D] bg-[#F59E0B]/10 border border-[#F59E0B]/30 rounded-lg px-3.5 py-2 inline-flex items-center gap-2">
              <ShieldAlert className="w-4 h-4 shrink-0" />
              <span>
                Scorecard-only provider feed — no fake ball-by-ball deliveries are generated.
                {matchDetail.data_delay_note ? ` ${matchDetail.data_delay_note}` : ''}
              </span>
            </div>
          ) : null}
          {matchDetail?.is_demo_data === false && matchDetail?.data_delay_note && latestBall && (
            <div className="text-xs text-[#FCD34D] bg-[#F59E0B]/10 border border-[#F59E0B]/30 rounded-lg px-3.5 py-2 inline-flex items-center gap-2">
              <ShieldAlert className="w-4 h-4 shrink-0" />
              <span>{matchDetail.data_delay_note}</span>
            </div>
          )}
        </div>

        {/* UNDERLINED OTT NAVIGATION TABS */}
        <div className="relative z-10 border-t border-[#263754]/80 bg-[#080F20]/85">
          <div className="max-w-[1440px] mx-auto px-4 sm:px-6 lg:px-8 flex items-center gap-1 sm:gap-2 overflow-x-auto">
            {TABS.map((tab) => {
              const active = activeTab === tab.id;
              return (
                <button
                  key={tab.id}
                  onClick={() => setActiveTab(tab.id)}
                  className={`px-4 py-3.5 text-xs sm:text-[13px] font-extrabold tracking-widest uppercase border-b-2 transition whitespace-nowrap ${
                    active
                      ? 'border-[#1769FF] text-white'
                      : 'border-transparent text-[#A8B5CC] hover:text-white'
                  }`}
                >
                  {tab.label}
                </button>
              );
            })}
          </div>
        </div>
      </section>

      {/* TAB CONTENT AREA */}
      <div className="max-w-[1440px] mx-auto px-4 sm:px-6 lg:px-8 space-y-6">
        {simNotice && (
          <div className="px-4 py-2 rounded-xl bg-[#101D35] border border-[#263754] text-xs text-[#60A5FA] flex items-center gap-2">
            <ShieldAlert className="w-4 h-4" /> {simNotice}
          </div>
        )}
        {error && (
          <div className="px-4 py-3 rounded-xl bg-[#EF4444]/15 border border-[#EF4444]/40 text-sm text-[#FCA5A5]">
            {error}
          </div>
        )}

        {/* TAB: OVERVIEW */}
        {activeTab === 'overview' && (
          <div className="grid grid-cols-1 xl:grid-cols-12 gap-6">
            <div className="xl:col-span-8 space-y-6">
              {/* Active Batters & Bowler */}
              <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
                {matchDetail?.striker && (
                  <div className="ott-card rounded-2xl p-4 border-l-4 border-l-[#1769FF]">
                    <p className="text-[10px] font-bold uppercase tracking-wider text-[#60A5FA]">On Strike *</p>
                    <p className="text-base font-bold text-white mt-0.5 truncate">{matchDetail.striker.name}</p>
                    <p className="font-display font-extrabold text-3xl text-white tabular-score mt-1">
                      {matchDetail.striker.runs} <span className="font-sans text-xs font-normal text-[#A8B5CC]">({matchDetail.striker.balls}b · SR {matchDetail.striker.strike_rate})</span>
                    </p>
                  </div>
                )}
                {matchDetail?.non_striker && (
                  <div className="ott-card rounded-2xl p-4">
                    <p className="text-[10px] font-bold uppercase tracking-wider text-[#A8B5CC]">Non-Striker</p>
                    <p className="text-base font-bold text-white mt-0.5 truncate">{matchDetail.non_striker.name}</p>
                    <p className="font-display font-extrabold text-3xl text-[#A8B5CC] tabular-score mt-1">
                      {matchDetail.non_striker.runs} <span className="font-sans text-xs font-normal">({matchDetail.non_striker.balls}b)</span>
                    </p>
                  </div>
                )}
                {matchDetail?.current_bowler && (
                  <div className="ott-card rounded-2xl p-4 border-l-4 border-l-[#3B82F6]">
                    <p className="text-[10px] font-bold uppercase tracking-wider text-[#60A5FA]">Current Bowler</p>
                    <p className="text-base font-bold text-white mt-0.5 truncate">{matchDetail.current_bowler.name}</p>
                    <p className="font-display font-extrabold text-3xl text-[#60A5FA] tabular-score mt-1">
                      {matchDetail.current_bowler.wickets}-{matchDetail.current_bowler.runs} <span className="font-sans text-xs font-normal text-[#A8B5CC]">({matchDetail.current_bowler.overs} ov)</span>
                    </p>
                  </div>
                )}
              </div>

              <WinProbabilityCard winProb={winProb} />

              {/* Recent Overs */}
              <div className="ott-card rounded-2xl p-5 space-y-3">
                <h3 className="text-xs font-extrabold uppercase tracking-wider text-white">Recent Overs</h3>
                <div className="grid grid-cols-3 sm:grid-cols-6 gap-2.5">
                  {recentOvers.length === 0 ? (
                    <p className="text-xs text-[#A8B5CC] col-span-full">Waiting for first over...</p>
                  ) : (
                    recentOvers.map((ov) => (
                      <div key={`${ov.innings}-${ov.over}`} className="bg-[#080F20] border border-[#263754] rounded-xl p-3 text-center">
                        <p className="text-[10px] text-[#A8B5CC] font-semibold">Ov {ov.over}</p>
                        <p className="font-display font-extrabold text-2xl text-white tabular-score">
                          {ov.runs}
                          {ov.wickets > 0 && <span className="text-[#EF4444] text-sm ml-1">{ov.wickets}W</span>}
                        </p>
                      </div>
                    ))
                  )}
                </div>
              </div>

              <MatchSummaryPanel />
              <BallByBallFeed balls={balls} maxItems={25} />
            </div>

            <div className="xl:col-span-4 space-y-6">
              <ChatRoom />
              <div className="ott-card rounded-2xl p-5 space-y-3">
                <h3 className="text-xs font-extrabold uppercase tracking-wider text-white flex items-center gap-1.5">
                  <Flame className="w-4 h-4 text-[#FACC15]" /> Current Partnerships
                </h3>
                {partnerships.length === 0 ? (
                  <p className="text-xs text-[#A8B5CC]">No partnerships recorded yet.</p>
                ) : (
                  partnerships.slice(-4).reverse().map((p, idx) => (
                    <div key={idx} className="flex items-center justify-between px-3 py-2 rounded-xl bg-[#080F20] border border-[#263754] text-xs">
                      <span className="font-semibold text-white truncate pr-2">
                        {p.batters.join(' & ')}{p.active ? ' *' : ''}
                      </span>
                      <span className="font-display font-extrabold text-lg text-[#60A5FA] tabular-score shrink-0">
                        {p.runs} ({p.balls}b)
                      </span>
                    </div>
                  ))
                )}
              </div>
            </div>
          </div>
        )}

        {/* TAB: SCORECARD */}
        {activeTab === 'scorecard' && (
          <div className="space-y-6">
            <div className="ott-card rounded-2xl px-5 py-3.5 flex flex-wrap items-center justify-between gap-3 text-xs">
              <span className="font-bold uppercase tracking-wider text-[#A8B5CC]">Extras</span>
              <div className="flex flex-wrap gap-2">
                {[['Total', matchDetail?.extras_total ?? 0], ['Wd', extras.wides ?? 0], ['Nb', extras.no_balls ?? 0], ['B', extras.byes ?? 0], ['Lb', extras.leg_byes ?? 0]].map(([l, v]) => (
                  <span key={l} className="px-3 py-1 rounded-full bg-[#080F20] border border-[#263754] font-semibold">
                    {l}: <strong className="text-[#60A5FA] tabular-score">{v}</strong>
                  </span>
                ))}
              </div>
            </div>
            <BattingBowlingTables match={matchDetail} />
            <div className="ott-card rounded-2xl p-5 space-y-3">
              <h3 className="text-xs font-extrabold uppercase tracking-wider text-[#EF4444]">Fall of Wickets</h3>
              {wickets.length === 0 ? (
                <p className="text-xs text-[#A8B5CC]">No wickets fallen yet.</p>
              ) : (
                <div className="flex flex-wrap gap-2.5">
                  {wickets.map((w) => (
                    <div key={w.seq} className="bg-[#080F20] border border-[#EF4444]/35 rounded-xl px-3.5 py-2 text-xs">
                      <p className="font-display font-extrabold text-lg text-[#FCA5A5]">{w.score} <span className="font-sans text-[10px] text-[#A8B5CC]">({w.over})</span></p>
                      <p className="text-white font-semibold">{w.batter}</p>
                    </div>
                  ))}
                </div>
              )}
            </div>
          </div>
        )}

        {/* TAB: COMMENTARY */}
        {activeTab === 'commentary' && (
          <div className="grid grid-cols-1 xl:grid-cols-12 gap-6">
            <div className="xl:col-span-8">
              <BallByBallFeed balls={balls} maxItems={120} />
            </div>
            <div className="xl:col-span-4">
              <ChatRoom />
            </div>
          </div>
        )}

        {/* TAB: ANALYTICS */}
        {activeTab === 'analytics' && (
          <div className="space-y-6">
            <WinProbabilityCard winProb={winProb} />
            <div className="grid grid-cols-1 xl:grid-cols-2 gap-6">
              <div className="ott-card rounded-2xl p-5 space-y-3">
                <h3 className="text-xs font-extrabold uppercase tracking-wider text-white">Runs Per Over</h3>
                <RunsPerOverChart data={analytics?.runs_per_over || []} />
              </div>
              <div className="ott-card rounded-2xl p-5 space-y-3">
                <h3 className="text-xs font-extrabold uppercase tracking-wider text-white">Worm / Score Progression</h3>
                <ScoreProgressionChart data={analytics?.score_progression || []} />
              </div>
            </div>
          </div>
        )}

        {/* TAB: PLAYERS */}
        {activeTab === 'players' && (
          <div className="space-y-4">
            <div className="flex items-center justify-between">
              <h3 className="text-sm font-extrabold uppercase tracking-wider text-white">Match Squads</h3>
              <Link to="/compare" className="text-xs font-bold text-[#60A5FA] hover:underline">
                Compare Two Players →
              </Link>
            </div>
            <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-3">
              {players.map((pl) => (
                <Link
                  key={pl.id}
                  to="/compare"
                  className="ott-card rounded-xl p-4 flex items-center justify-between hover:-translate-y-0.5"
                >
                  <div>
                    <p className="text-sm font-bold text-white">{pl.name}</p>
                    <p className="text-[11px] text-[#A8B5CC]">{pl.team}</p>
                  </div>
                  <span className="text-[10px] font-bold uppercase px-2 py-0.5 rounded bg-[#17294A] text-[#60A5FA]">
                    {pl.role.replace('_', ' ')}
                  </span>
                </Link>
              ))}
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
