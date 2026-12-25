import React from 'react';
import { Link } from 'react-router-dom';
import { ArrowRight, Bot, Radio, Sparkles, Target, Trophy } from 'lucide-react';
import { useAuth } from '../context/AuthContext';
import { useMatch } from '../context/MatchContext';
import { ScoreboardCard } from '../components/ScoreboardCard';
import { PredictionPanel } from '../components/PredictionPanel';
import { LeaderboardPodium } from '../components/LeaderboardPodium';
import { LoadingState, deliveryBadgeText } from '../components/LoadingState';

export function HomePage() {
  const { user } = useAuth();
  const { matchDetail, recentBalls, leaderboard, loading, error } = useMatch();

  if (loading && !matchDetail) return <LoadingState label="Connecting to live match centre..." />;

  const latestBall = recentBalls[0];

  return (
    <div className="space-y-6">
      {/* Welcome Banner */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <h2 className="text-2xl sm:text-3xl font-extrabold tracking-tight">
            {user ? `Welcome back, ${user.name}` : 'Welcome to Krikbuzz Live'}
          </h2>
          <p className="text-sm text-[#9CA3AF] mt-1">
            Real-time ball-by-ball updates, over predictions, fan chat, and grounded AI cricket insights.
          </p>
        </div>
        <div className="flex items-center gap-2.5">
          <Link
            to="/live"
            className="inline-flex items-center gap-2 px-4 py-2.5 rounded-xl bg-[#00D084] hover:bg-[#00A86B] text-[#0B1220] text-sm font-bold transition"
          >
            <Radio className="w-4 h-4" />
            Match Centre
          </Link>
          <Link
            to="/ask-ai"
            className="inline-flex items-center gap-2 px-4 py-2.5 rounded-xl bg-[#182438] hover:bg-[#1F2F49] border border-[#24344F] text-white text-sm font-semibold transition"
          >
            <Bot className="w-4 h-4 text-[#00D084]" />
            Ask AI
          </Link>
        </div>
      </div>

      {error && (
        <div className="px-4 py-3 rounded-xl bg-[#EF4444]/15 border border-[#EF4444]/40 text-sm text-[#FCA5A5]">
          {error}
        </div>
      )}

      {/* Always-live Demo Match Card */}
      <ScoreboardCard match={matchDetail} recentBalls={recentBalls} />

      {/* Latest Commentary Strip */}
      {latestBall && (
        <div className="bg-[#182438] border border-[#24344F] rounded-2xl p-4 flex flex-col sm:flex-row sm:items-center gap-3">
          <div className="flex items-center gap-2 shrink-0">
            <span className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-lg bg-[#00D084]/15 text-[#00D084] text-xs font-bold">
              <Sparkles className="w-3.5 h-3.5" />
              {latestBall.over}.{latestBall.ball}
            </span>
            <span className="text-xs font-bold text-[#FACC15] uppercase">
              {deliveryBadgeText(latestBall)}
            </span>
          </div>
          <p className="text-sm text-gray-200 flex-1">{latestBall.commentary}</p>
          <Link
            to="/live"
            className="text-xs font-semibold text-[#00D084] hover:underline inline-flex items-center gap-1 shrink-0"
          >
            Full feed <ArrowRight className="w-3.5 h-3.5" />
          </Link>
        </div>
      )}

      {/* Grid: Quick Prediction + Leaderboard + AI Shortcut */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
        <div className="lg:col-span-7 space-y-5">
          <PredictionPanel compact />
          <div className="bg-gradient-to-r from-[#182438] to-[#122536] border border-[#00D084]/30 rounded-2xl p-5 flex flex-col sm:flex-row sm:items-center justify-between gap-4">
            <div className="flex items-start gap-3">
              <div className="w-10 h-10 rounded-xl bg-[#00D084]/20 text-[#00D084] flex items-center justify-center shrink-0">
                <Bot className="w-5 h-5" />
              </div>
              <div>
                <h3 className="font-bold text-base">Ask the Match AI</h3>
                <p className="text-xs text-[#9CA3AF] mt-1">
                  Ask who leads scoring, wickets, run rate, sixes, or the last over — strictly grounded in live DB stats.
                </p>
              </div>
            </div>
            <Link
              to="/ask-ai"
              className="px-4 py-2 rounded-xl bg-[#00D084] hover:bg-[#00A86B] text-[#0B1220] text-xs font-bold inline-flex items-center gap-1.5 shrink-0 transition"
            >
              Open Assistant <ArrowRight className="w-3.5 h-3.5" />
            </Link>
          </div>
        </div>

        <div className="lg:col-span-5 space-y-4">
          <LeaderboardPodium entries={leaderboard} compact />
          <div className="flex items-center justify-between px-1">
            <Link to="/predictions" className="text-xs font-semibold text-[#9CA3AF] hover:text-[#00D084] inline-flex items-center gap-1">
              <Target className="w-3.5 h-3.5" /> All predictions
            </Link>
            <Link to="/leaderboard" className="text-xs font-semibold text-[#00D084] hover:underline inline-flex items-center gap-1">
              <Trophy className="w-3.5 h-3.5" /> Full leaderboard
            </Link>
          </div>
        </div>
      </div>
    </div>
  );
}
