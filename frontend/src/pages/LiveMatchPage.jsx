import React, { useState } from 'react';
import { Loader2, Play, ShieldAlert } from 'lucide-react';
import { getApiError, matchApi } from '../api/client';
import { useAuth } from '../context/AuthContext';
import { useMatch } from '../context/MatchContext';
import { ScoreboardCard } from '../components/ScoreboardCard';
import { BattingBowlingTables } from '../components/BattingBowlingTables';
import { BallByBallFeed } from '../components/BallByBallFeed';
import { ChatRoom } from '../components/ChatRoom';
import { LoadingState } from '../components/LoadingState';

export function LiveMatchPage() {
  const { isAdmin } = useAuth();
  const { matchId, matches, setMatchId, matchDetail, balls, recentBalls, loading, error, wsStatus } = useMatch();

  const [simulating, setSimulating] = useState(false);
  const [simNotice, setSimNotice] = useState('');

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

  if (loading && !matchDetail) return <LoadingState label="Loading live match centre..." />;

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-2xl font-extrabold tracking-tight">Live Match Centre</h2>
          <p className="text-xs text-[#9CA3AF] mt-1">
            WebSocket status: <span className={wsStatus === 'live' ? 'text-[#00D084] font-semibold' : 'text-[#FACC15] font-semibold'}>{wsStatus}</span>
            {' '}• Auto-reconnecting with gapless replay
          </p>
        </div>

        <div className="flex items-center gap-2.5 flex-wrap">
          {matches.length > 1 && (
            <select
              value={matchId}
              onChange={(e) => setMatchId(e.target.value)}
              className="px-3 py-2 rounded-xl bg-[#182438] border border-[#24344F] text-sm"
            >
              {matches.map((m) => (
                <option key={m.id} value={m.id}>
                  {m.team_a_short} vs {m.team_b_short} ({m.id})
                </option>
              ))}
            </select>
          )}
          {isAdmin && (
            <button
              onClick={handleAdminSimulate}
              disabled={simulating}
              className="inline-flex items-center gap-2 px-3.5 py-2 rounded-xl bg-[#FACC15] hover:bg-yellow-300 text-[#0B1220] text-xs font-bold transition disabled:opacity-60"
            >
              {simulating ? <Loader2 className="w-3.5 h-3.5 animate-spin" /> : <Play className="w-3.5 h-3.5" />}
              Admin: Simulate Ball
            </button>
          )}
        </div>
      </div>

      {simNotice && (
        <div className="px-4 py-2 rounded-xl bg-[#182438] border border-[#24344F] text-xs text-[#00D084] flex items-center gap-2">
          <ShieldAlert className="w-4 h-4" /> {simNotice}
        </div>
      )}

      {error && (
        <div className="px-4 py-3 rounded-xl bg-[#EF4444]/15 border border-[#EF4444]/40 text-sm text-[#FCA5A5]">
          {error}
        </div>
      )}

      <ScoreboardCard match={matchDetail} recentBalls={recentBalls} />
      <BattingBowlingTables match={matchDetail} />

      <div className="grid grid-cols-1 xl:grid-cols-12 gap-6">
        <div className="xl:col-span-7">
          <BallByBallFeed balls={balls} maxItems={60} />
        </div>
        <div className="xl:col-span-5">
          <ChatRoom />
        </div>
      </div>
    </div>
  );
}
