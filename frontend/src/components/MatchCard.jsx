import React from 'react';
import { Play } from 'lucide-react';
import { TeamBadge } from './TeamBadge';

export function MatchCard({ match, onOpen }) {
  if (!match) return null;
  const isLive = (match.status || '').toLowerCase() === 'live';
  const isBattingA = match.batting_team === match.team_a;

  return (
    <button
      onClick={() => onOpen?.(match)}
      className="ott-card w-[300px] sm:w-[330px] rounded-2xl overflow-hidden text-left group hover:-translate-y-1 transition-all"
    >
      {/* Top Thumbnail Band */}
      <div className="relative h-24 px-4 pt-3 pb-2 bg-gradient-to-br from-[#17294A] via-[#0F2040] to-[#080F20] flex flex-col justify-between overflow-hidden">
        <div className="flex items-center justify-between gap-2 z-10">
          <div className="flex items-center gap-1.5">
            <span
              className={`inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full text-[10px] font-extrabold tracking-wider uppercase ${
                isLive
                  ? 'bg-[#EF4444] text-white'
                  : 'bg-[#17294A] text-[#60A5FA] border border-[#263754]'
              }`}
            >
              {isLive && <span className="w-1.5 h-1.5 rounded-full bg-white animate-live-ring" />}
              {isLive ? 'LIVE' : match.status}
            </span>
            <span
              className={`px-2 py-0.5 rounded-full text-[9px] font-bold uppercase tracking-wider border ${
                match.is_demo_data !== false
                  ? 'bg-[#FACC15]/10 text-[#FDE047] border-[#FACC15]/30'
                  : 'bg-[#10B981]/15 text-[#6EE7B7] border-[#10B981]/40'
              }`}
            >
              {match.is_demo_data !== false ? 'DEMO' : match.sync_status === 'delayed' ? 'DELAYED' : (match.provider || 'REAL')}
            </span>
          </div>
          <span className="text-[10px] text-[#A8B5CC] font-medium truncate">{match.venue}</span>
        </div>

        <div className="flex items-center justify-between z-10">
          <div className="flex items-center gap-2">
            <TeamBadge short={match.team_a_short} size="sm" />
            <span className="text-[11px] font-bold text-[#A8B5CC]">VS</span>
            <TeamBadge short={match.team_b_short} size="sm" />
          </div>
          <span className="w-8 h-8 rounded-full bg-[#1769FF] group-hover:bg-[#3B82F6] text-white flex items-center justify-center shadow-lg transition">
            <Play className="w-3.5 h-3.5 fill-white ml-0.5" />
          </span>
        </div>
      </div>

      {/* Match Score Body */}
      <div className="p-4 space-y-2.5">
        <div className="flex items-center justify-between text-xs">
          <span className={`font-bold truncate ${isBattingA ? 'text-white' : 'text-[#A8B5CC]'}`}>
            {match.team_a}
          </span>
          <span className="font-display font-extrabold text-lg tabular-score text-white">
            {isBattingA ? `${match.total_runs}/${match.total_wickets}` : '—'}
          </span>
        </div>
        <div className="flex items-center justify-between text-xs">
          <span className={`font-bold truncate ${!isBattingA ? 'text-white' : 'text-[#A8B5CC]'}`}>
            {match.team_b}
          </span>
          <span className="font-display font-extrabold text-lg tabular-score text-[#A8B5CC]">
            {!isBattingA ? `${match.total_runs}/${match.total_wickets}` : 'Yet to bat'}
          </span>
        </div>
        <div className="pt-2 border-t border-[#263754]/70 flex items-center justify-between text-[11px] text-[#A8B5CC]">
          <span>
            {match.overs_limit} Ov · {match.overs} bowled
          </span>
          <span className="text-[#60A5FA] font-semibold">CRR {Number(match.run_rate || 0).toFixed(2)}</span>
        </div>
      </div>
    </button>
  );
}
