import React, { useEffect, useState } from 'react';
import { CheckCircle2, Clock, Lock, Loader2, Target } from 'lucide-react';
import { getApiError, predictionApi } from '../api/client';
import { useAuth } from '../context/AuthContext';
import { useMatch } from '../context/MatchContext';

const BUCKETS = [
  { id: '0-5', label: '0–5 runs', hint: 'Quiet / tight over' },
  { id: '6-10', label: '6–10 runs', hint: 'Steady scoring over' },
  { id: '11+', label: '11+ runs', hint: 'Big hitting over' },
];

export function PredictionPanel({ compact = false }) {
  const { isAuthenticated, openAuthModal } = useAuth();
  const { matchId, matchDetail, latestBallSeq, refreshLeaderboard } = useMatch();

  const [selectedBucket, setSelectedBucket] = useState('6-10');
  const [targetOver, setTargetOver] = useState(0);
  const [myPredictions, setMyPredictions] = useState([]);
  const [submitting, setSubmitting] = useState(false);
  const [feedback, setFeedback] = useState(null);

  const currentInnings = matchDetail?.current_innings || 1;
  const nextOpenOver =
    matchDetail?.next_predictable_over != null
      ? matchDetail.next_predictable_over
      : (matchDetail?.completed_overs ?? 0) + 1;

  useEffect(() => {
    setTargetOver(nextOpenOver);
  }, [nextOpenOver, currentInnings]);

  const loadMine = async () => {
    if (!isAuthenticated) {
      setMyPredictions([]);
      return;
    }
    try {
      const data = await predictionApi.mine(matchId);
      setMyPredictions(data.predictions || []);
    } catch {
      // ignore
    }
  };

  useEffect(() => {
    loadMine();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [isAuthenticated, matchId, latestBallSeq]);

  const alreadyPredictedForTarget = myPredictions.find(
    (p) =>
      p.innings === currentInnings &&
      p.over === Number(targetOver) &&
      p.cycle === (matchDetail?.current_cycle || 1)
  );

  const handleSubmit = async (e) => {
    e.preventDefault();
    if (!isAuthenticated) {
      openAuthModal('login');
      return;
    }
    setSubmitting(true);
    setFeedback(null);
    try {
      await predictionApi.submit(matchId, {
        innings: currentInnings,
        over: Number(targetOver),
        bucket: selectedBucket,
      });
      setFeedback({ type: 'success', text: `Prediction locked for Innings ${currentInnings}, Over ${targetOver}: ${selectedBucket} runs!` });
      await loadMine();
      await refreshLeaderboard(matchId);
    } catch (err) {
      setFeedback({ type: 'error', text: getApiError(err, 'Could not submit prediction.') });
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="space-y-5">
      <div className="bg-[#182438] border border-[#24344F] rounded-2xl p-5">
        <div className="flex items-center justify-between gap-3 mb-4">
          <div className="flex items-center gap-2.5">
            <div className="w-9 h-9 rounded-xl bg-[#00D084]/15 text-[#00D084] flex items-center justify-center">
              <Target className="w-5 h-5" />
            </div>
            <div>
              <h3 className="text-base font-bold">Predict Over Runs</h3>
              <p className="text-xs text-[#9CA3AF]">Exact: 10 pts • Adjacent: 3 pts • Miss: 0 pts</p>
            </div>
          </div>
          <span className="text-xs px-2.5 py-1 rounded-full bg-[#0B1220] border border-[#24344F] text-[#00D084] font-semibold">
            Inn {currentInnings} • Over {targetOver}
          </span>
        </div>

        <form onSubmit={handleSubmit} className="space-y-4">
          {!compact && (
            <div className="flex items-center gap-3">
              <label className="text-xs font-medium text-[#9CA3AF]">Target Over (0-based):</label>
              <input
                type="number"
                min={nextOpenOver}
                max={Math.max(nextOpenOver, (matchDetail?.overs_limit || 20) - 1)}
                value={targetOver}
                onChange={(e) => setTargetOver(Number(e.target.value))}
                className="w-24 px-3 py-1.5 rounded-lg bg-[#0B1220] border border-[#24344F] text-sm font-bold focus:border-[#00D084] focus:outline-none"
              />
              <span className="text-[11px] text-[#9CA3AF]">Next open over: {nextOpenOver}</span>
            </div>
          )}

          <div className="grid grid-cols-3 gap-3">
            {BUCKETS.map((b) => {
              const active = selectedBucket === b.id;
              return (
                <button
                  type="button"
                  key={b.id}
                  disabled={Boolean(alreadyPredictedForTarget)}
                  onClick={() => setSelectedBucket(b.id)}
                  className={`p-3.5 rounded-xl border text-left transition disabled:opacity-60 ${
                    active
                      ? 'bg-[#00D084]/15 border-[#00D084] text-white'
                      : 'bg-[#0B1220]/70 border-[#24344F] text-gray-300 hover:border-[#00D084]/40'
                  }`}
                >
                  <p className={`text-sm font-extrabold ${active ? 'text-[#00D084]' : 'text-white'}`}>
                    {b.label}
                  </p>
                  {!compact && <p className="text-[11px] text-[#9CA3AF] mt-1">{b.hint}</p>}
                </button>
              );
            })}
          </div>

          {alreadyPredictedForTarget ? (
            <div className="flex items-center gap-2 px-3.5 py-2.5 rounded-xl bg-[#00D084]/10 border border-[#00D084]/30 text-xs text-[#00D084]">
              <Lock className="w-4 h-4 shrink-0" />
              <span>
                You predicted <strong>{alreadyPredictedForTarget.bucket}</strong> for Inn {alreadyPredictedForTarget.innings} Over {alreadyPredictedForTarget.over} ({alreadyPredictedForTarget.status}).
              </span>
            </div>
          ) : (
            <button
              type="submit"
              disabled={submitting || matchDetail?.status === 'completed'}
              className="w-full py-2.5 rounded-xl bg-[#00D084] hover:bg-[#00A86B] text-[#0B1220] font-bold text-sm transition flex items-center justify-center gap-2 disabled:opacity-60"
            >
              {submitting && <Loader2 className="w-4 h-4 animate-spin" />}
              {isAuthenticated ? 'Submit Prediction' : 'Sign In to Predict'}
            </button>
          )}

          {feedback && (
            <div
              className={`px-3.5 py-2 rounded-xl text-xs border ${
                feedback.type === 'success'
                  ? 'bg-[#00D084]/15 border-[#00D084]/40 text-[#00D084]'
                  : 'bg-[#EF4444]/15 border-[#EF4444]/40 text-[#FCA5A5]'
              }`}
            >
              {feedback.text}
            </div>
          )}
        </form>
      </div>

      {!compact && (
        <div className="bg-[#182438] border border-[#24344F] rounded-2xl overflow-hidden">
          <div className="px-5 py-3.5 border-b border-[#24344F]">
            <h3 className="text-sm font-bold">Your Prediction History</h3>
          </div>
          {!isAuthenticated ? (
            <div className="p-6 text-center text-sm text-[#9CA3AF]">
              Sign in to track your predictions and points.
            </div>
          ) : myPredictions.length === 0 ? (
            <div className="p-6 text-center text-sm text-[#9CA3AF]">
              No predictions submitted yet. Pick your first over above!
            </div>
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full text-sm">
                <thead>
                  <tr className="text-[11px] uppercase tracking-wider text-[#9CA3AF] bg-[#121C2D]">
                    <th className="text-left py-2.5 px-4">Inn / Over</th>
                    <th className="text-left py-2.5 px-3">Predicted</th>
                    <th className="text-left py-2.5 px-3">Actual</th>
                    <th className="text-left py-2.5 px-3">Status</th>
                    <th className="text-right py-2.5 px-4">Points</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[#1F2F49]">
                  {myPredictions.map((p) => (
                    <tr key={p.id}>
                      <td className="py-2.5 px-4 font-semibold">
                        Inn {p.innings} • Over {p.over}
                      </td>
                      <td className="py-2.5 px-3">
                        <span className="px-2 py-0.5 rounded-md bg-[#0B1220] border border-[#24344F] text-xs font-bold">
                          {p.bucket}
                        </span>
                      </td>
                      <td className="py-2.5 px-3 text-xs text-[#9CA3AF]">
                        {p.actual_runs != null ? `${p.actual_runs} runs (${p.actual_bucket})` : '—'}
                      </td>
                      <td className="py-2.5 px-3">
                        <span
                          className={`inline-flex items-center gap-1 text-xs font-medium capitalize ${
                            p.status === 'settled'
                              ? 'text-[#00D084]'
                              : p.status === 'locked'
                              ? 'text-[#FACC15]'
                              : 'text-[#9CA3AF]'
                          }`}
                        >
                          {p.status === 'settled' ? (
                            <CheckCircle2 className="w-3.5 h-3.5" />
                          ) : p.status === 'locked' ? (
                            <Lock className="w-3.5 h-3.5" />
                          ) : (
                            <Clock className="w-3.5 h-3.5" />
                          )}
                          {p.status}
                        </span>
                      </td>
                      <td className="py-2.5 px-4 text-right font-extrabold text-[#00D084]">
                        {p.points != null ? `+${p.points}` : '—'}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>
      )}
    </div>
  );
}
