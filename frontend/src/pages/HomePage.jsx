import React from 'react';
import { Link, useNavigate } from 'react-router-dom';
import {
  Activity,
  BarChart2,
  Bot,
  ClipboardList,
  GitCompare,
  Play,
  Shield,
  Sparkles,
  Target,
  Trophy,
} from 'lucide-react';
import { useMatch } from '../context/MatchContext';
import { MatchCard } from '../components/MatchCard';
import { OttCarousel } from '../components/OttCarousel';
import { TeamBadge } from '../components/TeamBadge';
import { PollsPanel } from '../components/PollsPanel';
import { StadiumBackdrop } from '../components/StadiumBackdrop';
import { LoadingState, deliveryBadgeText } from '../components/LoadingState';

const TRENDING_CARDS = [
  { to: '/live', title: 'Live Commentary Stream', sub: 'Ball-by-ball updates & chat', tag: 'LIVE', icon: Play },
  { to: '/scorecard', title: 'Full Match Scorecard', sub: 'Batting, bowling & extras', tag: 'STATS', icon: ClipboardList },
  { to: '/analytics', title: 'Worm & Win Probability', sub: 'Live charts & partnerships', tag: 'AI DATA', icon: BarChart2 },
  { to: '/ask-ai', title: 'Voice Ask the Match', sub: 'English & Telugu assistant', tag: 'GEMINI', icon: Bot },
  { to: '/fantasy', title: 'Fantasy Cricket XI', sub: 'Captain 2x live scoring', tag: 'PLAY', icon: Shield },
  { to: '/compare', title: 'Player vs Player', sub: 'Head-to-head matchups', tag: 'COMPARE', icon: GitCompare },
  { to: '/predictions', title: 'Next Over Predictions', sub: 'Earn 10 pts per exact over', tag: 'GAME', icon: Target },
];

