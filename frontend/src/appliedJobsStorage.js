/**
 * Shared local storage helper for Applied Jobs tracking so clicking any
 * real external job apply link immediately records job name, location,
 * company, salary/type, and URL in Applied Jobs.
 */
const APPLIED_JOBS_STORAGE_KEY = 'ra_applied_jobs';

export function buildJobKey(companyName = '', jobTitle = '') {
  return `${String(companyName).trim().toLowerCase()}::${String(jobTitle).trim().toLowerCase()}`;
}

export function loadStoredAppliedJobs() {
  try {
    const raw = localStorage.getItem(APPLIED_JOBS_STORAGE_KEY);
    if (!raw) return [];
    const parsed = JSON.parse(raw);
    return Array.isArray(parsed) ? parsed : [];
  } catch {
    return [];
  }
}

export function saveStoredAppliedJob(job) {
  const key = buildJobKey(job.company_name, job.job_title);
  const current = loadStoredAppliedJobs();
  const entry = {
    id: job.id || `local-${Date.now()}-${Math.random().toString(36).slice(2, 6)}`,
    job_key: key,
    job_title: job.job_title || 'Role',
    company_name: job.company_name || 'Company',
    job_location: job.job_location || job.location || 'India',
    salary_range: job.salary_range || job.expected_ctc || 'Competitive CTC',
    job_employment_type: job.job_employment_type || job.work_mode || 'Full-time',
    role_category: job.role_category || job.target_role || '',
    redirect_url: job.redirect_url || '',
    portal: job.portal || 'Official Website',
    status: job.status || 'Applied',
    created_at: job.created_at || Math.floor(Date.now() / 1000),
    recruiter_replies: job.recruiter_replies || [],
  };

  const filtered = current.filter((item) => item.job_key !== key);
  const updated = [entry, ...filtered];
  try {
    localStorage.setItem(APPLIED_JOBS_STORAGE_KEY, JSON.stringify(updated));
  } catch {
    /* ignore storage quota errors */
  }
  return updated;
}

export function removeStoredAppliedJob(jobKeyOrId) {
  const current = loadStoredAppliedJobs();
  const updated = current.filter(
    (item) => item.job_key !== jobKeyOrId && item.id !== jobKeyOrId,
  );
  try {
    localStorage.setItem(APPLIED_JOBS_STORAGE_KEY, JSON.stringify(updated));
  } catch {
    /* ignore */
  }
  return updated;
}

export function getAppliedJobsMapFromStorage() {
  const list = loadStoredAppliedJobs();
  const map = {};
  list.forEach((item) => {
    if (item.job_key) {
      map[item.job_key] = item;
    }
  });
  return map;
}
