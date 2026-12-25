import React from 'react';
import { MapPin, Radio, TrendingUp } from 'lucide-react';
import { BallChip } from './LoadingState';

export function ScoreboardCard({ match, recentBalls = [], compact = false }) {
  if (!match) return null;

  const isBattingA = match.batting_team === match.team_a;
  const inn1 = match.innings_summaries?.[0];

  return (
    <div className="bg-gradient-to-br from-[#182438] via-[#152034] to-[#121C2D] border border-[#24344F] rounded-2xl p-5 sm:p-6 shadow-xl">
      {/* Header Row */}
      <div className="flex flex-wrap items-center justify-between gap-2 mb-5">
        <div className="flex items-center gap-2.5 flex-wrap">
          <span
            className={`inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-[11px] font-bold tracking-wide border ${
              match.status === 'live'
                ? 'bg-[#EF4444]/15 text-[#FCA5A5] border-[#EF4444]/40'
                : 'bg-[#00D084]/15 text-[#00D084] border-[#00D084]/40'
            }`}
          >
            {match.status === 'live' && <span className="w-1.5 h-1.5 rounded-full bg-[#EF4444] animate-pulse" />}
            {match.status === 'live' ? 'LIVE' : 'COMPLETED'}
          </span>
          <span className="text-xs text-[#9CA3AF] font-medium">
            Innings {match.current_innings} • {match.overs_limit} Overs
          </span>
          <span className="text-xs text-[#9CA3AF] bg-[#0B1220]/70 px-2 py-0.5 rounded-md border border-[#1F2F49]">
            ID: {match.id}
          </span>
        </div>
        <div className="flex items-center gap-1.5 text-xs text-[#9CA3AF]">
          <MapPin className="w-3.5 h-3.5 text-[#00D084]" />
          <span>{match.venue}</span>
        </div>
      </div>

      {/* Main Score Display */}
      <div className="grid grid-cols-1 md:grid-cols-12 gap-5 items-center">
        <div className="md:col-span-7 space-y-3">
          {/* Team A */}
          <div className="flex items-center justify-between gap-3">
            <div className="flex items-center gap-3 min-w-0">
              <div
                className={`w-10 h-10 rounded-xl flex items-center justify-center text-xs font-extrabold border shrink-0 ${
                  isBattingA
                    ? 'bg-[#00D084]/20 text-[#00D084] border-[#00D084]/50'
                    : 'bg-[#0B1220] text-[#9CA3AF] border-[#24344F]'
                }`}
              >
                {match.team_a_short}
              </div>
              <div className="min-w-0">
                <p className={`font-bold truncate ${isBattingA ? 'text-white' : 'text-gray-300'}`}>
                  {match.team_a}
                  {isBattingA && <span className="ml-2 text-[#00D084] text-xs font-semibold">• BATTING</span>}
                </p>
              </div>
            </div>
            <div className="text-right shrink-0">
              {isBattingA ? (
                <p className="text-2xl sm:text-3xl font-extrabold tracking-tight text-white">
                  {match.total_runs}/{match.total_wickets}
                  <span className="ml-2 text-sm font-medium text-[#9CA3AF]">({match.overs})</span>
                </p>
              ) : (
                <p className="text-lg font-bold text-gray-300">
                  {inn1 ? `${inn1.total_runs}/${inn1.total_wickets}` : '—'}
                  {inn1 && <span className="ml-1.5 text-xs font-normal text-[#9CA3AF]">({inn1.overs})</span>}
                </p>
              )}
            </div>
          </div>

          {/* Team B */}
          <div className="flex items-center justify-between gap-3">
            <div className="flex items-center gap-3 min-w-0">
              <div
                className={`w-10 h-10 rounded-xl flex items-center justify-center text-xs font-extrabold border shrink-0 ${
                  !isBattingA
                    ? 'bg-[#00D084]/20 text-[#00D084] border-[#00D084]/50'
                    : 'bg-[#0B1220] text-[#9CA3AF] border-[#24344F]'
                }`}
              >
                {match.team_b_short}
              </div>
              <div className="min-w-0">
                <p className={`font-bold truncate ${!isBattingA ? 'text-white' : 'text-gray-300'}`}>
                  {match.team_b}
                  {!isBattingA && <span className="ml-2 text-[#00D084] text-xs font-semibold">• BATTING</span>}
                </p>
              </div>
            </div>
            <div className="text-right shrink-0">
              {!isBattingA ? (
                <p className="text-2xl sm:text-3xl font-extrabold tracking-tight text-white">
                  {match.total_runs}/{match.total_wickets}
                  <span className="ml-2 text-sm font-medium text-[#9CA3AF]">({match.overs})</span>
                </p>
              ) : (
                <p className="text-sm font-medium text-[#9CA3AF]">Yet to bat</p>
              )}
            </div>
          </div>
        </div>

        {/* Metrics Box */}
        <div className="md:col-span-5 grid grid-cols-2 sm:grid-cols-3 md:grid-cols-2 gap-2.5">
          <div className="bg-[#0B1220]/70 border border-[#1F2F49] rounded-xl p-3">
            <p className="text-[11px] text-[#9CA3AF] flex items-center gap-1">
              <TrendingUp className="w-3 h-3 text-[#00D084]" /> CRR
            </p>
            <p className="text-lg font-extrabold text-[#00D084] mt-0.5">{Number(match.run_rate || 0).toFixed(2)}</p>
          </div>
          <div className="bg-[#0B1220]/70 border border-[#1F2F49] rounded-xl p-3">
            <p className="text-[11px] text-[#9CA3AF]">Target</p>
            <p className="text-lg font-extrabold text-white mt-0.5">
              {match.target != null ? match.target : '—'}
            </p>
          </div>
          <div className="bg-[#0B1220]/70 border border-[#1F2F49] rounded-xl p-3">
            <p className="text-[11px] text-[#9CA3AF]">RRR</p>
            <p className="text-lg font-extrabold text-[#FACC15] mt-0.5">
              {match.required_run_rate != null ? Number(match.required_run_rate).toFixed(2) : '—'}
            </p>
          </div>
          <div className="bg-[#0B1220]/70 border border-[#1F2F49] rounded-xl p-3">
            <p className="text-[11px] text-[#9CA3AF]">Extras</p>
            <p className="text-lg font-extrabold text-white mt-0.5">{match.extras_total ?? 0}</p>
          </div>
        </div>
      </div>

      {match.result && (
        <div className="mt-4 px-3.5 py-2 rounded-xl bg-[#00D084]/15 border border-[#00D084]/40 text-sm font-semibold text-[#00D084] flex items-center gap-2">
          <Radio className="w-4 h-4" />
          {match.result}
        </div>
      )}

      {/* Recent Balls Strip */}
      {!compact && (
        <div className="mt-5 pt-4 border-t border-[#1F2F49] flex flex-wrap items-center gap-2">
          <span className="text-xs font-semibold text-[#9CA3AF] mr-1">Recent balls:</span>
          {recentBalls.length === 0 ? (
            <span className="text-xs text-[#9CA3AF]">Waiting for next delivery...</span>
          ) : (
            recentBalls.slice(0, 12).map((b) => <BallChip key={b.seq} ball={b} size="sm" />)
          )}
        </div>
      )}
    </div>
  );
}
