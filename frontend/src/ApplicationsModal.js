import React, { useState, useEffect, useCallback } from 'react';
import {
  X,
  Briefcase,
  Building2,
  MapPin,
  Clock,
  CheckCircle,
  ExternalLink,
  RefreshCw,
  Trash2,
  Wallet,
} from 'lucide-react';
import { apiService, formatAuthError } from './api/client';
import {
  buildJobKey,
  loadStoredAppliedJobs,
  removeStoredAppliedJob,
} from './appliedJobsStorage';

export default function ApplicationsModal({
  isOpen,
  onClose,
  candidateEmail = '',
  onApplicationUpdated,
}) {
  const [applications, setApplications] = useState([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');

  const fetchApplications = useCallback(async () => {
    setLoading(true);
    setError('');
    const localStored = loadStoredAppliedJobs(candidateEmail);
    const mergedMap = new Map();

    localStored.forEach((item) => {
      const k = item.job_key || buildJobKey(item.company_name, item.job_title);
      mergedMap.set(k, item);
    });

    try {
      if (candidateEmail) {
        const res = await apiService.getApplications(candidateEmail);
        if (res?.applications && Array.isArray(res.applications)) {
          res.applications.forEach((item) => {
            const k = item.job_key || buildJobKey(item.company_name, item.job_title);
            const prev = mergedMap.get(k);
            mergedMap.set(k, {
              ...prev,
              ...item,
              salary_range: item.salary_range || item.expected_ctc || prev?.salary_range || 'Competitive CTC',
              job_employment_type: item.job_employment_type || item.work_mode || prev?.job_employment_type || 'Full-time',
              role_category: item.role_category || item.target_role || prev?.role_category || '',
            });
          });
        }
      }
    } catch (err) {
      setError(formatAuthError(err) || 'Could not sync cloud applications; showing saved applied jobs.');
    } finally {
      const list = Array.from(mergedMap.values()).sort(
        (a, b) => Number(b.created_at || 0) - Number(a.created_at || 0),
      );
      setApplications(list);
      setLoading(false);
    }
  }, [candidateEmail]);

  useEffect(() => {
    if (isOpen) {
      fetchApplications();
    }
  }, [isOpen, fetchApplications]);

  const handleRemove = (app) => {
    const key = app.job_key || buildJobKey(app.company_name, app.job_title);
    removeStoredAppliedJob(key, candidateEmail);
    setApplications((prev) =>
      prev.filter((item) => (item.job_key || buildJobKey(item.company_name, item.job_title)) !== key),
    );
    onApplicationUpdated?.();
  };

  if (!isOpen) return null;

  return (
    <div className="tw-auth-overlay" role="dialog" aria-modal="true" aria-label="Applied Jobs" onClick={onClose}>
      <div
        className="tw-auth-modal"
        style={{
          maxWidth: '780px',
          width: '95%',
          maxHeight: '90vh',
          display: 'flex',
          flexDirection: 'column',
          padding: 0,
          overflow: 'hidden',
          border: '1px solid #a7f3d0',
        }}
        onClick={(e) => e.stopPropagation()}
      >
        {/* Light Green Modal Header */}
        <div
          className="d-flex align-items-center justify-content-between p-3 border-bottom"
          style={{ background: 'linear-gradient(135deg, #ecfdf5, #d1fae5)', borderColor: '#a7f3d0', color: '#064e3b' }}
        >
          <div className="d-flex align-items-center gap-2">
            <div
              className="d-flex align-items-center justify-content-center rounded-circle"
              style={{ width: '38px', height: '38px', background: '#10b981', color: '#ffffff' }}
            >
              <Briefcase size={18} />
            </div>
            <div>
              <h5 className="mb-0 fw-bold" style={{ fontSize: '1.1rem', color: '#064e3b' }}>
                Applied Jobs ({applications.length})
              </h5>
              <div className="small" style={{ color: '#047857', fontSize: '0.78rem' }}>
                Jobs you clicked Apply on — with job name, location &amp; basic details
              </div>
            </div>
          </div>

          <div className="d-flex align-items-center gap-2">
            <button
              type="button"
              className="btn btn-sm d-inline-flex align-items-center gap-1 fw-semibold"
              style={{ background: '#ffffff', color: '#065f46', border: '1px solid #86efac' }}
              onClick={fetchApplications}
              disabled={loading}
              title="Refresh applied jobs"
            >
              <RefreshCw size={13} />
              <span className="d-none d-sm-inline">Refresh</span>
            </button>
            <button
              type="button"
              className="tw-auth-modal__close"
              style={{ position: 'static', color: '#064e3b' }}
              onClick={onClose}
              aria-label="Close"
            >
              <X size={20} />
            </button>
          </div>
        </div>

        {/* Scrollable Applied Jobs List */}
        <div className="p-3" style={{ overflowY: 'auto', flex: 1, background: '#f7fef9' }}>
          {error && (
            <div className="alert alert-warning py-2 px-3 small mb-3">
              {error}
            </div>
          )}

          {loading && applications.length === 0 ? (
            <div className="text-center py-5">
              <div className="spinner-border text-success spinner-border-sm mb-2" role="status" />
              <p className="text-muted small mb-0">Loading applied jobs…</p>
            </div>
          ) : applications.length === 0 ? (
            <div
              className="text-center py-5 rounded-4"
              style={{ background: '#ffffff', border: '1px dashed #86efac' }}
            >
              <Briefcase size={36} className="mb-2" style={{ color: '#10b981', opacity: 0.7 }} />
              <h6 className="fw-bold" style={{ color: '#064e3b' }}>No applied jobs yet</h6>
              <p className="text-muted small mb-0">
                Click <strong>Apply Now ↗</strong> on any job listing to open the real apply website and save it here automatically.
              </p>
            </div>
          ) : (
            <div className="d-flex flex-column gap-3">
              {applications.map((app, idx) => {
                const appliedDate = app.created_at
                  ? new Date(app.created_at * 1000).toLocaleString('en-IN', {
                      month: 'short',
                      day: 'numeric',
                      year: 'numeric',
                      hour: '2-digit',
                      minute: '2-digit',
                    })
                  : 'Recently';

                return (
                  <div
                    key={app.id || app.job_key || idx}
                    className="p-3 rounded-4"
                    style={{ background: '#ffffff', border: '1px solid #bbf7d0' }}
                  >
                    <div className="d-flex flex-wrap align-items-start justify-content-between gap-2 mb-2">
                      <div>
                        <div className="d-flex flex-wrap align-items-center gap-2 mb-1">
                          <span className="fw-bold fs-6" style={{ color: '#064e3b' }}>{app.job_title}</span>
                          <span
                            className="badge rounded-pill d-inline-flex align-items-center gap-1"
                            style={{ background: '#dcfce7', color: '#065f46', border: '1px solid #86efac' }}
                          >
                            <CheckCircle size={11} /> {app.status || 'Applied'}
                          </span>
                        </div>

                        <div className="d-flex flex-wrap align-items-center gap-3 small" style={{ color: '#334155' }}>
                          <span className="fw-semibold d-inline-flex align-items-center gap-1">
                            <Building2 size={13} style={{ color: '#059669' }} />
                            {app.company_name}
                          </span>
                          <span className="d-inline-flex align-items-center gap-1">
                            <MapPin size={13} style={{ color: '#059669' }} />
                            {app.job_location || app.location || 'India'}
                          </span>
                          <span className="d-inline-flex align-items-center gap-1">
                            <Wallet size={13} style={{ color: '#059669' }} />
                            {app.salary_range || app.expected_ctc || 'Competitive CTC'}
                          </span>
                        </div>
                      </div>

                      <div className="d-flex align-items-center gap-2">
                        {app.redirect_url && (
                          <a
                            href={app.redirect_url}
                            target="_blank"
                            rel="noopener noreferrer"
                            className="btn btn-sm d-inline-flex align-items-center gap-1 fw-semibold text-white text-decoration-none"
                            style={{ background: '#10b981', borderRadius: '8px', fontSize: '0.78rem' }}
                          >
                            <span>Open Apply Website</span>
                            <ExternalLink size={12} />
                          </a>
                        )}
                        <button
                          type="button"
                          className="btn btn-sm btn-outline-danger"
                          style={{ borderRadius: '8px' }}
                          onClick={() => handleRemove(app)}
                          title="Remove from Applied Jobs"
                          aria-label={`Remove ${app.job_title}`}
                        >
                          <Trash2 size={13} />
                        </button>
                      </div>
                    </div>

                    <div className="d-flex flex-wrap align-items-center gap-2 pt-2 border-top small text-muted" style={{ borderColor: '#dcfce7', fontSize: '0.76rem' }}>
                      {app.role_category && (
                        <span className="badge bg-light text-dark border">{app.role_category}</span>
                      )}
                      <span className="badge bg-light text-dark border">
                        {app.job_employment_type || app.work_mode || 'Full-time'}
                      </span>
                      <span className="d-inline-flex align-items-center gap-1">
                        <Clock size={12} />
                        Applied {appliedDate}
                      </span>
                    </div>
                  </div>
                );
              })}
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
