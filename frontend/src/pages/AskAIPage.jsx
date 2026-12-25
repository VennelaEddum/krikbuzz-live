import React, { useEffect, useRef, useState } from 'react';
import { Bot, Database, Loader2, Mic, MicOff, Send, Sparkles, Square, User, Volume2 } from 'lucide-react';
import { askApi, getApiError } from '../api/client';
import { useAuth } from '../context/AuthContext';
import { useMatch } from '../context/MatchContext';

const SUGGESTED_EN = [
  'Who is currently batting?',
  'How many runs are required?',
  'What is the current run rate?',
  'Who has taken the most wickets?',
  'Who is more likely to win?',
  'What happened in the last over?',
];

const SUGGESTED_TE = [
  'ఈ మ్యాచ్లో ఎవరు గెలిచే అవకాశం ఎక్కువ?',
  'ప్రస్తుతం ఎవరు బ్యాటింగ్ చేస్తున్నారు?',
  'ప్రస్తుత రన్ రేట్ ఎంత?',
  'అత్యధిక వికెట్లు ఎవరు తీశారు?',
];

export function AskAIPage() {
  const { isAuthenticated, openAuthModal } = useAuth();
  const { matchId, matchDetail } = useMatch();

  const [language, setLanguage] = useState('en'); // 'en' | 'te'
  const [messages, setMessages] = useState([
    {
      role: 'assistant',
      text: 'Hi! Ask me anything by typing or using the microphone — English & Telugu supported, grounded strictly in live match data.',
      source: 'system',
      language: 'en',
    },
  ]);
  const [question, setQuestion] = useState('');
  const [loading, setLoading] = useState(false);
  const [listening, setListening] = useState(false);
  const [speaking, setSpeaking] = useState(false);
  const [voiceError, setVoiceError] = useState('');
  const [error, setError] = useState('');
  const recognitionRef = useRef(null);
  const endRef = useRef(null);

  const SpeechRecognitionAPI =
    typeof window !== 'undefined' ? window.SpeechRecognition || window.webkitSpeechRecognition : null;
  const ttsSupported = typeof window !== 'undefined' && 'speechSynthesis' in window;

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
            language: 'en',
          },
        ];
        for (const item of data.history) {
          restored.push({ role: 'user', text: item.question });
          restored.push({ role: 'assistant', text: item.answer, source: item.source, language: item.language || 'en' });
        }
        setMessages(restored);
      })
      .catch(() => {});
  }, [isAuthenticated, matchId]);

  const stopSpeaking = () => {
    if (!ttsSupported) return;
    window.speechSynthesis.cancel();
    setSpeaking(false);
  };

  const speakText = (text, lang = 'en') => {
    if (!ttsSupported || !text) return;
    stopSpeaking();
    const utter = new SpeechSynthesisUtterance(text);
    utter.lang = lang === 'te' ? 'te-IN' : 'en-IN';
    utter.onstart = () => setSpeaking(true);
    utter.onend = () => setSpeaking(false);
    utter.onerror = () => setSpeaking(false);
    window.speechSynthesis.speak(utter);
  };

  const toggleMic = () => {
    setVoiceError('');
    if (!SpeechRecognitionAPI) {
      setVoiceError('Voice input is not supported in this browser. Please type your question instead.');
      return;
    }
    if (listening && recognitionRef.current) {
      recognitionRef.current.stop();
      setListening(false);
      return;
    }
    try {
      const rec = new SpeechRecognitionAPI();
      rec.lang = language === 'te' ? 'te-IN' : 'en-IN';
      rec.interimResults = false;
      rec.maxAlternatives = 1;
      rec.onstart = () => setListening(true);
      rec.onerror = (ev) => {
        setListening(false);
        if (ev.error === 'not-allowed' || ev.error === 'service-not-allowed') {
          setVoiceError('Microphone permission denied. Please allow mic access or type your question.');
        } else {
          setVoiceError(`Voice error (${ev.error}). You can type your question as a fallback.`);
        }
      };
      rec.onend = () => setListening(false);
      rec.onresult = (ev) => {
        const transcript = ev.results?.[0]?.[0]?.transcript || '';
        if (transcript) {
          setQuestion(transcript);
          askQuestion(transcript);
        }
      };
      recognitionRef.current = rec;
      rec.start();
    } catch {
      setVoiceError('Could not start microphone. Please type your question.');
      setListening(false);
    }
  };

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
      const res = await askApi.ask(matchId, trimmed, language);
      setMessages((prev) => [
        ...prev,
        {
          role: 'assistant',
          text: res.answer,
          source: res.source || 'database',
          language: res.language || language,
        },
      ]);
      if (ttsSupported) speakText(res.answer, res.language || language);
    } catch (err) {
      setError(getApiError(err, 'Failed to get AI response.'));
    } finally {
      setLoading(false);
    }
  };

  const prompts = language === 'te' ? SUGGESTED_TE : SUGGESTED_EN;

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-2xl font-extrabold tracking-tight flex items-center gap-2">
            <Bot className="w-6 h-6 text-[#60A5FA]" /> Voice Ask the Match
          </h2>
          <p className="text-sm text-[#A8B5CC] mt-1">
            Speak or type in English / Telugu — grounded strictly in live match DB &amp; win probability.
          </p>
        </div>

        <div className="flex items-center gap-2">
          <div className="inline-flex p-1 rounded-xl bg-[#101D35] border border-[#263754]">
            <button
              onClick={() => setLanguage('en')}
              className={`px-3 py-1 rounded-lg text-xs font-bold transition ${
                language === 'en' ? 'bg-[#1769FF] text-white' : 'text-[#A8B5CC]'
              }`}
            >
              English
            </button>
            <button
              onClick={() => setLanguage('te')}
              className={`px-3 py-1 rounded-lg text-xs font-bold transition ${
                language === 'te' ? 'bg-[#1769FF] text-white' : 'text-[#A8B5CC]'
              }`}
            >
              తెలుగు
            </button>
          </div>
          {speaking && (
            <button
              onClick={stopSpeaking}
              className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-xl bg-[#EF4444]/20 border border-[#EF4444]/40 text-[#FCA5A5] text-xs font-bold"
            >
              <Square className="w-3 h-3 fill-current" /> Stop
            </button>
          )}
        </div>
      </div>

      <div className="flex flex-wrap gap-2">
        {prompts.map((q) => (
          <button
            key={q}
            onClick={() => askQuestion(q)}
            disabled={loading}
            className="px-3 py-1.5 rounded-full bg-[#101D35] hover:bg-[#17294A] border border-[#263754] hover:border-[#60A5FA]/40 text-xs text-gray-200 transition disabled:opacity-50"
          >
            {q}
          </button>
        ))}
      </div>

      {voiceError && (
        <div className="px-3.5 py-2 rounded-xl bg-[#FACC15]/15 border border-[#FACC15]/40 text-xs text-[#FACC15]">
          {voiceError}
        </div>
      )}

      <div className="bg-[#101D35] border border-[#263754] rounded-2xl flex flex-col h-[500px] overflow-hidden">
        <div className="flex-1 overflow-y-auto p-5 space-y-4">
          {messages.map((m, idx) => {
            const isUser = m.role === 'user';
            return (
              <div key={idx} className={`flex items-start gap-3 ${isUser ? 'justify-end' : ''}`}>
                {!isUser && (
                  <div className="w-8 h-8 rounded-xl bg-[#1769FF]/20 text-[#60A5FA] flex items-center justify-center shrink-0">
                    <Sparkles className="w-4 h-4" />
                  </div>
                )}
                <div
                  className={`max-w-[82%] px-4 py-3 rounded-2xl text-sm leading-relaxed ${
                    isUser
                      ? 'bg-[#1769FF] text-white font-medium rounded-tr-sm'
                      : 'bg-[#050914] border border-[#263754] text-[#F8FAFC] rounded-tl-sm'
                  }`}
                >
                  <p>{m.text}</p>
                  {!isUser && m.source && m.source !== 'system' && (
                    <div className="mt-2 flex items-center justify-between gap-3 text-[10px] text-[#A8B5CC]">
                      <span className="flex items-center gap-1">
                        <Database className="w-3 h-3 text-[#60A5FA]" />
                        {m.source.replace(/_/g, ' ')}
                      </span>
                      {ttsSupported && (
                        <button
                          onClick={() => speakText(m.text, m.language || language)}
                          className="inline-flex items-center gap-1 text-[#60A5FA] hover:underline"
                          aria-label="Read answer aloud"
                        >
                          <Volume2 className="w-3 h-3" /> Listen
                        </button>
                      )}
                    </div>
                  )}
                </div>
                {isUser && (
                  <div className="w-8 h-8 rounded-xl bg-[#263754] text-white flex items-center justify-center shrink-0">
                    <User className="w-4 h-4" />
                  </div>
                )}
              </div>
            );
          })}
          {loading && (
            <div className="flex items-center gap-3">
              <div className="w-8 h-8 rounded-xl bg-[#1769FF]/20 text-[#60A5FA] flex items-center justify-center shrink-0">
                <Loader2 className="w-4 h-4 animate-spin" />
              </div>
              <div className="px-4 py-3 rounded-2xl bg-[#050914] border border-[#263754] text-xs text-[#A8B5CC]">
                Retrieving live match facts...
              </div>
            </div>
          )}
          <div ref={endRef} />
        </div>

        <div className="p-4 border-t border-[#263754] bg-[#050914]/70 space-y-2">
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
            <button
              type="button"
              onClick={toggleMic}
              aria-label={listening ? 'Stop voice input' : 'Start voice input'}
              title={SpeechRecognitionAPI ? 'Speak your question' : 'Voice not supported in this browser'}
              className={`p-2.5 rounded-xl border transition shrink-0 ${
                listening
                  ? 'bg-[#EF4444] border-[#EF4444] text-white animate-pulse'
                  : 'bg-[#101D35] border-[#263754] text-[#60A5FA] hover:border-[#60A5FA]'
              }`}
            >
              {listening ? <MicOff className="w-4 h-4" /> : <Mic className="w-4 h-4" />}
            </button>
            <input
              type="text"
              value={question}
              onChange={(e) => setQuestion(e.target.value)}
              placeholder={
                language === 'te'
                  ? 'మీ ప్రశ్నను ఇక్కడ టైప్ చేయండి లేదా మైక్ నొక్కండి...'
                  : matchDetail
                  ? `Ask about ${matchDetail.team_a_short} vs ${matchDetail.team_b_short}...`
                  : 'Ask about scores, wickets, run rate...'
              }
              className="flex-1 px-4 py-2.5 rounded-xl bg-[#101D35] border border-[#263754] focus:border-[#60A5FA] focus:outline-none text-sm"
            />
            <button
              type="submit"
              disabled={loading}
              className="px-4 py-2.5 rounded-xl bg-[#1769FF] hover:bg-[#3B82F6] text-white font-bold text-sm flex items-center gap-1.5 transition disabled:opacity-60"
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
