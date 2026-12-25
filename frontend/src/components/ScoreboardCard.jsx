import React, { useEffect, useState } from 'react';
import { Flame, MapPin, Radio, ShieldCheck, TrendingUp } from 'lucide-react';
import { BallChip, deliveryBadgeText } from './LoadingState';
import { TeamBadge } from './TeamBadge';

export function ScoreboardCard({ match, recentBalls = [], compact = false }) {
  const [flashClass, setFlashClass] = useState('');
  const [popKey, setPopKey] = useState(0);

  const latestBall = recentBalls[0];
  const latestSeq = latestBall?.seq ?? match?.latest_seq ?? 0;

  useEffect(() => {
    if (!latestBall) return;
    setPopKey((k) => k + 1);
    if (latestBall.wicket) {
      setFlashClass('animate-wicket-flash');
    } else if (Number(latestBall.runs) >= 4) {
      setFlashClass('animate-boundary-glow');
    } else {
      setFlashClass('');
    }
    const timer = setTimeout(() => setFlashClass(''), 1100);
    return () => clearTimeout(timer);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [latestSeq]);

  if (!match) return null;

  const isBattingA = match.batting_team === match.team_a;
  const inn1 = match.innings_summaries?.[0];
  const isEventHighlight = latestBall && (latestBall.wicket || Number(latestBall.runs) >= 4);

  return (
    <section className={`midnight-hero rounded-3xl transition-colors ${flashClass}`}>
      {/* Top Match Meta Strip */}
      <div className="relative z-10 px-5 sm:px-7 pt-5 pb-3 flex flex-wrap items-center justify-between gap-3 border-b border-[#263754]/80">
        <div className="flex items-center gap-2.5 flex-wrap">
          <span
            className={`inline-flex items-center gap-2 px-3 py-1 rounded-full text-[11px] font-bold tracking-widest uppercase border ${
              match.status === 'live'
                ? 'bg-[#EF4444]/15 text-[#FCA5A5] border-[#EF4444]/40'
                : 'bg-[#1769FF]/20 text-[#60A5FA] border-[#60A5FA]/40'
            }`}
          >
            {match.status === 'live' && (
              <span className="w-2 h-2 rounded-full bg-[#EF4444] animate-live-ring" />
            )}
            {match.status === 'live' ? 'LIVE' : 'FINAL'}
          </span>
          <span className="text-xs font-medium text-[#CBD5E1] tracking-wide">
            Innings {match.current_innings} · {match.overs_limit} Overs
          </span>
          <span className="text-[11px] font-mono text-[#A8B5CC] bg-[#050914]/50 px-2 py-0.5 rounded-md border border-[#263754]">
            {match.id}
          </span>
          <span
            className={`text-[10px] font-bold uppercase tracking-wider px-2.5 py-0.5 rounded-full border ${
              match.is_demo_data !== false
                ? 'bg-[#FACC15]/10 text-[#FDE047] border-[#FACC15]/30'
                : match.sync_status === 'delayed' || match.sync_status === 'stale' || match.sync_status === 'rate_limited'
                ? 'bg-[#F59E0B]/15 text-[#FCD34D] border-[#F59E0B]/40'
                : 'bg-[#10B981]/15 text-[#6EE7B7] border-[#10B981]/40'
            }`}
          >
            {match.source_label || (match.is_demo_data !== false ? 'DEMO SIMULATOR' : 'PROVIDER DATA')}
          </span>
        </div>

        <div className="flex items-center gap-2 text-xs text-[#A8B5CC]">
          <MapPin className="w-3.5 h-3.5 text-[#60A5FA]" />
          <span className="truncate">{match.venue}</span>
        </div>
      </div>

      {/* Main Balanced Scoreboard */}
      <div className="relative z-10 px-5 sm:px-7 py-6 sm:py-7 grid grid-cols-1 lg:grid-cols-12 gap-6 items-center">
        <div className="lg:col-span-7 space-y-4">
          {/* Batting Team Row */}
          <div className="flex items-center justify-between gap-4">
            <div className="flex items-center gap-3.5 min-w-0">
              <TeamBadge
                short={isBattingA ? match.team_a_short : match.team_b_short}
                active
                size="lg"
              />
              <div className="min-w-0">
                <p className="text-[11px] font-semibold uppercase tracking-widest text-[#60A5FA]">
                  Batting
                </p>
                <h2 className="text-xl sm:text-2xl font-display font-bold tracking-wide text-[#F8FAFC] truncate">
                  {isBattingA ? match.team_a : match.team_b}
                </h2>
                <p className="text-xs text-[#A8B5CC] mt-0.5">
                  Overs <strong className="text-[#F8FAFC] tabular-score">{match.overs}</strong> / {match.overs_limit}.0
                  {match.runs_needed != null && match.status === 'live' && (
                    <span className="ml-2 text-[#60A5FA] font-medium">
                      · Need {match.runs_needed} off {match.balls_remaining}b
                    </span>
                  )}
                </p>
              </div>
            </div>

            <div className="text-right shrink-0">
              <div
                key={popKey}
                className="font-display font-extrabold tabular-score text-5xl sm:text-6xl leading-none tracking-tight text-[#F8FAFC] animate-score-pop"
              >
                {match.total_runs}
                <span className="text-[#60A5FA] mx-0.5">/</span>
                <span>{match.total_wickets}</span>
              </div>
            </div>
          </div>

          <div className="midnight-divider" />

          {/* Opposition Row */}
          <div className="flex items-center justify-between gap-4">
            <div className="flex items-center gap-3 min-w-0">
              <TeamBadge
                short={isBattingA ? match.team_b_short : match.team_a_short}
                size="sm"
              />
              <div className="min-w-0">
                <p className="text-sm sm:text-base font-semibold text-[#CBD5E1] truncate">
                  {isBattingA ? match.team_b : match.team_a}
                </p>
                <p className="text-[11px] text-[#A8B5CC]">
                  {isBattingA ? 'Bowling · Yet to bat' : '1st Innings Completed'}
                </p>
              </div>
            </div>
            <div className="text-right shrink-0">
              {!isBattingA && inn1 ? (
                <p className="font-display font-bold tabular-score text-2xl text-[#E2E8F0]">
                  {inn1.total_runs}/{inn1.total_wickets}
                  <span className="ml-1.5 font-sans text-xs font-normal text-[#A8B5CC]">({inn1.overs})</span>
                </p>
              ) : (
                <span className="text-xs font-medium text-[#A8B5CC] uppercase tracking-wider">Bowling</span>
              )}
            </div>
          </div>
        </div>

        {/* Telemetry Tiles */}
        <div className="lg:col-span-5 space-y-3">
          <div className="grid grid-cols-2 sm:grid-cols-4 lg:grid-cols-2 gap-2.5">
            <MetricTile label="Run Rate" value={Number(match.run_rate || 0).toFixed(2)} accent="sky" icon={TrendingUp} />
            <MetricTile label="Target" value={match.target != null ? match.target : '—'} />
            <MetricTile
              label="Req. Rate"
              value={match.required_run_rate != null ? Number(match.required_run_rate).toFixed(2) : '—'}
              accent={match.required_run_rate != null ? 'blue' : undefined}
            />
            <MetricTile label="Extras" value={match.extras_total ?? 0} sub={`${match.total_fours ?? 0}×4 · ${match.total_sixes ?? 0}×6`} />
          </div>

          {isEventHighlight && (
            <div
              className={`px-4 py-2 rounded-xl border flex items-center justify-between text-xs font-bold uppercase tracking-wider animate-ball-in ${
                latestBall.wicket
                  ? 'bg-[#F43F5E]/15 border-[#F43F5E]/50 text-[#FDA4AF]'
                  : 'bg-[#38BDF8]/15 border-[#38BDF8]/50 text-[#7DD3FC]'
              }`}
            >
              <span className="flex items-center gap-1.5">
                <Flame className="w-4 h-4" />
                {deliveryBadgeText(latestBall)}
              </span>
              <span className="font-mono text-[11px] opacity-90">
                {latestBall.over}.{latestBall.ball} · {latestBall.striker}
              </span>
            </div>
          )}
        </div>
      </div>

      {/* Inline Crease Strip */}
      {!compact && (match.striker || match.current_bowler) && (
        <div className="relative z-10 px-5 sm:px-7 py-3 bg-[#050914]/45 border-t border-[#263754]/80 grid grid-cols-1 md:grid-cols-3 gap-3 text-xs">
          {match.striker && (
            <div className="flex items-center justify-between gap-2 bg-[#101D35]/90 rounded-xl px-3.5 py-2 border border-[#1769FF]/45">
              <div className="min-w-0">
                <span className="text-[10px] font-semibold uppercase tracking-wider text-[#60A5FA]">On Strike *</span>
                <p className="font-semibold text-[#F8FAFC] truncate">{match.striker.name}</p>
              </div>
              <p className="font-display font-bold tabular-score text-xl text-[#F8FAFC] shrink-0">
                {match.striker.runs}
                <span className="font-sans text-[11px] font-normal text-[#A8B5CC] ml-1">({match.striker.balls})</span>
              </p>
            </div>
          )}
          {match.non_striker && (
            <div className="flex items-center justify-between gap-2 bg-[#101D35]/65 rounded-xl px-3.5 py-2 border border-[#263754]">
              <div className="min-w-0">
                <span className="text-[10px] font-semibold uppercase tracking-wider text-[#A8B5CC]">Non-Striker</span>
                <p className="font-semibold text-[#CBD5E1] truncate">{match.non_striker.name}</p>
              </div>
              <p className="font-display font-bold tabular-score text-xl text-[#CBD5E1] shrink-0">
                {match.non_striker.runs}
                <span className="font-sans text-[11px] font-normal text-[#A8B5CC] ml-1">({match.non_striker.balls})</span>
              </p>
            </div>
          )}
          {match.current_bowler && (
            <div className="flex items-center justify-between gap-2 bg-[#101D35]/90 rounded-xl px-3.5 py-2 border border-[#38BDF8]/35">
              <div className="min-w-0">
                <span className="text-[10px] font-semibold uppercase tracking-wider text-[#38BDF8]">Bowling</span>
                <p className="font-semibold text-[#F8FAFC] truncate">{match.current_bowler.name}</p>
              </div>
              <p className="font-display font-bold tabular-score text-xl text-[#38BDF8] shrink-0">
                {match.current_bowler.wickets}-{match.current_bowler.runs}
                <span className="font-sans text-[11px] font-normal text-[#A8B5CC] ml-1">({match.current_bowler.overs})</span>
              </p>
            </div>
          )}
        </div>
      )}

      {match.result && (
        <div className="relative z-10 mx-5 sm:mx-7 mb-4 px-4 py-2.5 rounded-xl bg-[#1769FF]/15 border border-[#60A5FA]/40 text-sm font-semibold text-[#93C5FD] flex items-center gap-2">
          <Radio className="w-4 h-4" />
          <span>{match.result}</span>
        </div>
      )}

      {/* Recent Deliveries Strip */}
      {!compact && (
        <div className="relative z-10 px-5 sm:px-7 py-3.5 border-t border-[#263754]/80 bg-[#050914]/55 flex flex-wrap items-center justify-between gap-3">
          <div className="flex flex-wrap items-center gap-2">
            <span className="text-[11px] font-semibold uppercase tracking-wider text-[#A8B5CC] mr-1">Recent:</span>
            {recentBalls.length === 0 ? (
              <span className="text-xs text-[#A8B5CC]">
                {match.is_demo_data === false && match.has_ball_by_ball === false
                  ? 'Scorecard-only feed (no ball-by-ball supplied by provider).'
                  : 'Awaiting live delivery...'}
              </span>
            ) : (
              recentBalls.slice(0, 12).map((b) => <BallChip key={b.seq} ball={b} size="sm" />)
            )}
          </div>
          <span className="text-[10px] text-[#A8B5CC] inline-flex items-center gap-1">
            <ShieldCheck className="w-3 h-3 text-[#60A5FA]" />
            {match.is_demo_data === false
              ? match.sync_status === 'delayed'
                ? 'Provider Sync · Delayed'
                : match.sync_status === 'rate_limited'
                ? 'Provider Sync · Rate Limited'
                : match.sync_status === 'stale'
                ? 'Provider Sync · Stale'
                : 'Provider Sync · Live'
              : `Live Sync · Seq #${match.latest_seq}`}
          </span>
        </div>
      )}
      {match.is_demo_data === false && match.data_delay_note && (
        <div className="relative z-10 px-5 sm:px-7 py-2 bg-[#F59E0B]/10 border-t border-[#F59E0B]/25 text-[11px] text-[#FCD34D]">
          {match.data_delay_note}
        </div>
      )}
    </section>
  );
}

function MetricTile({ label, value, sub, accent, icon: Icon }) {
  const color =
    accent === 'sky' ? 'text-[#38BDF8]' : accent === 'blue' ? 'text-[#60A5FA]' : 'text-[#F8FAFC]';
  return (
    <div className="bg-[#050914]/55 border border-[#263754] rounded-2xl px-3.5 py-2.5">
      <p className="text-[10px] uppercase tracking-wider font-semibold text-[#A8B5CC] flex items-center gap-1">
        {Icon && <Icon className="w-3 h-3 text-[#60A5FA]" />} {label}
      </p>
      <p className={`font-display font-bold tabular-score text-2xl leading-tight mt-0.5 ${color}`}>
        {value}
      </p>
      {sub && <p className="text-[10px] text-[#A8B5CC] mt-0.5">{sub}</p>}
    </div>
  );
}
