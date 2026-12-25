import React, { useEffect, useRef, useState } from 'react';
import { Bot, Database, Loader2, Send, Sparkles, User } from 'lucide-react';
import { askApi, getApiError } from '../api/client';
import { useAuth } from '../context/AuthContext';
import { useMatch } from '../context/MatchContext';

const SUGGESTED_QUESTIONS = [
  'Who is the top scorer?',
  'How many runs has Team A scored?',
  'Who has taken the most wickets?',
  'What is the current run rate?',
  'How many sixes have been hit?',
  'What happened in the last over?',
  'Who is batting currently?',
];

export function AskAIPage() {
  const { isAuthenticated, openAuthModal } = useAuth();
  const { matchId, matchDetail } = useMatch();

  const [messages, setMessages] = useState([
    {
      role: 'assistant',
      text: 'Hi! I am Krikbuzz Live AI. Ask me anything about the live match — my answers are grounded strictly in the stored ball-by-ball database.',
      source: 'system',
    },
  ]);
  const [question, setQuestion] = useState('');
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');
  const endRef = useRef(null);

  useEffect(() => {
    endRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [messages, loading]);

  useEffect(() => {
    if (!isAuthenticated) return;
    askApi
      .history(matchId)
      .then((data) => {
        if (!data.history?.length) return;
        const restored = [
          {
            role: 'assistant',
            text: 'Welcome back! Here is your recent match Q&A history.',
            source: 'system',
          },
        ];
        for (const item of data.history) {
          restored.push({ role: 'user', text: item.question });
          restored.push({ role: 'assistant', text: item.answer, source: item.source });
        }
        setMessages(restored);
      })
      .catch(() => {});
  }, [isAuthenticated, matchId]);

  const askQuestion = async (qText) => {
    const trimmed = qText.trim();
    if (!trimmed) return;
    if (!isAuthenticated) {
      openAuthModal('login');
      return;
    }
    setError('');
    setMessages((prev) => [...prev, { role: 'user', text: trimmed }]);
    setQuestion('');
    setLoading(true);
    try {
      const res = await askApi.ask(matchId, trimmed);
      setMessages((prev) => [
        ...prev,
        { role: 'assistant', text: res.answer, source: res.source || 'database' },
      ]);
    } catch (err) {
      setError(getApiError(err, 'Failed to get AI response.'));
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-2xl font-extrabold tracking-tight flex items-center gap-2">
            <Bot className="w-6 h-6 text-[#00D084]" /> Ask the Match
          </h2>
          <p className="text-sm text-[#9CA3AF] mt-1">
            Grounded Q&A assistant backed by live PostgreSQL/SQLite match facts — never invents stats.
          </p>
        </div>
        {matchDetail && (
          <div className="px-3.5 py-1.5 rounded-full bg-[#182438] border border-[#24344F] text-xs font-semibold">
            {matchDetail.team_a_short} vs {matchDetail.team_b_short}:{' '}
            <span className="text-[#00D084]">
              {matchDetail.total_runs}/{matchDetail.total_wickets} ({matchDetail.overs})
            </span>
          </div>
        )}
      </div>

      {/* Suggested prompts */}
      <div className="flex flex-wrap gap-2">
        {SUGGESTED_QUESTIONS.map((q) => (
          <button
            key={q}
            onClick={() => askQuestion(q)}
            disabled={loading}
            className="px-3 py-1.5 rounded-full bg-[#182438] hover:bg-[#1F2F49] border border-[#24344F] hover:border-[#00D084]/40 text-xs text-gray-200 transition disabled:opacity-50"
          >
            {q}
          </button>
        ))}
      </div>

      {/* Chat container */}
      <div className="bg-[#182438] border border-[#24344F] rounded-2xl flex flex-col h-[500px] overflow-hidden">
        <div className="flex-1 overflow-y-auto p-5 space-y-4">
          {messages.map((m, idx) => {
            const isUser = m.role === 'user';
            return (
              <div key={idx} className={`flex items-start gap-3 ${isUser ? 'justify-end' : ''}`}>
                {!isUser && (
                  <div className="w-8 h-8 rounded-xl bg-[#00D084]/15 text-[#00D084] flex items-center justify-center shrink-0">
                    <Sparkles className="w-4 h-4" />
                  </div>
                )}
                <div
                  className={`max-w-[82%] px-4 py-3 rounded-2xl text-sm leading-relaxed ${
                    isUser
                      ? 'bg-[#00D084] text-[#0B1220] font-medium rounded-tr-sm'
                      : 'bg-[#0B1220] border border-[#24344F] text-gray-100 rounded-tl-sm'
                  }`}
                >
                  <p>{m.text}</p>
                  {!isUser && m.source && m.source !== 'system' && (
                    <p className="text-[10px] text-[#9CA3AF] mt-1.5 flex items-center gap-1">
                      <Database className="w-3 h-3 text-[#00D084]" />
                      Source: {m.source.replace(/_/g, ' ')}
                    </p>
                  )}
                </div>
                {isUser && (
                  <div className="w-8 h-8 rounded-xl bg-[#1F2F49] text-white flex items-center justify-center shrink-0">
                    <User className="w-4 h-4" />
                  </div>
                )}
              </div>
            );
          })}

          {loading && (
            <div className="flex items-center gap-3">
              <div className="w-8 h-8 rounded-xl bg-[#00D084]/15 text-[#00D084] flex items-center justify-center shrink-0">
                <Loader2 className="w-4 h-4 animate-spin" />
              </div>
              <div className="px-4 py-3 rounded-2xl bg-[#0B1220] border border-[#24344F] text-xs text-[#9CA3AF]">
                Retrieving live match facts and generating answer...
              </div>
            </div>
          )}
          <div ref={endRef} />
        </div>

        <div className="p-4 border-t border-[#24344F] bg-[#121C2D] space-y-2">
          {error && (
            <div className="px-3 py-1.5 rounded-lg bg-[#EF4444]/15 border border-[#EF4444]/40 text-xs text-[#FCA5A5]">
              {error}
            </div>
          )}
          <form
            onSubmit={(e) => {
              e.preventDefault();
              askQuestion(question);
            }}
            className="flex items-center gap-2"
          >
            <input
              type="text"
              value={question}
              onChange={(e) => setQuestion(e.target.value)}
              placeholder={isAuthenticated ? 'Ask about scores, top scorer, last over...' : 'Sign in to ask the AI assistant'}
              className="flex-1 px-4 py-2.5 rounded-xl bg-[#0B1220] border border-[#24344F] focus:border-[#00D084] focus:outline-none text-sm"
            />
            <button
              type="submit"
              disabled={loading}
              className="px-4 py-2.5 rounded-xl bg-[#00D084] hover:bg-[#00A86B] text-[#0B1220] font-bold text-sm flex items-center gap-1.5 transition disabled:opacity-60"
            >
              <Send className="w-4 h-4" />
              Ask
            </button>
          </form>
        </div>
      </div>
    </div>
  );
}
