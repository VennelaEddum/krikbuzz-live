import React, { useEffect, useState } from 'react';
import { ClipboardList, Flame, ShieldAlert } from 'lucide-react';
import { matchApi } from '../api/client';
import { useMatch } from '../context/MatchContext';
import { ScoreboardCard } from '../components/ScoreboardCard';
import { BattingBowlingTables } from '../components/BattingBowlingTables';
import { LoadingState } from '../components/LoadingState';

export function ScorecardPage() {
  const { matchId, matchDetail, recentBalls, analyticsTick, loading } = useMatch();
  const [analytics, setAnalytics] = useState(null);
  const [selectedInnings, setSelectedInnings] = useState(1);

  useEffect(() => {
    matchApi
      .analytics(matchId)
      .then(setAnalytics)
      .catch(() => {});
  }, [matchId, analyticsTick]);

  if (loading && !matchDetail) return <LoadingState label="Loading full scorecard..." />;

  const inningsList = matchDetail?.innings_summaries || [];
  const extras = matchDetail?.extras_breakdown || { wides: 0, no_balls: 0, byes: 0, leg_byes: 0 };
  const wickets = (analytics?.wickets_timeline || []).filter(
    (w) => inningsList.length <= 1 || w.innings === selectedInnings
  );
  const partnerships = (analytics?.partnerships || []).filter(
    (p) => inningsList.length <= 1 || p.innings === selectedInnings
  );

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="font-display text-3xl font-extrabold tracking-wide uppercase flex items-center gap-2.5">
            <ClipboardList className="w-6 h-6 text-[#60A5FA]" /> Full Scorecard
          </h2>
          <p className="text-xs text-[#A8B5CC] mt-1">
            Official derived batting, bowling, extras, fall of wickets &amp; partnerships from live database records.
          </p>
        </div>

        {inningsList.length > 0 && (
          <div className="inline-flex p-1 rounded-xl bg-[#080F20] border border-[#263754]">
            {inningsList.map((inn) => (
              <button
                key={inn.innings}
                onClick={() => setSelectedInnings(inn.innings)}
                className={`px-3.5 py-1.5 rounded-lg text-xs font-bold transition ${
                  selectedInnings === inn.innings
                    ? 'bg-[#1769FF] text-white'
                    : 'text-[#A8B5CC] hover:text-white'
                }`}
              >
                Inn {inn.innings} · {inn.total_runs}/{inn.total_wickets}
              </button>
            ))}
          </div>
        )}
      </div>

      <ScoreboardCard match={matchDetail} recentBalls={recentBalls} compact />

      {/* Extras Breakdown Bar */}
      <div className="ott-card rounded-2xl px-5 py-3.5 flex flex-wrap items-center justify-between gap-3 text-xs">
        <span className="font-bold uppercase tracking-wider text-[#A8B5CC]">Extras Breakdown (Current Innings)</span>
        <div className="flex flex-wrap items-center gap-2">
          {[
            ['Total', matchDetail?.extras_total ?? 0, 'text-[#60A5FA]'],
            ['Wd', extras.wides ?? 0, 'text-[#FACC15]'],
            ['Nb', extras.no_balls ?? 0, 'text-[#FACC15]'],
            ['B', extras.byes ?? 0, 'text-sky-400'],
            ['Lb', extras.leg_byes ?? 0, 'text-sky-400'],
          ].map(([label, val, cls]) => (
            <span
              key={label}
              className="px-3 py-1 rounded-full bg-[#050914] border border-[#263754] font-semibold"
            >
              {label}: <strong className={`tabular-score ${cls}`}>{val}</strong>
            </span>
          ))}
        </div>
      </div>

      {/* Batting & Bowling Full Tables */}
      <BattingBowlingTables match={matchDetail} />

      {/* Fall of Wickets & Partnerships */}
      <div className="grid grid-cols-1 xl:grid-cols-2 gap-6">
        <div className="ott-card rounded-2xl overflow-hidden">
          <div className="px-5 py-3.5 border-b border-[#263754] flex items-center justify-between">
            <h3 className="text-sm font-bold text-[#FDA4AF]">Fall of Wickets</h3>
            <span className="text-[11px] text-[#A8B5CC]">{wickets.length} fallen</span>
          </div>
          {wickets.length === 0 ? (
            <div className="p-8 text-center text-xs text-[#A8B5CC]">No wickets fallen in this innings yet.</div>
          ) : (
            <div className="p-4 flex flex-wrap gap-2">
              {wickets.map((w) => (
                <div
                  key={w.seq}
                  className="bg-[#050914] border border-[#F43F5E]/30 rounded-xl px-3.5 py-2 text-xs"
                >
                  <p className="font-display font-extrabold text-base text-[#FDA4AF] tabular-score">
                    {w.score}{' '}
                    <span className="font-sans text-[11px] font-medium text-[#A8B5CC]">({w.over} ov)</span>
                  </p>
                  <p className="text-gray-200 font-semibold">{w.batter}</p>
                  <p className="text-[10px] text-[#A8B5CC]">{w.wicket_type} · b {w.bowler}</p>
                </div>
              ))}
            </div>
          )}
        </div>

        <div className="ott-card rounded-2xl overflow-hidden">
          <div className="px-5 py-3.5 border-b border-[#263754] flex items-center justify-between">
            <h3 className="text-sm font-bold flex items-center gap-1.5">
              <Flame className="w-4 h-4 text-[#FACC15]" /> Partnerships
            </h3>
            {analytics?.is_demo_data && (
              <span className="inline-flex items-center gap-1 text-[10px] text-[#FACC15]">
                <ShieldAlert className="w-3 h-3" /> Demo Data
              </span>
            )}
          </div>
          {partnerships.length === 0 ? (
            <div className="p-8 text-center text-xs text-[#A8B5CC]">No partnerships recorded yet.</div>
          ) : (
            <div className="p-4 space-y-2">
              {partnerships.map((p, idx) => (
                <div
                  key={idx}
                  className="flex items-center justify-between px-4 py-2.5 rounded-xl bg-[#050914] border border-[#263754] text-xs"
                >
                  <div>
                    <p className="font-bold text-white">
                      {p.batters.join(' & ')}
                      {p.active && <span className="ml-2 text-[#60A5FA] text-[10px] uppercase">Not Out</span>}
                    </p>
                    <p className="text-[11px] text-[#A8B5CC]">Wicket {p.wicket_number}</p>
                  </div>
                  <p className="font-display font-extrabold text-xl text-[#60A5FA] tabular-score">
                    {p.runs}
                    <span className="font-sans text-[11px] font-normal text-[#A8B5CC] ml-1">({p.balls}b)</span>
                  </p>
                </div>
              ))}
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
