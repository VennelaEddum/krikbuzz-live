import React, { useState } from 'react';
import { FileText, Loader2, Sparkles } from 'lucide-react';
import { getApiError, summaryApi } from '../api/client';
import { useAuth } from '../context/AuthContext';
import { useMatch } from '../context/MatchContext';

export function MatchSummaryPanel() {
  const { isAuthenticated, openAuthModal } = useAuth();
  const { matchId, matchDetail, summaries, refreshSummaries } = useMatch();
  const [generating, setGenerating] = useState(false);
  const [error, setError] = useState('');

  const handleGenerate = async () => {
    if (!isAuthenticated) {
      openAuthModal('login');
      return;
    }
    setGenerating(true);
    setError('');
    try {
      await summaryApi.generate(matchId, {
        summary_type: matchDetail?.status === 'completed' ? 'final' : 'innings',
        innings: matchDetail?.current_innings || 1,
        over_number: -1,
        force_refresh: true,
      });
      await refreshSummaries(matchId);
    } catch (err) {
      setError(getApiError(err, 'Could not generate match summary.'));
    } finally {
      setGenerating(false);
    }
  };

  return (
    <div className="ott-card rounded-2xl overflow-hidden">
      <div className="px-5 py-3.5 border-b border-[#263754] flex items-center justify-between gap-2">
        <div className="flex items-center gap-2">
          <FileText className="w-4 h-4 text-[#60A5FA]" />
          <h3 className="text-sm font-bold text-[#F8FAFC]">Match Summaries & Turning Points</h3>
        </div>
        <button
          onClick={handleGenerate}
          disabled={generating}
          className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-[#1769FF]/20 hover:bg-[#60A5FA]/25 border border-[#60A5FA]/40 text-[#60A5FA] text-xs font-bold transition disabled:opacity-50"
        >
          {generating ? <Loader2 className="w-3.5 h-3.5 animate-spin" /> : <Sparkles className="w-3.5 h-3.5" />}
          Refresh Summary
        </button>
      </div>

      {error && (
        <div className="mx-5 mt-3 px-3 py-2 rounded-lg bg-[#EF4444]/15 border border-[#EF4444]/40 text-xs text-[#FCA5A5]">
          {error}
        </div>
      )}

      <div className="divide-y divide-[#263754] max-h-[340px] overflow-y-auto">
        {summaries.length === 0 ? (
          <div className="p-8 text-center text-xs text-[#A8B5CC]">
            Summaries are generated automatically after every over, or click &quot;Refresh Summary&quot;.
          </div>
        ) : (
          summaries.map((s) => (
            <div key={s.id} className="p-4 space-y-1.5">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <p className="text-xs font-bold text-[#F8FAFC]">{s.title}</p>
                <span
                  className={`text-[10px] font-bold px-2 py-0.5 rounded-full border ${
                    s.is_ai_generated
                      ? 'bg-violet-500/15 text-violet-300 border-violet-500/40'
                      : 'bg-[#050914] text-[#A8B5CC] border-[#263754]'
                  }`}
                >
                  {s.is_ai_generated ? 'AI Generated (Gemini)' : 'Factual Summary'}
                </span>
              </div>
              <p className="text-xs text-gray-200 leading-relaxed">{s.narrative}</p>
              {Array.isArray(s.facts?.turning_points) && s.facts.turning_points.length > 0 && (
                <div className="pt-1 flex flex-wrap gap-1.5">
                  {s.facts.turning_points.slice(0, 3).map((tp, idx) => (
                    <span
                      key={idx}
                      className="text-[10px] px-2 py-0.5 rounded bg-[#FACC15]/10 text-[#FACC15] border border-[#FACC15]/30"
                    >
                      Ov {tp.over}: {tp.event} (±{tp.swing_pct}%)
                    </span>
                  ))}
                </div>
              )}
            </div>
          ))
        )}
      </div>
    </div>
  );
}
