import React, { createContext, useCallback, useContext, useEffect, useRef, useState } from 'react';
import { WS_BASE_URL, chatApi, matchApi, predictionApi } from '../api/client';

const MatchContext = createContext(null);

export function MatchProvider({ children }) {
  const [matchId, setMatchId] = useState('demo');
  const [matches, setMatches] = useState([]);
  const [matchDetail, setMatchDetail] = useState(null);
  const [balls, setBalls] = useState([]);
  const [chatMessages, setChatMessages] = useState([]);
  const [leaderboard, setLeaderboard] = useState([]);
  const [wsStatus, setWsStatus] = useState('connecting'); // connecting | live | reconnecting | offline
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [latestBallSeq, setLatestBallSeq] = useState(0);
  const [soundEnabled, setSoundEnabled] = useState(false);

  const lastSeqRef = useRef(0);
  const seenSeqsRef = useRef(new Set());
  const wsRef = useRef(null);
  const reconnectTimerRef = useRef(null);
  const detailTimerRef = useRef(null);

  const refreshMatchDetail = useCallback(async (id = matchId) => {
    try {
      const detail = await matchApi.detail(id);
      setMatchDetail(detail);
      setError(null);
    } catch (err) {
      setError('Unable to reach Krikbuzz Live backend.');
    }
  }, [matchId]);

  const scheduleDetailRefresh = useCallback((id = matchId) => {
    if (detailTimerRef.current) return;
    detailTimerRef.current = setTimeout(() => {
      detailTimerRef.current = null;
      refreshMatchDetail(id);
    }, 150);
  }, [matchId, refreshMatchDetail]);

  const refreshMatchesList = useCallback(async () => {
    try {
      const data = await matchApi.list();
      setMatches(data.matches || []);
    } catch {
      // handled gracefully elsewhere
    }
  }, []);

  const refreshLeaderboard = useCallback(async (id = matchId) => {
    try {
      const data = await predictionApi.leaderboard(id);
      setLeaderboard(data.leaderboard || []);
    } catch {
      // ignore transient errors
    }
  }, [matchId]);

  const refreshChat = useCallback(async (id = matchId) => {
    try {
      const data = await chatApi.list(id, 100);
      setChatMessages(data.messages || []);
    } catch {
      // ignore transient errors
    }
  }, [matchId]);

  // Initial load for selected match
  useEffect(() => {
    let active = true;
    lastSeqRef.current = 0;
    seenSeqsRef.current = new Set();
    setBalls([]);
    setLoading(true);
    setError(null);

    Promise.all([
      matchApi.list(),
      matchApi.detail(matchId),
      predictionApi.leaderboard(matchId),
      chatApi.list(matchId, 100),
    ])
      .then(([listData, detail, lbData, chatData]) => {
        if (!active) return;
        setMatches(listData.matches || []);
        setMatchDetail(detail);
        setLeaderboard(lbData.leaderboard || []);
        setChatMessages(chatData.messages || []);
      })
      .catch(() => {
        if (!active) return;
        setError('Unable to connect to the live match server. Make sure the backend is running on port 8000.');
      })
      .finally(() => {
        if (active) setLoading(false);
      });

    return () => {
      active = false;
    };
  }, [matchId]);

  // Live WebSocket with reliable reconnection replay (?since=lastSeq) and seq deduplication
  useEffect(() => {
    let disposed = false;
    let attempt = 0;

    const connect = () => {
      if (disposed) return;
      const since = lastSeqRef.current || 0;
      const wsUrl = `${WS_BASE_URL}/ws?matchId=${encodeURIComponent(matchId)}&since=${since}`;
      setWsStatus(attempt === 0 ? 'connecting' : 'reconnecting');

      const ws = new WebSocket(wsUrl);
      wsRef.current = ws;

      ws.onopen = () => {
        if (disposed) {
          ws.close();
          return;
        }
        attempt = 0;
        setWsStatus('live');
      };

      ws.onmessage = (event) => {
        let msg;
        try {
          msg = JSON.parse(event.data);
        } catch {
          return;
        }

        if (msg.type === 'ball') {
          const seq = Number(msg.seq || 0);
          if (seenSeqsRef.current.has(seq)) return;
          seenSeqsRef.current.add(seq);
          if (seq > lastSeqRef.current) {
            lastSeqRef.current = seq;
            setLatestBallSeq(seq);
          }

          setBalls((prev) => {
            const next = [...prev, msg];
            next.sort((a, b) => Number(a.seq) - Number(b.seq));
            return next.length > 300 ? next.slice(next.length - 300) : next;
          });

          if (msg.scoreboard) {
            setMatchDetail((prev) => (prev ? { ...prev, ...msg.scoreboard, latest_seq: seq } : prev));
          }
          scheduleDetailRefresh(matchId);
        } else if (msg.type === 'commentary_update') {
          setBalls((prev) =>
            prev.map((b) => (Number(b.seq) === Number(msg.seq) ? { ...b, commentary: msg.commentary } : b))
          );
        } else if (msg.type === 'chat') {
          setChatMessages((prev) => {
            if (prev.some((m) => m.id === msg.id)) return prev;
            return [...prev, msg].slice(-150);
          });
        } else if (msg.type === 'leaderboard_update') {
          if (Array.isArray(msg.leaderboard)) {
            setLeaderboard(msg.leaderboard);
          }
        } else if (msg.type === 'match_cycle') {
          refreshMatchDetail(matchId);
          refreshMatchesList();
        }
      };

      ws.onerror = () => {
        // onclose will handle reconnect
      };

      ws.onclose = () => {
        if (disposed) return;
        attempt += 1;
        setWsStatus('reconnecting');
        const delay = Math.min(5000, 600 * attempt);
        reconnectTimerRef.current = setTimeout(connect, delay);
      };
    };

    connect();

    // Periodic match list refresh
    const listInterval = setInterval(refreshMatchesList, 10000);

    return () => {
      disposed = true;
      clearInterval(listInterval);
      if (reconnectTimerRef.current) clearTimeout(reconnectTimerRef.current);
      if (detailTimerRef.current) clearTimeout(detailTimerRef.current);
      if (wsRef.current) {
        wsRef.current.onclose = null;
        wsRef.current.close();
      }
    };
  }, [matchId, refreshMatchDetail, refreshMatchesList, scheduleDetailRefresh]);

  return (
    <MatchContext.Provider
      value={{
        matchId,
        setMatchId,
        matches,
        matchDetail,
        balls,
        recentBalls: [...balls].reverse().slice(0, 12),
        chatMessages,
        leaderboard,
        wsStatus,
        loading,
        error,
        latestBallSeq,
        soundEnabled,
        setSoundEnabled,
        refreshMatchDetail,
        refreshMatchesList,
        refreshLeaderboard,
        refreshChat,
      }}
    >
      {children}
    </MatchContext.Provider>
  );
}

export function useMatch() {
  const ctx = useContext(MatchContext);
  if (!ctx) throw new Error('useMatch must be used inside MatchProvider');
  return ctx;
}
