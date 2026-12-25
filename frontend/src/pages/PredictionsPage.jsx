import React from 'react';
import { useMatch } from '../context/MatchContext';
import { PredictionPanel } from '../components/PredictionPanel';
import { ScoreboardCard } from '../components/ScoreboardCard';

export function PredictionsPage() {
  const { matchDetail, recentBalls } = useMatch();

  return (
    <div className="space-y-6">
      <div>
        <h2 className="text-2xl font-extrabold tracking-tight">Over Predictions</h2>
        <p className="text-sm text-[#A8B5CC] mt-1">
          Predict total runs in upcoming overs before they start. One prediction per over — automatically locked when the first ball is bowled.
        </p>
      </div>

      <ScoreboardCard match={matchDetail} recentBalls={recentBalls} compact />
      <PredictionPanel />
    </div>
  );
}
