import { apiClient, formatApiError } from '../api/client';

export const applicationsApi = {
  async getCapabilities() {
    const { data } = await apiClient.get('/api/applications/providers');
    return data;
  },

  async submitApplication(payload) {
    const { data } = await apiClient.post('/api/applications/submit', payload);
    return data;
  },

  async markExternalSubmitted(appId, notes = '') {
    const { data } = await apiClient.post(
      `/api/applications/${encodeURIComponent(appId)}/mark-submitted`,
      { notes }
    );
    return data;
  },

  async listApplications({ search = '', status = '', confirmationStatus = '' } = {}) {
    const params = {};
    if (search) params.search = search;
    if (status && status !== 'All') params.status = status;
    if (confirmationStatus && confirmationStatus !== 'All') {
      params.confirmation_status = confirmationStatus;
    }
    const { data } = await apiClient.get('/api/applications', { params });
    return data;
  },

  async getApplicationReport(appId) {
    const { data } = await apiClient.get(`/api/applications/${encodeURIComponent(appId)}`);
    return data?.application || null;
  },

  async downloadPdfReport(appId, fallbackName = 'Application_Confirmation_Report.pdf') {
    const res = await apiClient.get(`/api/applications/${encodeURIComponent(appId)}/report/pdf`, {
      responseType: 'blob',
    });
    const blob = new Blob([res.data], { type: 'application/pdf' });
    const url = window.URL.createObjectURL(blob);
    const link = document.createElement('a');
    link.href = url;
    link.setAttribute('download', fallbackName);
    document.body.appendChild(link);
    link.click();
    link.remove();
    setTimeout(() => window.URL.revokeObjectURL(url), 1000);
  },

  formatError: formatApiError,
};

export default applicationsApi;