export function HomePage() {
  const navigate = useNavigate();
  const { matches, setMatchId, matchDetail, recentBalls, leaderboard, winProb, summaries, loading, error } = useMatch();

  if (loading && !matchDetail) return <LoadingState label="Loading Krikbuzz Live..." />;

  const liveMatches = matches.filter((m) => (m.status || '').toLowerCase() === 'live');
  const upcomingMatches = matches.filter((m) => (m.status || '').toLowerCase() === 'upcoming');
  const recentMatches = matches.filter((m) => (m.status || '').toLowerCase() === 'completed');
  const latestBall = recentBalls[0];
  const openMatch = (m) => {
    setMatchId(m.id);
    navigate('/live');
  };

  const isBattingA = matchDetail?.batting_team === matchDetail?.team_a;

  return (
    <div className="space-y-10">
      {/* FULL-BLEED CINEMATIC OTT HERO */}
      {matchDetail && (
        <section className="ott-hero-backdrop relative w-full min-h-[430px] sm:min-h-[490px] flex items-end border-b border-[#263754]/60">
          <StadiumBackdrop />
          <div className="ott-hero-overlay absolute inset-0" />

          <div className="relative z-10 w-full max-w-[1440px] mx-auto px-4 sm:px-6 lg:px-8 pt-16 pb-10 sm:pb-12">
            <div className="max-w-3xl space-y-5">
              {/* Live Now + Meta Badges */}
              <div className="flex flex-wrap items-center gap-2.5">
                <span className="inline-flex items-center gap-2 px-3 py-1 rounded-md bg-[#EF4444] text-white text-[11px] font-extrabold tracking-widest uppercase shadow-lg shadow-[#EF4444]/30">
                  <span className="w-2 h-2 rounded-full bg-white animate-live-ring" />
                  LIVE NOW
                </span>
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
                <span className="px-2.5 py-1 rounded-md bg-[#101D35]/80 border border-[#263754] text-[11px] font-semibold text-[#A8B5CC]">
                  T20 Match · Innings {matchDetail.current_innings} · {matchDetail.venue}
                </span>
              </div>

              {/* Team Logos & Match Headline */}
              <div className="flex items-center gap-4 flex-wrap">
                <div className="flex items-center gap-2.5">
                  <TeamBadge short={matchDetail.team_a_short} active={isBattingA} size="md" />
                  <span className="text-[#A8B5CC] text-xs font-extrabold tracking-widest">VS</span>
                  <TeamBadge short={matchDetail.team_b_short} active={!isBattingA} size="md" />
                </div>
                <h1 className="font-display font-extrabold text-3xl sm:text-5xl tracking-wide text-white leading-none">
                  {matchDetail.team_a} <span className="text-[#60A5FA]">vs</span> {matchDetail.team_b}
                </h1>
              </div>

              {/* Giant Broadcast Score Line */}
              <div className="flex flex-wrap items-baseline gap-4">
                <p className="font-display font-extrabold text-5xl sm:text-6xl tabular-score leading-none text-white">
                  {matchDetail.total_runs}
                  <span className="text-[#60A5FA]">/{matchDetail.total_wickets}</span>
                </p>
                <div className="text-sm sm:text-base text-[#A8B5CC] font-semibold space-x-3">
                  <span className="text-white tabular-score">{matchDetail.overs} overs</span>
                  <span>·</span>
                  <span className="text-[#60A5FA]">CRR {Number(matchDetail.run_rate || 0).toFixed(2)}</span>
                  {matchDetail.target != null && (
                    <>
                      <span>·</span>
                      <span className="text-[#FACC15]">Target {matchDetail.target}</span>
                    </>
                  )}
                </div>
              </div>

              {latestBall && (
                <p className="text-xs sm:text-sm text-[#D6E1F3] max-w-2xl flex items-start gap-2">
                  <Sparkles className="w-4 h-4 text-[#60A5FA] shrink-0 mt-0.5" />
                  <span>
                    <strong className="text-white">
                      {latestBall.over}.{latestBall.ball} {deliveryBadgeText(latestBall)}:
                    </strong>{' '}
                    {latestBall.commentary}
                  </span>
                </p>
              )}

              {/* Primary Streaming CTAs */}
              <div className="flex flex-wrap items-center gap-3 pt-1">
                <Link
                  to="/live"
                  className="inline-flex items-center gap-2 px-7 py-3 rounded-xl bg-[#1769FF] hover:bg-[#3B82F6] text-white text-sm font-bold shadow-xl shadow-[#1769FF]/35 transition hover:-translate-y-0.5"
                >
                  <Play className="w-4 h-4 fill-white" />
                  Watch Match
                </Link>
                <Link
                  to="/scorecard"
                  className="inline-flex items-center gap-2 px-6 py-3 rounded-xl bg-[#17294A]/90 hover:bg-[#1E3560] border border-[#263754] text-white text-sm font-bold transition"
                >
                  <ClipboardList className="w-4 h-4 text-[#60A5FA]" />
                  View Scorecard
                </Link>
              </div>
            </div>
          </div>
        </section>
      )}

      {/* OTT CONTENT CAROUSELS */}
      <div className="max-w-[1440px] mx-auto px-4 sm:px-6 lg:px-8 space-y-10">
        {error && (
          <div className="px-4 py-3 rounded-xl bg-[#EF4444]/15 border border-[#EF4444]/40 text-sm text-[#FCA5A5]">
            {error}
          </div>
        )}

        {/* LIVE MATCHES */}
        <OttCarousel title="Live Matches" subtitle="Real-time streaming ball-by-ball scoreboards" seeAllTo="/live">
          {liveMatches.length > 0 ? (
            liveMatches.map((m) => <MatchCard key={m.id} match={m} onOpen={openMatch} />)
          ) : (
            <div className="ott-card rounded-2xl p-6 text-xs text-[#A8B5CC] w-[320px]">
              No live matches right now.
            </div>
          )}
        </OttCarousel>

        {/* TRENDING MATCHES / EXPERIENCES */}
        <OttCarousel title="Trending on Krikbuzz" subtitle="Explore live AI insights, fantasy & match tools">
          {TRENDING_CARDS.map(({ to, title, sub, tag, icon: Icon }) => (
            <Link
              key={to}
              to={to}
              className="ott-card w-[240px] rounded-2xl p-5 flex flex-col justify-between gap-4 hover:-translate-y-1"
            >
              <div className="flex items-center justify-between">
                <span className="w-10 h-10 rounded-xl bg-[#17294A] border border-[#263754] text-[#60A5FA] flex items-center justify-center">
                  <Icon className="w-5 h-5" />
                </span>
                <span className="text-[10px] font-extrabold tracking-wider px-2 py-0.5 rounded bg-[#1769FF]/20 text-[#60A5FA]">
                  {tag}
                </span>
              </div>
              <div>
                <p className="text-sm font-bold text-white">{title}</p>
                <p className="text-xs text-[#A8B5CC] mt-0.5">{sub}</p>
              </div>
            </Link>
          ))}
        </OttCarousel>

        {/* UPCOMING MATCHES */}
        <OttCarousel title="Upcoming Matches" subtitle="Scheduled fixtures from the match backend">
          {upcomingMatches.length > 0 ? (
            upcomingMatches.map((m) => <MatchCard key={m.id} match={m} onOpen={openMatch} />)
          ) : (
            <div className="ott-card rounded-2xl p-6 text-xs text-[#A8B5CC] w-[340px]">
              No upcoming fixtures scheduled in the backend right now. Follow the live match above!
            </div>
          )}
        </OttCarousel>

        {/* RECENT MATCHES */}
        <OttCarousel title="Recent Matches" subtitle="Completed results from match history">
          {recentMatches.length > 0 ? (
            recentMatches.map((m) => <MatchCard key={m.id} match={m} onOpen={openMatch} />)
          ) : (
            <div className="ott-card rounded-2xl p-6 text-xs text-[#A8B5CC] w-[340px]">
              Completed match results will appear here once the current innings conclude.
            </div>
          )}
        </OttCarousel>

        {/* TOP PREDICTORS */}
        <OttCarousel title="Top Predictors" subtitle="Live leaderboard updated every completed over" seeAllTo="/leaderboard">
          {leaderboard.length > 0 ? (
            leaderboard.slice(0, 8).map((entry) => (
              <Link
                key={entry.user_id}
                to="/leaderboard"
                className="ott-card w-[210px] rounded-2xl p-4 flex flex-col gap-2 hover:-translate-y-1"
              >
                <div className="flex items-center justify-between">
                  <span className="inline-flex items-center gap-1 text-xs font-extrabold text-[#FACC15]">
                    <Trophy className="w-3.5 h-3.5" /> #{entry.rank}
                  </span>
                  <span className="text-[11px] text-[#A8B5CC]">{entry.accuracy}% acc</span>
                </div>
                <p className="text-sm font-bold text-white truncate">{entry.username}</p>
                <p className="font-display font-extrabold text-2xl text-[#60A5FA] tabular-score">
                  {entry.total_points} <span className="font-sans text-xs text-[#A8B5CC] font-medium">pts</span>
                </p>
              </Link>
            ))
          ) : (
            <Link to="/predictions" className="ott-card w-[290px] rounded-2xl p-5 text-xs text-[#A8B5CC] hover:text-white">
              No predictor rankings yet — be the first to predict the next over!
            </Link>
          )}
        </OttCarousel>

        {/* CRICKET INSIGHTS */}
        <OttCarousel title="Cricket Insights" subtitle="Live win probability & match summaries" seeAllTo="/analytics">
          {winProb?.current && (
            <Link to="/analytics" className="ott-card w-[330px] rounded-2xl p-5 space-y-3 hover:-translate-y-1">
              <div className="flex items-center justify-between text-xs">
                <span className="inline-flex items-center gap-1.5 font-bold text-[#60A5FA]">
                  <Activity className="w-4 h-4" /> Win Probability
                </span>
                <span className="text-[10px] text-[#A8B5CC]">±{winProb.current.uncertainty}%</span>
              </div>
              <div className="flex items-center justify-between font-display font-extrabold text-2xl tabular-score">
                <span className="text-white">{winProb.team_a_short} {winProb.current.team_a_prob}%</span>
                <span className="text-[#60A5FA]">{winProb.team_b_short} {winProb.current.team_b_prob}%</span>
              </div>
              <div className="h-2.5 rounded-full bg-[#050914] overflow-hidden flex">
                <div className="bg-[#1769FF] h-full" style={{ width: `${winProb.current.team_a_prob}%` }} />
                <div className="bg-[#60A5FA] h-full" style={{ width: `${winProb.current.team_b_prob}%` }} />
              </div>
              <p className="text-xs text-[#A8B5CC] line-clamp-2">{winProb.current.explanation}</p>
            </Link>
          )}
          {summaries.slice(0, 5).map((s) => (
            <Link key={s.id} to="/live" className="ott-card w-[300px] rounded-2xl p-5 space-y-2 hover:-translate-y-1">
              <span className="text-[10px] font-bold uppercase tracking-wider text-[#60A5FA]">
                {s.is_ai_generated ? 'AI Summary' : 'Match Summary'}
              </span>
              <p className="text-sm font-bold text-white line-clamp-1">{s.title}</p>
              <p className="text-xs text-[#A8B5CC] line-clamp-3">{s.narrative}</p>
            </Link>
          ))}
        </OttCarousel>

        {/* FAN POLLS */}
        <section className="space-y-4">
          <PollsPanel />
        </section>
      </div>
    </div>
  );
}
