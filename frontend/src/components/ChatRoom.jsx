import React, { useEffect, useRef, useState } from 'react';
import { Loader2, MessageSquare, Send, ShieldCheck } from 'lucide-react';
import { chatApi, getApiError } from '../api/client';
import { useAuth } from '../context/AuthContext';
import { useMatch } from '../context/MatchContext';

export function ChatRoom() {
  const { isAuthenticated, user, openAuthModal } = useAuth();
  const { matchId, chatMessages } = useMatch();

  const [text, setText] = useState('');
  const [sending, setSending] = useState(false);
  const [error, setError] = useState('');
  const endRef = useRef(null);

  useEffect(() => {
    endRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [chatMessages.length]);

  const handleSend = async (e) => {
    e.preventDefault();
    if (!isAuthenticated) {
      openAuthModal('login');
      return;
    }
    const cleaned = text.trim();
    if (!cleaned) return;
    setSending(true);
    setError('');
    try {
      await chatApi.send(matchId, cleaned);
      setText('');
    } catch (err) {
      setError(getApiError(err, 'Message could not be sent.'));
    } finally {
      setSending(false);
    }
  };

  return (
    <div className="ott-card rounded-2xl flex flex-col h-[560px] overflow-hidden">
      <div className="px-5 py-3.5 border-b border-[#263754] flex items-center justify-between">
        <div className="flex items-center gap-2">
          <MessageSquare className="w-4 h-4 text-[#60A5FA]" />
          <h3 className="text-xs font-extrabold uppercase tracking-wider text-white">Live Fan Chat</h3>
        </div>
        <span className="inline-flex items-center gap-1 text-[10px] font-semibold text-[#60A5FA]">
          <ShieldCheck className="w-3.5 h-3.5" /> AI Moderated
        </span>
      </div>

      <div className="flex-1 overflow-y-auto p-4 space-y-3">
        {chatMessages.length === 0 && (
          <div className="h-full flex items-center justify-center text-sm text-[#A8B5CC]">
            Be the first fan to cheer in the chat room!
          </div>
        )}
        {chatMessages.map((m) => {
          const mine = user && m.user_id === user.id;
          const time = m.created_at
            ? new Date(m.created_at).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })
            : '';
          return (
            <div key={m.id} className={`flex flex-col ${mine ? 'items-end' : 'items-start'}`}>
              <div className="flex items-center gap-2 text-[11px] text-[#A8B5CC] mb-1 px-1">
                <span className={`font-semibold ${mine ? 'text-[#60A5FA]' : 'text-gray-300'}`}>
                  {m.username}
                </span>
                <span>{time}</span>
              </div>
              <div
                className={`max-w-[82%] px-3.5 py-2 rounded-2xl text-sm break-words ${
                  mine
                    ? 'bg-[#1769FF] text-white font-medium rounded-br-sm'
                    : 'bg-[#050914] border border-[#263754] text-gray-100 rounded-bl-sm'
                }`}
              >
                {m.text}
              </div>
            </div>
          );
        })}
        <div ref={endRef} />
      </div>

      <div className="p-3.5 border-t border-[#263754] bg-[#080F20] space-y-2">
        {error && (
          <div className="px-3 py-1.5 rounded-lg bg-[#EF4444]/15 border border-[#EF4444]/40 text-xs text-[#FCA5A5]">
            {error}
          </div>
        )}
        <form onSubmit={handleSend} className="flex items-center gap-2">
          <input
            type="text"
            maxLength={500}
            value={text}
            onChange={(e) => setText(e.target.value)}
            placeholder={isAuthenticated ? 'Cheer for your team...' : 'Sign in to join the live chat'}
            className="flex-1 px-3.5 py-2.5 rounded-xl bg-[#050914] border border-[#263754] focus:border-[#60A5FA] focus:outline-none text-sm"
          />
          <button
            type="submit"
            disabled={sending}
            className="px-4 py-2.5 rounded-xl bg-[#1769FF] hover:bg-[#3B82F6] text-white font-bold text-sm flex items-center gap-1.5 transition disabled:opacity-60"
          >
            {sending ? <Loader2 className="w-4 h-4 animate-spin" /> : <Send className="w-4 h-4" />}
            <span className="hidden sm:inline">Send</span>
          </button>
        </form>
      </div>
    </div>
  );
}
