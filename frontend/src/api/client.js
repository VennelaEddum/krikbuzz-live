import axios from 'axios';

const API_BASE_URL = import.meta.env.VITE_API_URL || '';

export const WS_BASE_URL =
  import.meta.env.VITE_WS_URL ||
  `${window.location.protocol === 'https:' ? 'wss:' : 'ws:'}//${window.location.host}`;

const api = axios.create({
  baseURL: API_BASE_URL,
  timeout: 12000,
  headers: {
    'Content-Type': 'application/json',
  },
});

api.interceptors.request.use((config) => {
  const token = localStorage.getItem('krikbuzz_token');
  if (token) {
    config.headers.Authorization = `Bearer ${token}`;
  }
  return config;
});

export function getApiError(error, fallback = 'Something went wrong.') {
  if (error?.response?.data?.detail) {
    const detail = error.response.data.detail;
    if (typeof detail === 'string') return detail;
    if (Array.isArray(detail) && detail[0]?.msg) return detail[0].msg;
  }
  return error?.message || fallback;
}

export const authApi = {
  signup: (payload) => api.post('/api/auth/signup', payload).then((r) => r.data),
  login: (payload) => api.post('/api/auth/login', payload).then((r) => r.data),
  me: () => api.get('/api/auth/me').then((r) => r.data),
};

export const matchApi = {
  list: () => api.get('/api/matches').then((r) => r.data),
  detail: (id) => api.get(`/api/matches/${id}`).then((r) => r.data),
  balls: (id, since = 0) => api.get(`/api/matches/${id}/balls`, { params: { since } }).then((r) => r.data),
  simulate: (id, payload = { count: 1 }) => api.post(`/api/matches/${id}/simulate`, payload).then((r) => r.data),
  status: () => api.get('/api/status').then((r) => r.data),
  winProbability: (id, limit = 120) => api.get(`/api/matches/${id}/win-probability`, { params: { limit } }).then((r) => r.data),
  analytics: (id) => api.get(`/api/matches/${id}/analytics`).then((r) => r.data),
  players: (id) => api.get(`/api/matches/${id}/players`).then((r) => r.data),
};

export const playerApi = {
  stats: (playerId, matchId = 'demo') => api.get(`/api/players/${encodeURIComponent(playerId)}/statistics`, { params: { match_id: matchId } }).then((r) => r.data),
  compare: (player1Id, player2Id, matchId = 'demo') =>
    api.get('/api/players/compare', { params: { player1_id: player1Id, player2_id: player2Id, match_id: matchId } }).then((r) => r.data),
};

export const predictionApi = {
  submit: (id, payload) => api.post(`/api/matches/${id}/predictions`, payload).then((r) => r.data),
  mine: (id) => api.get(`/api/matches/${id}/predictions/me`).then((r) => r.data),
  leaderboard: (id) => api.get(`/api/matches/${id}/leaderboard`).then((r) => r.data),
};

export const fantasyApi = {
  rules: (id) => api.get(`/api/matches/${id}/fantasy/rules`).then((r) => r.data),
  myTeam: (id) => api.get(`/api/matches/${id}/fantasy/my-team`).then((r) => r.data),
  saveTeam: (id, payload) => api.post(`/api/matches/${id}/fantasy-teams`, payload).then((r) => r.data),
  leaderboard: (id) => api.get(`/api/matches/${id}/fantasy-leaderboard`).then((r) => r.data),
};

export const notificationApi = {
  list: (params = {}) => api.get('/api/notifications', { params }).then((r) => r.data),
  markRead: (id) => api.patch(`/api/notifications/${id}/read`).then((r) => r.data),
  markAllRead: (matchId) => api.post('/api/notifications/read-all', null, { params: matchId ? { match_id: matchId } : {} }).then((r) => r.data),
  getPreferences: () => api.get('/api/notifications/preferences').then((r) => r.data),
  updatePreferences: (payload) => api.put('/api/notifications/preferences', payload).then((r) => r.data),
};

export const summaryApi = {
  list: (id, limit = 30) => api.get(`/api/matches/${id}/summaries`, { params: { limit } }).then((r) => r.data),
  generate: (id, payload = { summary_type: 'innings', innings: 1, over_number: -1 }) =>
    api.post(`/api/matches/${id}/summaries/generate`, payload).then((r) => r.data),
};

export const pollApi = {
  list: (id) => api.get(`/api/matches/${id}/polls`).then((r) => r.data),
  create: (id, payload) => api.post(`/api/matches/${id}/polls`, payload).then((r) => r.data),
  vote: (pollId, optionId) => api.post(`/api/polls/${pollId}/vote`, { option_id: optionId }).then((r) => r.data),
  close: (pollId) => api.patch(`/api/polls/${pollId}/close`).then((r) => r.data),
};

export const chatApi = {
  list: (id, limit = 100) => api.get(`/api/matches/${id}/chat`, { params: { limit } }).then((r) => r.data),
  send: (id, text) => api.post(`/api/matches/${id}/chat`, { text }).then((r) => r.data),
};

export const askApi = {
  ask: (id, question, language = 'en') => api.post(`/api/matches/${id}/ask`, { question, language }).then((r) => r.data),
  history: (id) => api.get(`/api/matches/${id}/ask/history`).then((r) => r.data),
};

export const providerApi = {
  status: () => api.get('/api/providers/status').then((r) => r.data),
  listMatches: () => api.get('/api/providers/matches').then((r) => r.data),
  trackMatch: (externalId) => api.post(`/api/providers/matches/${encodeURIComponent(externalId)}/track`).then((r) => r.data),
  syncMatch: (matchId) => api.post(`/api/providers/matches/${encodeURIComponent(matchId)}/sync`).then((r) => r.data),
};

export default api;
