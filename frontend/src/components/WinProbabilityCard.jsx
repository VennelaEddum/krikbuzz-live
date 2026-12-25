import React from 'react';
import { Activity, Info } from 'lucide-react';
import { WinProbLineChart } from './Charts';

export function WinProbabilityCard({ winProb, compact = false }) {
  if (!winProb?.current) return null;
  const cur = winProb.current;
  const ta = Number(cur.team_a_prob ?? 50);
  const tb = Number(cur.team_b_prob ?? 50);

  return (
    <div className="ott-card rounded-2xl p-5 space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2">
          <Activity className="w-4 h-4 text-[#60A5FA]" />
          <h3 className="text-xs font-bold uppercase tracking-wider text-[#F8FAFC]">Win Probability</h3>
        </div>
        <span className="text-[10px] px-2.5 py-0.5 rounded-full bg-[#050914]/60 border border-[#263754] text-[#A8B5CC]">
          Deterministic Baseline · ±{cur.uncertainty}%
        </span>
      </div>

      <div className="space-y-2">
        <div className="flex items-center justify-between font-display font-bold text-xl tabular-score">
          <span className="text-[#1769FF] brightness-125">
            {winProb.team_a_short} {ta.toFixed(1)}%
          </span>
          <span className="text-[#60A5FA]">
            {winProb.team_b_short} {tb.toFixed(1)}%
          </span>
        </div>
        <div className="h-3 w-full rounded-full bg-[#050914] overflow-hidden flex border border-[#263754]">
          <div
            className="h-full bg-gradient-to-r from-[#3B82F6] to-[#1769FF] transition-all duration-500"
            style={{ width: `${ta}%` }}
          />
          <div
            className="h-full bg-gradient-to-r from-[#38BDF8] to-[#60A5FA] transition-all duration-500"
            style={{ width: `${tb}%` }}
          />
        </div>
      </div>

      <p className="text-xs text-[#A8B5CC] flex items-start gap-1.5 leading-relaxed">
        <Info className="w-3.5 h-3.5 text-[#60A5FA] shrink-0 mt-0.5" />
        <span>{cur.explanation}</span>
      </p>

      {!compact && (
        <WinProbLineChart
          timeline={winProb.timeline || []}
          teamAShort={winProb.team_a_short}
          teamBShort={winProb.team_b_short}
        />
      )}
    </div>
  );
}
