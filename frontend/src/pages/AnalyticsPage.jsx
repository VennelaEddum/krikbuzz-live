import React, { useEffect, useState } from 'react';
import { BarChart2, Flame, ShieldAlert, TrendingUp } from 'lucide-react';
import { matchApi } from '../api/client';
import { useMatch } from '../context/MatchContext';
import { HorizontalBarList, RunsPerOverChart, ScoreProgressionChart } from '../components/Charts';
import { WinProbabilityCard } from '../components/WinProbabilityCard';
import { LoadingState } from '../components/LoadingState';

export function AnalyticsPage() {
  const { matchId, analyticsTick, winProb } = useMatch();
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  useEffect(() => {
    let active = true;
    matchApi
      .analytics(matchId)
      .then((res) => {
        if (!active) return;
        setData(res);
        setError('');
      })
      .catch(() => {
        if (active) setError('Unable to load match analytics.');
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, [matchId, analyticsTick]);

  if (loading && !data) return <LoadingState label="Computing live cricket analytics..." />;

  const battingBars = (data?.batting_analytics || []).slice(0, 6).map((b) => ({
    label: b.name,
    value: b.runs,
    sub: `${b.balls}b • SR ${b.strike_rate}`,
  }));

  const bowlingBars = (data?.bowling_analytics || []).slice(0, 6).map((b) => ({
    label: b.name,
    value: b.wickets,
    sub: `${b.overs}ov • ${b.runs}r • Ec ${b.economy}`,
  }));

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-2xl font-extrabold tracking-tight flex items-center gap-2">
            <BarChart2 className="w-6 h-6 text-[#60A5FA]" /> Cricket Analytics
          </h2>
          <p className="text-sm text-[#A8B5CC] mt-1">
            Live batting, bowling, partnerships, and progression charts derived strictly from stored ball events.
          </p>
        </div>
        {data?.is_demo_data && (
          <span className="inline-flex items-center gap-1.5 px-3 py-1 rounded-full bg-[#FACC15]/15 border border-[#FACC15]/40 text-[#FACC15] text-xs font-bold">
            <ShieldAlert className="w-3.5 h-3.5" /> Demo Simulator Data
          </span>
        )}
      </div>

      {error && (
        <div className="px-4 py-3 rounded-xl bg-[#EF4444]/15 border border-[#EF4444]/40 text-sm text-[#FCA5A5]">
          {error}
        </div>
      )}

      <WinProbabilityCard winProb={winProb} />

      <div className="grid grid-cols-1 xl:grid-cols-2 gap-6">
        <div className="bg-[#101D35] border border-[#263754] rounded-2xl p-5 space-y-3">
          <div className="flex items-center justify-between">
            <h3 className="text-sm font-bold text-[#F8FAFC]">Runs Per Over</h3>
            <span className="text-[11px] text-[#A8B5CC]">Red dot = wicket fell</span>
          </div>
          <RunsPerOverChart data={data?.runs_per_over || []} />
        </div>

        <div className="bg-[#101D35] border border-[#263754] rounded-2xl p-5 space-y-3">
          <div className="flex items-center justify-between">
            <h3 className="text-sm font-bold text-[#F8FAFC] flex items-center gap-1.5">
              <TrendingUp className="w-4 h-4 text-[#60A5FA]" /> Score Progression
            </h3>
            <span className="text-[11px] text-[#A8B5CC]">
              CRR {Number(data?.run_rate || 0).toFixed(2)}
              {data?.required_run_rate != null ? ` • RRR ${Number(data.required_run_rate).toFixed(2)}` : ''}
            </span>
          </div>
          <ScoreProgressionChart data={data?.score_progression || []} />
        </div>
      </div>

      <div className="grid grid-cols-1 xl:grid-cols-2 gap-6">
        <div className="bg-[#101D35] border border-[#263754] rounded-2xl p-5 space-y-4">
          <h3 className="text-sm font-bold text-[#F8FAFC]">Batting Contribution</h3>
          <HorizontalBarList items={battingBars} subKey="sub" color="#1769FF" />
        </div>
        <div className="bg-[#101D35] border border-[#263754] rounded-2xl p-5 space-y-4">
          <h3 className="text-sm font-bold text-[#F8FAFC]">Bowling Wickets</h3>
          <HorizontalBarList items={bowlingBars} subKey="sub" color="#38BDF8" />
        </div>
      </div>

      {/* Batting Detailed Table */}
      <div className="bg-[#101D35] border border-[#263754] rounded-2xl overflow-hidden">
        <div className="px-5 py-3.5 border-b border-[#263754]">
          <h3 className="text-sm font-bold">Batting Analytics</h3>
        </div>
        <div className="overflow-x-auto">
          <table className="w-full text-sm">
            <thead>
              <tr className="text-[11px] uppercase text-[#A8B5CC] bg-[#050914]">
                <th className="text-left py-2.5 px-4">Batter</th>
                <th className="text-right py-2.5 px-3">Runs</th>
                <th className="text-right py-2.5 px-3">Balls</th>
                <th className="text-right py-2.5 px-3">SR</th>
                <th className="text-right py-2.5 px-3">4s</th>
                <th className="text-right py-2.5 px-3">6s</th>
                <th className="text-right py-2.5 px-4">Dot %</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[#263754]">
              {(data?.batting_analytics || []).map((b) => (
                <tr key={b.player_id}>
                  <td className="py-2.5 px-4 font-semibold">{b.name}</td>
                  <td className="py-2.5 px-3 text-right font-bold text-[#60A5FA]">{b.runs}</td>
                  <td className="py-2.5 px-3 text-right text-[#A8B5CC]">{b.balls}</td>
                  <td className="py-2.5 px-3 text-right">{Number(b.strike_rate).toFixed(1)}</td>
                  <td className="py-2.5 px-3 text-right text-[#A8B5CC]">{b.fours}</td>
                  <td className="py-2.5 px-3 text-right text-[#A8B5CC]">{b.sixes}</td>
                  <td className="py-2.5 px-4 text-right text-[#A8B5CC]">{b.dot_ball_pct}%</td>
                </tr>
              ))}
              {!(data?.batting_analytics?.length) && (
                <tr>
                  <td colSpan={7} className="py-8 text-center text-xs text-[#A8B5CC]">
                    No batting analytics recorded yet.
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
      </div>

      {/* Bowling Detailed Table */}
      <div className="bg-[#101D35] border border-[#263754] rounded-2xl overflow-hidden">
        <div className="px-5 py-3.5 border-b border-[#263754]">
          <h3 className="text-sm font-bold">Bowling Analytics (incl. Maidens)</h3>
        </div>
        <div className="overflow-x-auto">
          <table className="w-full text-sm">
            <thead>
              <tr className="text-[11px] uppercase text-[#A8B5CC] bg-[#050914]">
                <th className="text-left py-2.5 px-4">Bowler</th>
                <th className="text-right py-2.5 px-3">Overs</th>
                <th className="text-right py-2.5 px-3">Maidens</th>
                <th className="text-right py-2.5 px-3">Runs</th>
                <th className="text-right py-2.5 px-3">Wkts</th>
                <th className="text-right py-2.5 px-3">Dots</th>
                <th className="text-right py-2.5 px-4">Econ</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[#263754]">
              {(data?.bowling_analytics || []).map((bw) => (
                <tr key={bw.player_id}>
                  <td className="py-2.5 px-4 font-semibold">{bw.name}</td>
                  <td className="py-2.5 px-3 text-right text-[#A8B5CC]">{bw.overs}</td>
                  <td className="py-2.5 px-3 text-right text-[#FACC15] font-bold">{bw.maidens}</td>
                  <td className="py-2.5 px-3 text-right text-[#A8B5CC]">{bw.runs}</td>
                  <td className="py-2.5 px-3 text-right font-bold text-sky-400">{bw.wickets}</td>
                  <td className="py-2.5 px-3 text-right text-[#A8B5CC]">{bw.dots}</td>
                  <td className="py-2.5 px-4 text-right">{Number(bw.economy).toFixed(2)}</td>
                </tr>
              ))}
              {!(data?.bowling_analytics?.length) && (
                <tr>
                  <td colSpan={7} className="py-8 text-center text-xs text-[#A8B5CC]">
                    No bowling analytics recorded yet.
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
      </div>

      {/* Partnerships & Wickets Timeline */}
      <div className="grid grid-cols-1 xl:grid-cols-2 gap-6">
        <div className="bg-[#101D35] border border-[#263754] rounded-2xl p-5 space-y-3">
          <h3 className="text-sm font-bold flex items-center gap-1.5">
            <Flame className="w-4 h-4 text-[#FACC15]" /> Partnerships
          </h3>
          {(data?.partnerships || []).length === 0 ? (
            <p className="text-xs text-[#A8B5CC] py-4">No partnership data yet.</p>
          ) : (
            <div className="space-y-2">
              {data.partnerships.map((p, idx) => (
                <div key={idx} className="flex items-center justify-between px-3.5 py-2.5 rounded-xl bg-[#050914] border border-[#263754] text-xs">
                  <div>
                    <p className="font-semibold text-[#F8FAFC]">
                      {p.batters.join(' & ') || 'Partnership'}
                      {p.active && <span className="ml-2 text-[#60A5FA]">*active</span>}
                    </p>
                    <p className="text-[11px] text-[#A8B5CC]">Inn {p.innings} • Wicket {p.wicket_number}</p>
                  </div>
                  <p className="font-extrabold text-[#60A5FA]">
                    {p.runs} ({p.balls}b)
                  </p>
                </div>
              ))}
            </div>
          )}
        </div>

        <div className="bg-[#101D35] border border-[#263754] rounded-2xl p-5 space-y-3">
          <h3 className="text-sm font-bold text-[#EF4444]">Wickets Timeline</h3>
          {(data?.wickets_timeline || []).length === 0 ? (
            <p className="text-xs text-[#A8B5CC] py-4">No wickets fallen yet.</p>
          ) : (
            <div className="space-y-2">
              {data.wickets_timeline.map((w) => (
                <div key={w.seq} className="flex items-center justify-between px-3.5 py-2.5 rounded-xl bg-[#050914] border border-[#EF4444]/30 text-xs">
                  <div>
                    <p className="font-semibold text-[#F8FAFC]">{w.batter} ({w.wicket_type})</p>
                    <p className="text-[11px] text-[#A8B5CC]">b {w.bowler} • Inn {w.innings} Ov {w.over}</p>
                  </div>
                  <span className="font-extrabold text-[#EF4444]">{w.score}</span>
                </div>
              ))}
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
