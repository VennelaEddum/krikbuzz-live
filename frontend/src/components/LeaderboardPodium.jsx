import React from 'react';
import { Award, Trophy } from 'lucide-react';

export function LeaderboardPodium({ entries = [], compact = false }) {
  const top3 = entries.slice(0, 3);
  const podiumOrder = [top3[1], top3[0], top3[2]].filter(Boolean);

  return (
    <div className="space-y-5">
      {!compact && top3.length > 0 && (
        <div className="grid grid-cols-1 sm:grid-cols-3 gap-4 items-end">
          {podiumOrder.map((entry) => {
            const isFirst = entry.rank === 1;
            const ringColor = isFirst
              ? 'border-[#FACC15] bg-gradient-to-b from-[#FACC15]/15 to-[#101D35]'
              : entry.rank === 2
              ? 'border-gray-400/50 bg-[#101D35]'
              : 'border-amber-700/60 bg-[#101D35]';
            const badgeColor = isFirst
              ? 'bg-[#FACC15] text-[#050914]'
              : entry.rank === 2
              ? 'bg-gray-300 text-[#050914]'
              : 'bg-amber-600 text-white';

            return (
              <div
                key={entry.user_id}
                className={`rounded-2xl border p-5 text-center ${ringColor} ${isFirst ? 'sm:py-7' : ''}`}
              >
                <div className={`w-10 h-10 mx-auto rounded-full font-extrabold flex items-center justify-center ${badgeColor}`}>
                  {isFirst ? <Trophy className="w-5 h-5" /> : `#${entry.rank}`}
                </div>
                <p className="mt-3 font-bold text-base truncate">{entry.username}</p>
                <p className="text-2xl font-extrabold text-[#60A5FA] mt-1">{entry.total_points} pts</p>
                <p className="text-xs text-[#A8B5CC] mt-1">
                  {entry.correct_predictions} exact • {entry.accuracy}% accuracy
                </p>
              </div>
            );
          })}
        </div>
      )}

      <div className="ott-card rounded-2xl overflow-hidden">
        <div className="px-5 py-3.5 border-b border-[#263754] flex items-center justify-between">
          <div className="flex items-center gap-2">
            <Award className="w-4 h-4 text-[#FACC15]" />
            <h3 className="text-xs font-extrabold uppercase tracking-wider text-white">{compact ? 'Top Predictors' : 'Full Rankings'}</h3>
          </div>
          <span className="text-[11px] text-[#A8B5CC]">{entries.length} players</span>
        </div>

        {entries.length === 0 ? (
          <div className="p-8 text-center text-sm text-[#A8B5CC]">
            No predictions ranked yet. Submit a prediction to claim #1!
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead>
                <tr className="text-[11px] uppercase tracking-wider text-[#A8B5CC] bg-[#080F20]">
                  <th className="text-left py-2.5 px-4">Rank</th>
                  <th className="text-left py-2.5 px-3">Fan</th>
                  <th className="text-right py-2.5 px-3">Exact</th>
                  {!compact && <th className="text-right py-2.5 px-3">Accuracy</th>}
                  <th className="text-right py-2.5 px-4">Points</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[#263754]">
                {(compact ? entries.slice(0, 5) : entries).map((e) => (
                  <tr key={e.user_id} className="hover:bg-[#080F20]/50 transition">
                    <td className="py-2.5 px-4 font-bold text-[#FACC15]">#{e.rank}</td>
                    <td className="py-2.5 px-3 font-semibold">{e.username}</td>
                    <td className="py-2.5 px-3 text-right text-[#A8B5CC]">{e.correct_predictions}</td>
                    {!compact && <td className="py-2.5 px-3 text-right text-[#A8B5CC]">{e.accuracy}%</td>}
                    <td className="py-2.5 px-4 text-right font-extrabold text-[#60A5FA]">{e.total_points}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  );
}
