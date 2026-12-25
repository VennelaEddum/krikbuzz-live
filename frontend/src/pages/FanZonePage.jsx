import React from 'react';
import { useMatch } from '../context/MatchContext';
import { ChatRoom } from '../components/ChatRoom';
import { ScoreboardCard } from '../components/ScoreboardCard';

export function FanZonePage() {
  const { matchDetail, recentBalls } = useMatch();

  return (
    <div className="space-y-6">
      <div>
        <h2 className="text-2xl font-extrabold tracking-tight">Fan Zone</h2>
        <p className="text-sm text-[#9CA3AF] mt-1">
          Celebrate boundaries, debate tactics, and connect live with cricket fans. AI moderation keeps the room respectful.
        </p>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
        <div className="lg:col-span-7">
          <ChatRoom />
        </div>
        <div className="lg:col-span-5 space-y-4">
          <ScoreboardCard match={matchDetail} recentBalls={recentBalls} compact />
          <div className="bg-[#182438] border border-[#24344F] rounded-2xl p-5 space-y-2.5 text-sm">
            <h3 className="font-bold text-white">Chat Guidelines</h3>
            <ul className="space-y-1.5 text-xs text-[#9CA3AF] list-disc list-inside">
              <li>Maximum 5 messages per user in any 10-second window.</li>
              <li>All messages are screened by AI moderation before delivery.</li>
              <li>Abusive, hateful, threatening, or spam messages are blocked (HTTP 422).</li>
              <li>Keep the banter spirited and respectful!</li>
            </ul>
          </div>
        </div>
      </div>
    </div>
  );
}
