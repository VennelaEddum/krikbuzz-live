import React, { createContext, useCallback, useContext, useEffect, useMemo, useRef, useState } from 'react';
import { WS_BASE_URL, chatApi, matchApi, notificationApi, pollApi, predictionApi, summaryApi } from '../api/client';

const MatchContext = createContext(null);

export function MatchProvider({ children }) {
  const [matchId, setMatchId] = useState('demo');
  const [matches, setMatches] = useState([]);
  const [matchDetail, setMatchDetail] = useState(null);
  const [balls, setBalls] = useState([]);
  const [chatMessages, setChatMessages] = useState([]);
  const [leaderboard, setLeaderboard] = useState([]);
  const [winProb, setWinProb] = useState(null);
  const [notifications, setNotifications] = useState([]);
  const [unreadCount, setUnreadCount] = useState(0);
  const [polls, setPolls] = useState([]);
  const [summaries, setSummaries] = useState([]);
  const [toasts, setToasts] = useState([]);
  const [wsStatus, setWsStatus] = useState('connecting');
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [latestBallSeq, setLatestBallSeq] = useState(0);
  const [analyticsTick, setAnalyticsTick] = useState(0);
  const [fantasyTick, setFantasyTick] = useState(0);
  const [soundEnabled, setSoundEnabled] = useState(false);

  // Refs keep WebSocket lifecycle 100% decoupled from state updates (NO duplicate sockets!)
  const lastSeqRef = useRef(0);
  const seenSeqsRef = useRef(new Set());
  const seenNotifIdsRef = useRef(new Set());
  const matchMetaRef = useRef({ team_a: 'Team A', team_b: 'Team B', team_a_short: 'TMA', team_b_short: 'TMB' });
  const wsRef = useRef(null);
  const reconnectTimerRef = useRef(null);
  const detailTimerRef = useRef(null);
  const fallbackPollRef = useRef(null);
  const wsStatusRef = useRef('connecting');

  useEffect(() => {
    wsStatusRef.current = wsStatus;
  }, [wsStatus]);

  useEffect(() => {
    if (matchDetail) {
      matchMetaRef.current = {
        team_a: matchDetail.team_a || 'Team A',
        team_b: matchDetail.team_b || 'Team B',
        team_a_short: matchDetail.team_a_short || 'TMA',
        team_b_short: matchDetail.team_b_short || 'TMB',
      };
    }
  }, [matchDetail?.team_a, matchDetail?.team_b, matchDetail?.team_a_short, matchDetail?.team_b_short]);

  const pushToast = useCallback((toast) => {
    const id = `${Date.now()}-${Math.random().toString(36).slice(2, 7)}`;
    setToasts((prev) => [...prev.slice(-3), { id, ...toast }]);
    setTimeout(() => {
      setToasts((prev) => prev.filter((t) => t.id !== id));
    }, 4500);
  }, []);

  const dismissToast = useCallback((id) => {
    setToasts((prev) => prev.filter((t) => t.id !== id));
  }, []);

  const refreshMatchDetail = useCallback(async (id = matchId) => {
    try {
      const detail = await matchApi.detail(id);
      setMatchDetail(detail);
      setError(null);
    } catch {
      setError('Unable to reach Krikbuzz Live backend.');
    }
  }, [matchId]);

  const scheduleDetailRefresh = useCallback((id = matchId) => {
    if (detailTimerRef.current) return;
    detailTimerRef.current = setTimeout(() => {
      detailTimerRef.current = null;
      refreshMatchDetail(id);
    }, 180);
  }, [matchId, refreshMatchDetail]);

  const refreshMatchesList = useCallback(async () => {
    try {
      const data = await matchApi.list();
      setMatches(data.matches || []);
    } catch {
      // ignore transient error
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

  const refreshWinProb = useCallback(async (id = matchId) => {
    try {
      const data = await matchApi.winProbability(id, 120);
      setWinProb(data);
    } catch {
      // ignore transient errors
    }
  }, [matchId]);

  const refreshNotifications = useCallback(async (id = matchId) => {
    try {
      const data = await notificationApi.list({ match_id: id, limit: 50 });
      const list = data.notifications || [];
      seenNotifIdsRef.current = new Set(list.map((n) => n.id));
      setNotifications(list);
      setUnreadCount(Number(data.unread_count || 0));
    } catch {
      // ignore transient errors
    }
  }, [matchId]);

  const refreshPolls = useCallback(async (id = matchId) => {
    try {
      const data = await pollApi.list(id);
      setPolls(data.polls || []);
    } catch {
      // ignore transient errors
    }
  }, [matchId]);

  const refreshSummaries = useCallback(async (id = matchId) => {
    try {
      const data = await summaryApi.list(id, 20);
      setSummaries(data.summaries || []);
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

  // Apply incoming ball event cleanly (shared by WebSocket & offline polling fallback)
  const applyIncomingBall = useCallback((msg, activeMatchId) => {
    const seq = Number(msg.seq || 0);
    if (seq <= 0 || seenSeqsRef.current.has(seq)) return false;

    seenSeqsRef.current.add(seq);
    if (seenSeqsRef.current.size > 2000) {
      const sorted = Array.from(seenSeqsRef.current).sort((a, b) => a - b);
      seenSeqsRef.current = new Set(sorted.slice(-1000));
    }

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
      // Update matching match card in-place (zero extra GET /api/matches request!)
      setMatches((prev) =>
        prev.map((m) =>
          m.id === activeMatchId
            ? {
                ...m,
                total_runs: msg.scoreboard.total_runs,
                total_wickets: msg.scoreboard.total_wickets,
                overs: msg.scoreboard.overs,
                run_rate: msg.scoreboard.run_rate,
                required_run_rate: msg.scoreboard.required_run_rate,
                target: msg.scoreboard.target,
                status: msg.scoreboard.status,
                batting_team: msg.scoreboard.batting_team,
                bowling_team: msg.scoreboard.bowling_team,
                current_innings: msg.scoreboard.current_innings,
                latest_seq: seq,
              }
            : m
        )
      );
    }

    // Coalesced lightweight detail sync for striker/non-striker/bowler/card tables
    scheduleDetailRefresh(activeMatchId);
    return true;
  }, [scheduleDetailRefresh]);

  // Initial load for selected match (runs once per matchId switch)
  const [wsReadyForMatch, setWsReadyForMatch] = useState(null);

  useEffect(() => {
    let active = true;
    lastSeqRef.current = 0;
    seenSeqsRef.current = new Set();
    seenNotifIdsRef.current = new Set();
    setBalls([]);
    setLatestBallSeq(0);
    setWsReadyForMatch(null);
    setLoading(true);
    setError(null);

    Promise.all([
      matchApi.list(),
      matchApi.detail(matchId),
      predictionApi.leaderboard(matchId),
      chatApi.list(matchId, 100),
      matchApi.winProbability(matchId, 120).catch(() => null),
      notificationApi.list({ match_id: matchId, limit: 50 }).catch(() => ({ notifications: [], unread_count: 0 })),
      pollApi.list(matchId).catch(() => ({ polls: [] })),
      summaryApi.list(matchId, 20).catch(() => ({ summaries: [] })),
    ])
      .then(async ([listData, detail, lbData, chatData, wpData, notifData, pollData, sumData]) => {
        if (!active) return;
        setMatches(listData.matches || []);
        setMatchDetail(detail);
        setLeaderboard(lbData.leaderboard || []);
        setChatMessages(chatData.messages || []);
        if (wpData) setWinProb(wpData);
        const notifs = notifData?.notifications || [];
        seenNotifIdsRef.current = new Set(notifs.map((n) => n.id));
        setNotifications(notifs);
        setUnreadCount(Number(notifData?.unread_count || 0));
        setPolls(pollData?.polls || []);
        setSummaries(sumData?.summaries || []);

        // Pre-load recent ball history (up to last 100 balls) & start WS from exact latest_seq
        const latestSeq = Number(detail?.latest_seq || 0);
        const startSince = Math.max(0, latestSeq - 100);
        try {
          const hist = await matchApi.balls(matchId, startSince);
          if (!active) return;
          const histBalls = hist?.balls || [];
          const sorted = [...histBalls].sort((a, b) => Number(a.seq) - Number(b.seq));
          seenSeqsRef.current = new Set(sorted.map((b) => Number(b.seq)));
          const maxHistSeq = sorted.length > 0 ? Number(sorted[sorted.length - 1].seq) : latestSeq;
          lastSeqRef.current = Math.max(latestSeq, maxHistSeq);
          setLatestBallSeq(lastSeqRef.current);
          setBalls(sorted);
        } catch {
          if (!active) return;
          lastSeqRef.current = latestSeq;
          setLatestBallSeq(latestSeq);
        }
        if (active) setWsReadyForMatch(matchId);
      })
      .catch(() => {
        if (!active) return;
        setError('Unable to connect to the live match server. Make sure the backend is running.');
        setWsReadyForMatch(matchId);
      })
      .finally(() => {
        if (active) setLoading(false);
      });

    return () => {
      active = false;
    };
  }, [matchId]);

  // Single persistent WebSocket connection per matchId with ?since=lastSeq replay & zero churn
  useEffect(() => {
    if (wsReadyForMatch !== matchId) return;
    let disposed = false;
    let attempt = 0;

    const clearFallbackPoll = () => {
      if (fallbackPollRef.current) {
        clearInterval(fallbackPollRef.current);
        fallbackPollRef.current = null;
      }
    };

    // Controlled REST fallback ONLY while WebSocket is disconnected
    const startFallbackPoll = () => {
      if (fallbackPollRef.current || disposed) return;
      fallbackPollRef.current = setInterval(async () => {
        if (disposed || wsStatusRef.current === 'live') return;
        try {
          const data = await matchApi.balls(matchId, lastSeqRef.current || 0);
          const list = data?.balls || [];
          for (const b of list) {
            applyIncomingBall(b, matchId);
          }
          if (list.length > 0) {
            refreshMatchDetail(matchId);
          }
        } catch {
          // wait for next tick or WS reconnect
        }
      }, 4000);
    };

    const connect = () => {
      if (disposed) return;
      // Ensure no duplicate open/connecting socket exists
      if (wsRef.current && (wsRef.current.readyState === WebSocket.OPEN || wsRef.current.readyState === WebSocket.CONNECTING)) {
        return;
      }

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
        clearFallbackPoll();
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
          applyIncomingBall(msg, matchId);
        } else if (msg.type === 'commentary_update') {
          setBalls((prev) =>
            prev.map((b) => (Number(b.seq) === Number(msg.seq) ? { ...b, commentary: msg.commentary } : b))
          );
        } else if (msg.type === 'win_probability_update') {
          const meta = matchMetaRef.current;
          setWinProb((prev) => {
            const base = prev || {
              match_id: matchId,
              team_a: meta.team_a,
              team_b: meta.team_b,
              team_a_short: meta.team_a_short,
              team_b_short: meta.team_b_short,
              timeline: [],
            };
            const snap = {
              seq: msg.seq,
              innings: msg.innings,
              overs: msg.overs,
              team_a_prob: msg.team_a_prob,
              team_b_prob: msg.team_b_prob,
              uncertainty: msg.uncertainty,
              explanation: msg.explanation,
              model_type: msg.model_type,
            };
            const exists = (base.timeline || []).some((t) => t.seq === msg.seq);
            const timeline = exists
              ? base.timeline
              : [...(base.timeline || []), snap].slice(-120);
            return { ...base, current: snap, timeline };
          });
        } else if (msg.type === 'analytics_update') {
          setAnalyticsTick((t) => t + 1);
        } else if (msg.type === 'fantasy_points_update') {
          setFantasyTick((t) => t + 1);
        } else if (msg.type === 'notification') {
          // Strict dedup before incrementing unread count
          if (seenNotifIdsRef.current.has(msg.id)) return;
          seenNotifIdsRef.current.add(msg.id);
          setNotifications((prev) => [msg, ...prev].slice(0, 100));
          setUnreadCount((c) => c + 1);
          if (['wicket', 'milestone', 'innings_complete', 'match_complete'].includes(msg.category)) {
            pushToast({ title: msg.title, message: msg.message, category: msg.category });
            if (typeof window !== 'undefined' && 'Notification' in window && window.Notification.permission === 'granted') {
              try {
                new window.Notification(msg.title, { body: msg.message });
              } catch {
                // ignore if blocked
              }
            }
          }
        } else if (msg.type === 'poll_update') {
          setPolls((prev) => {
            const idx = prev.findIndex((p) => p.id === msg.id);
            if (idx === -1) return [...prev, msg];
            return prev.map((p) =>
              p.id === msg.id
                ? { ...msg, user_voted_option_id: p.user_voted_option_id ?? msg.user_voted_option_id }
                : p
            );
          });
        } else if (msg.type === 'match_summary') {
          setSummaries((prev) => {
            const filtered = prev.filter((s) => s.id !== msg.id);
            return [msg, ...filtered].slice(0, 30);
          });
        } else if (msg.type === 'chat') {
          setChatMessages((prev) => {
            if (prev.some((m) => m.id === msg.id)) return prev;
            return [...prev, msg].slice(-150);
          });
        } else if (msg.type === 'leaderboard_update') {
          if (Array.isArray(msg.leaderboard)) {
            setLeaderboard(msg.leaderboard);
          }
        } else if (msg.type === 'match_update') {
          const sb = msg.scoreboard || {};
          const metaPatch = {
            ...(msg.provider !== undefined ? { provider: msg.provider } : {}),
            ...(msg.data_source !== undefined ? { data_source: msg.data_source } : {}),
            ...(msg.source_label !== undefined ? { source_label: msg.source_label } : {}),
            ...(msg.is_demo_data !== undefined ? { is_demo_data: msg.is_demo_data } : {}),
            ...(msg.has_ball_by_ball !== undefined ? { has_ball_by_ball: msg.has_ball_by_ball } : {}),
            ...(msg.sync_status !== undefined ? { sync_status: msg.sync_status } : {}),
            ...(msg.last_synced_at !== undefined ? { last_synced_at: msg.last_synced_at } : {}),
            ...(msg.data_delay_note !== undefined ? { data_delay_note: msg.data_delay_note } : {}),
          };
          setMatchDetail((prev) => (prev ? { ...prev, ...sb, ...metaPatch } : prev));
          setMatches((prev) =>
            prev.map((m) =>
              m.id === matchId
                ? {
                    ...m,
                    ...metaPatch,
                    ...(sb.total_runs !== undefined ? { total_runs: sb.total_runs } : {}),
                    ...(sb.total_wickets !== undefined ? { total_wickets: sb.total_wickets } : {}),
                    ...(sb.overs !== undefined ? { overs: sb.overs } : {}),
                    ...(sb.run_rate !== undefined ? { run_rate: sb.run_rate } : {}),
                    ...(sb.required_run_rate !== undefined ? { required_run_rate: sb.required_run_rate } : {}),
                    ...(sb.target !== undefined ? { target: sb.target } : {}),
                    ...(sb.status !== undefined ? { status: sb.status } : {}),
                    ...(sb.batting_team !== undefined ? { batting_team: sb.batting_team } : {}),
                    ...(sb.bowling_team !== undefined ? { bowling_team: sb.bowling_team } : {}),
                    ...(sb.current_innings !== undefined ? { current_innings: sb.current_innings } : {}),
                  }
                : m
            )
          );
        } else if (msg.type === 'match_cycle') {
          refreshMatchDetail(matchId);
          refreshMatchesList();
          refreshWinProb(matchId);
          refreshPolls(matchId);
          refreshSummaries(matchId);
        }
      };

      ws.onerror = () => {};
      ws.onclose = () => {
        wsRef.current = null;
        if (disposed) return;
        attempt += 1;
        setWsStatus('reconnecting');
        startFallbackPoll();
        const delay = Math.min(5000, 600 * attempt);
        reconnectTimerRef.current = setTimeout(connect, delay);
      };
    };

    // Reconnect immediately when browser network comes back online
    const handleOnline = () => {
      if (disposed) return;
      if (reconnectTimerRef.current) {
        clearTimeout(reconnectTimerRef.current);
        reconnectTimerRef.current = null;
      }
      attempt = 0;
      connect();
    };

    window.addEventListener('online', handleOnline);
    connect();

    return () => {
      disposed = true;
      window.removeEventListener('online', handleOnline);
      clearFallbackPoll();
      if (reconnectTimerRef.current) {
        clearTimeout(reconnectTimerRef.current);
        reconnectTimerRef.current = null;
      }
      if (detailTimerRef.current) {
        clearTimeout(detailTimerRef.current);
        detailTimerRef.current = null;
      }
      if (wsRef.current) {
        const sock = wsRef.current;
        wsRef.current = null;
        sock.onclose = null;
        sock.close();
      }
    };
  }, [
    matchId,
    wsReadyForMatch,
    applyIncomingBall,
    pushToast,
    refreshMatchDetail,
    refreshMatchesList,
    refreshPolls,
    refreshSummaries,
    refreshWinProb,
  ]);

  const recentBalls = useMemo(() => [...balls].reverse().slice(0, 12), [balls]);

  const contextValue = useMemo(
    () => ({
      matchId,
      setMatchId,
      matches,
      matchDetail,
      balls,
      recentBalls,
      chatMessages,
      leaderboard,
      winProb,
      notifications,
      unreadCount,
      polls,
      summaries,
      toasts,
      wsStatus,
      loading,
      error,
      latestBallSeq,
      analyticsTick,
      fantasyTick,
      soundEnabled,
      setSoundEnabled,
      pushToast,
      dismissToast,
      refreshMatchDetail,
      refreshMatchesList,
      refreshLeaderboard,
      refreshWinProb,
      refreshNotifications,
      refreshPolls,
      refreshSummaries,
      refreshChat,
    }),
    [
      matchId,
      matches,
      matchDetail,
      balls,
      recentBalls,
      chatMessages,
      leaderboard,
      winProb,
      notifications,
      unreadCount,
      polls,
      summaries,
      toasts,
      wsStatus,
      loading,
      error,
      latestBallSeq,
      analyticsTick,
      fantasyTick,
      soundEnabled,
      pushToast,
      dismissToast,
      refreshMatchDetail,
      refreshMatchesList,
      refreshLeaderboard,
      refreshWinProb,
      refreshNotifications,
      refreshPolls,
      refreshSummaries,
      refreshChat,
    ]
  );

  return <MatchContext.Provider value={contextValue}>{children}</MatchContext.Provider>;
}

export function useMatch() {
  const ctx = useContext(MatchContext);
  if (!ctx) throw new Error('useMatch must be used inside MatchProvider');
  return ctx;
}
