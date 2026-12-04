import { apiClient, formatApiError, getApiBaseUrl } from '../api/client';

const INTERVIEW_TIMEOUT_MS = 60000;

export function getVoiceWebSocketUrl(sessionId) {
  const base = getApiBaseUrl();
  const wsBase = base.replace(/^http:/i, 'ws:').replace(/^https:/i, 'wss:');
  let token = '';
  try {
    const raw = localStorage.getItem('ra_auth');
    if (raw) {
      const parsed = JSON.parse(raw);
      token = parsed?.token || '';
    }
  } catch {
    token = '';
  }
  const qs = token ? `?token=${encodeURIComponent(token)}` : '';
  return `${wsBase}/api/interview/ws/voice/${encodeURIComponent(sessionId)}${qs}`;
}

export const interviewApi = {
  getVoiceWebSocketUrl,
  async getFirebaseStatus() {
    const { data } = await apiClient.get('/api/firebase/status');
    return data;
  },

  async syncFirebaseData() {
    const { data } = await apiClient.post('/api/firebase/sync', {});
    return data;
  },
  async listResumes() {
    const { data } = await apiClient.get('/api/interview/resumes');
    return data?.resumes || [];
  },

  async createSession(payload) {
    const { data } = await apiClient.post('/api/interview/create', payload, {
      timeout: INTERVIEW_TIMEOUT_MS,
    });
    return data;
  },

  async getSession(sessionId) {
    const { data } = await apiClient.get(`/api/interview/${encodeURIComponent(sessionId)}`);
    return data;
  },

  async nextQuestion(sessionId, forceNewTopic = false) {
    const { data } = await apiClient.post(
      `/api/interview/${encodeURIComponent(sessionId)}/next-question`,
      { force_new_topic: Boolean(forceNewTopic) },
      { timeout: INTERVIEW_TIMEOUT_MS }
    );
    return data;
  },

  async submitAnswer(sessionId, payload) {
    const { data } = await apiClient.post(
      `/api/interview/${encodeURIComponent(sessionId)}/submit-answer`,
      payload,
      { timeout: INTERVIEW_TIMEOUT_MS }
    );
    return data;
  },

  async completeSession(sessionId) {
    const { data } = await apiClient.post(
      `/api/interview/${encodeURIComponent(sessionId)}/complete`,
      {},
      { timeout: INTERVIEW_TIMEOUT_MS }
    );
    return data;
  },

  async getReport(sessionId) {
    const { data } = await apiClient.get(`/api/interview/${encodeURIComponent(sessionId)}/report`);
    return data;
  },

  async listHistory() {
    const { data } = await apiClient.get('/api/interview/history');
    return data?.sessions || [];
  },

  async getProfile() {
    const { data } = await apiClient.get('/api/interview/profile');
    return data;
  },

  async getProgress() {
    const { data } = await apiClient.get('/api/interview/progress');
    return data;
  },

  formatError: formatApiError,
};

export default interviewApi;
