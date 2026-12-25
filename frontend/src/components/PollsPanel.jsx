import React, { useState } from 'react';
import { BarChart3, CheckCircle2, Loader2, Lock, PlusCircle } from 'lucide-react';
import { getApiError, pollApi } from '../api/client';
import { useAuth } from '../context/AuthContext';
import { useMatch } from '../context/MatchContext';

export function PollsPanel() {
  const { isAuthenticated, isAdmin, openAuthModal } = useAuth();
  const { matchId, polls, refreshPolls } = useMatch();

  const [votingId, setVotingId] = useState(null);
  const [error, setError] = useState('');
  const [showCreate, setShowCreate] = useState(false);
  const [newQuestion, setNewQuestion] = useState('');
  const [newOptions, setNewOptions] = useState('Option A, Option B');

  const handleVote = async (pollId, optionId) => {
    if (!isAuthenticated) {
      openAuthModal('login');
      return;
    }
    setVotingId(pollId);
    setError('');
    try {
      await pollApi.vote(pollId, optionId);
      await refreshPolls(matchId);
    } catch (err) {
      setError(getApiError(err, 'Could not submit vote.'));
    } finally {
      setVotingId(null);
    }
  };

  const handleCreate = async (e) => {
    e.preventDefault();
    setError('');
    const opts = newOptions.split(',').map((s) => s.trim()).filter(Boolean);
    try {
      await pollApi.create(matchId, { question: newQuestion, options: opts, poll_type: 'custom' });
      setNewQuestion('');
      setNewOptions('Option A, Option B');
      setShowCreate(false);
      await refreshPolls(matchId);
    } catch (err) {
      setError(getApiError(err, 'Failed to create poll.'));
    }
  };

  const handleClose = async (pollId) => {
    try {
      await pollApi.close(pollId);
      await refreshPolls(matchId);
    } catch (err) {
      setError(getApiError(err, 'Failed to close poll.'));
    }
  };

  return (
    <div className="space-y-4">
      <div className="flex items-center justify-between gap-2">
        <div className="flex items-center gap-2">
          <BarChart3 className="w-5 h-5 text-[#60A5FA]" />
          <h3 className="text-base font-bold text-[#F8FAFC]">Live Fan Polls</h3>
        </div>
        {isAdmin && (
          <button
            onClick={() => setShowCreate((v) => !v)}
            className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-[#FACC15]/15 border border-[#FACC15]/40 text-[#FACC15] text-xs font-bold"
          >
            <PlusCircle className="w-3.5 h-3.5" /> New Poll
          </button>
        )}
      </div>

      {showCreate && isAdmin && (
        <form onSubmit={handleCreate} className="bg-[#101D35] border border-[#263754] rounded-2xl p-4 space-y-3">
          <input
            type="text"
            required
            value={newQuestion}
            onChange={(e) => setNewQuestion(e.target.value)}
            placeholder="Poll question..."
            className="w-full px-3 py-2 rounded-lg bg-[#050914] border border-[#263754] text-sm focus:border-[#60A5FA] focus:outline-none"
          />
          <input
            type="text"
            required
            value={newOptions}
            onChange={(e) => setNewOptions(e.target.value)}
            placeholder="Comma-separated options (2-6)"
            className="w-full px-3 py-2 rounded-lg bg-[#050914] border border-[#263754] text-sm focus:border-[#60A5FA] focus:outline-none"
          />
          <button type="submit" className="px-4 py-2 rounded-lg bg-[#1769FF] text-white text-xs font-bold">
            Create Poll
          </button>
        </form>
      )}

      {error && (
        <div className="px-3.5 py-2 rounded-xl bg-[#EF4444]/15 border border-[#EF4444]/40 text-xs text-[#FCA5A5]">
          {error}
        </div>
      )}

      <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
        {polls.map((poll) => {
          const voted = poll.user_voted_option_id != null;
          const closed = poll.status !== 'open';
          return (
            <div key={poll.id} className="ott-card rounded-2xl p-4 space-y-3">
              <div className="flex items-start justify-between gap-2">
                <div>
                  <h4 className="text-sm font-bold text-[#F8FAFC]">{poll.question}</h4>
                  <p className="text-[11px] text-[#A8B5CC] mt-0.5">{poll.total_votes} total votes</p>
                </div>
                <div className="flex items-center gap-1.5 shrink-0">
                  <span
                    className={`text-[10px] font-bold px-2 py-0.5 rounded-full border ${
                      closed
                        ? 'bg-[#EF4444]/15 text-[#FCA5A5] border-[#EF4444]/30'
                        : 'bg-[#1769FF]/20 text-[#60A5FA] border-[#60A5FA]/30'
                    }`}
                  >
                    {closed ? 'CLOSED' : 'OPEN'}
                  </span>
                  {isAdmin && !closed && (
                    <button
                      onClick={() => handleClose(poll.id)}
                      className="text-[10px] text-[#A8B5CC] hover:text-[#EF4444]"
                      title="Close poll"
                    >
                      <Lock className="w-3.5 h-3.5" />
                    </button>
                  )}
                </div>
              </div>

              <div className="space-y-2">
                {poll.options.map((opt) => {
                  const isMine = poll.user_voted_option_id === opt.id;
                  return (
                    <button
                      key={opt.id}
                      disabled={closed || voted || votingId === poll.id}
                      onClick={() => handleVote(poll.id, opt.id)}
                      className={`w-full relative overflow-hidden rounded-xl border px-3 py-2.5 text-left text-xs transition ${
                        isMine
                          ? 'border-[#60A5FA] bg-[#1769FF]/15'
                          : 'border-[#263754] bg-[#050914]/70 hover:border-[#60A5FA]/50'
                      } disabled:cursor-default`}
                    >
                      <div
                        className="absolute inset-y-0 left-0 bg-[#1769FF]/20 transition-all duration-300"
                        style={{ width: `${opt.percentage || 0}%` }}
                      />
                      <div className="relative flex items-center justify-between gap-2">
                        <span className="font-semibold text-[#F8FAFC] flex items-center gap-1.5">
                          {isMine && <CheckCircle2 className="w-3.5 h-3.5 text-[#60A5FA]" />}
                          {opt.label}
                        </span>
                        <span className="text-[#A8B5CC] font-bold">
                          {votingId === poll.id ? <Loader2 className="w-3 h-3 animate-spin" /> : `${opt.percentage}%`}
                        </span>
                      </div>
                    </button>
                  );
                })}
              </div>
            </div>
          );
        })}
      </div>
    </div>
  );
}
