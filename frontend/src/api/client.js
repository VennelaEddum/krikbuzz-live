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
};

export const predictionApi = {
  submit: (id, payload) => api.post(`/api/matches/${id}/predictions`, payload).then((r) => r.data),
  mine: (id) => api.get(`/api/matches/${id}/predictions/me`).then((r) => r.data),
  leaderboard: (id) => api.get(`/api/matches/${id}/leaderboard`).then((r) => r.data),
};

export const chatApi = {
  list: (id, limit = 100) => api.get(`/api/matches/${id}/chat`, { params: { limit } }).then((r) => r.data),
  send: (id, text) => api.post(`/api/matches/${id}/chat`, { text }).then((r) => r.data),
};

export const askApi = {
  ask: (id, question) => api.post(`/api/matches/${id}/ask`, { question }).then((r) => r.data),
  history: (id) => api.get(`/api/matches/${id}/ask/history`).then((r) => r.data),
};

export default api;
