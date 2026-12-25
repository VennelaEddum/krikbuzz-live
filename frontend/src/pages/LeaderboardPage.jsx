import React, { useEffect } from 'react';
import { RefreshCw } from 'lucide-react';
import { useMatch } from '../context/MatchContext';
import { LeaderboardPodium } from '../components/LeaderboardPodium';

export function LeaderboardPage() {
  const { matchId, leaderboard, refreshLeaderboard } = useMatch();

  useEffect(() => {
    refreshLeaderboard(matchId);
  }, [matchId, refreshLeaderboard]);

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between gap-3">
        <div>
          <h2 className="text-2xl font-extrabold tracking-tight">Leaderboard</h2>
          <p className="text-sm text-[#A8B5CC] mt-1">
            Live prediction rankings updated automatically after every completed over.
          </p>
        </div>
        <button
          onClick={() => refreshLeaderboard(matchId)}
          className="inline-flex items-center gap-2 px-3.5 py-2 rounded-xl bg-[#101D35] hover:bg-[#263754] border border-[#263754] text-xs font-semibold transition"
        >
          <RefreshCw className="w-3.5 h-3.5 text-[#60A5FA]" />
          Refresh
        </button>
      </div>

      <LeaderboardPodium entries={leaderboard} />
    </div>
  );
}
