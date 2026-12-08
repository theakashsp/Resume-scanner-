import React, { useState, useMemo, useEffect } from 'react';
import {
  MapPin,
  Briefcase,
  Building2,
  ExternalLink,
  Search,
  Filter,
  CheckCircle,
  Wallet,
} from 'lucide-react';
import { apiService } from './api/client';
import applicationsApi from './applications/applicationsApi';
import {
  buildJobKey,
  getAppliedJobsMapFromStorage,
  saveStoredAppliedJob,
} from './appliedJobsStorage';

function normalizeJob(job) {
  const role = job.role_category || 'Software Professional';
  const title = job.job_title || job.title || role;
  const company = (job.company_name || job.employer_name || 'Hiring Company').trim();
  const location = job.location || 'India';
  const salaryRange = job.salary_range || 'Competitive CTC';
  const employmentType = job.job_employment_type || job.employment_type || 'Full-time';

  let url = String(job.redirect_url || job.job_apply_link || job.link || '').trim();
  if (!url || url === '#' || !url.startsWith('http')) {
    url = `https://www.linkedin.com/jobs/search/?keywords=${encodeURIComponent(`${company} ${title}`)}&location=India`;
  }

  return {
    role_category: role,
    company_name: company,
    job_title: title,
    location,
    redirect_url: url,
    salary_range: salaryRange,
    job_employment_type: employmentType,
    portal: job.portal || 'Official Website',
  };
}

function JobCard({ job, index, onDirectApply, isApplied, onOpenApplications }) {
  const j = normalizeJob(job);

  return (
    <article
      className="tw-property-card d-flex flex-column justify-content-between p-3"
      style={{
        animationDelay: `${index * 45}ms`,
        background: '#ffffff',
        border: '1px solid #bbf7d0',
        borderRadius: '14px',
      }}
    >
      {/* Top: Basic Job Details Only */}
      <div>
        <div className="d-flex flex-wrap align-items-center justify-content-between gap-2 mb-2">
          <span
            className="badge rounded-pill"
            style={{ background: '#ecfdf5', color: '#065f46', border: '1px solid #a7f3d0', fontSize: '0.7rem', fontWeight: 700 }}
          >
            {j.role_category}
          </span>
          <span
            className="badge rounded-pill"
            style={{ background: '#f0fdf4', color: '#047857', border: '1px solid #bbf7d0', fontSize: '0.7rem', fontWeight: 600 }}
          >
            {j.job_employment_type}
          </span>
        </div>

        <h4
          className="tw-property-card__title mb-2"
          title={j.job_title}
          style={{ fontSize: '1.02rem', fontWeight: 700, color: '#064e3b', lineHeight: 1.35 }}
        >
          {j.job_title}
        </h4>

        <div className="d-flex flex-column gap-1 small mb-3" style={{ color: '#334155' }}>
          <div className="d-flex align-items-center gap-2">
            <Building2 size={14} style={{ color: '#059669', flexShrink: 0 }} />
            <span className="fw-semibold text-truncate" title={j.company_name}>{j.company_name}</span>
          </div>
          <div className="d-flex align-items-center gap-2">
            <MapPin size={14} style={{ color: '#059669', flexShrink: 0 }} />
            <span>{j.location}</span>
          </div>
          <div className="d-flex align-items-center gap-2">
            <Wallet size={14} style={{ color: '#059669', flexShrink: 0 }} />
            <span className="fw-medium">{j.salary_range}</span>
          </div>
        </div>
      </div>

      {/* Bottom: Direct Real Website Apply Link */}
      <div className="pt-2 border-top d-flex flex-column gap-2" style={{ borderColor: '#dcfce7' }}>
        {isApplied ? (
          <>
            <div
              className="p-2 rounded-3 d-flex align-items-center justify-content-between gap-2"
              style={{ background: '#ecfdf5', border: '1px solid #86efac' }}
            >
              <span className="small fw-bold d-inline-flex align-items-center gap-1" style={{ color: '#047857' }}>
                <CheckCircle size={14} />
                Applied
              </span>
              {onOpenApplications && (
                <button
                  type="button"
                  className="btn btn-sm py-0 px-2 fw-semibold"
                  style={{
                    fontSize: '0.74rem',
                    background: '#ffffff',
                    color: '#065f46',
                    border: '1px solid #86efac',
                    borderRadius: '6px',
                  }}
                  onClick={onOpenApplications}
                >
                  View Reports
                </button>
              )}
            </div>
            <div className="text-muted" style={{ fontSize: '0.7rem' }}>
              External portal · Company confirmation unavailable
            </div>
            <a
              href={j.redirect_url}
              target="_blank"
              rel="noopener noreferrer"
              className="btn btn-sm w-100 d-inline-flex align-items-center justify-content-center gap-1 fw-semibold text-decoration-none"
              style={{
                background: '#ffffff',
                color: '#065f46',
                border: '1px solid #86efac',
                borderRadius: '8px',
                fontSize: '0.8rem',
              }}
            >
              <span>Open Apply Website</span>
              <ExternalLink size={13} />
            </a>
          </>
        ) : (
          <a
            href={j.redirect_url}
            target="_blank"
            rel="noopener noreferrer"
            onClick={() => onDirectApply(j)}
            className="btn btn-sm w-100 d-inline-flex align-items-center justify-content-center gap-1 fw-bold text-white text-decoration-none"
            style={{
              background: 'linear-gradient(135deg, #10b981, #059669)',
              border: 'none',
              borderRadius: '8px',
              padding: '0.52rem 0.9rem',
            }}
          >
            <span>Apply Now</span>
            <ExternalLink size={14} />
          </a>
        )}
      </div>
    </article>
  );
}

function RoleJobGroup({ roleName, jobs, onDirectApply, appliedJobs = {}, onOpenApplications = null }) {
  return (
    <section className="tw-listing-group mb-4">
      <div className="tw-listing-group__head d-flex flex-wrap justify-content-between align-items-center mb-3 gap-2">
        <div>
          <h3 className="tw-listing-group__title mb-0 d-inline-block me-2">{roleName}</h3>
          <span
            className="badge rounded-pill"
            style={{ background: '#ecfdf5', color: '#065f46', border: '1px solid #a7f3d0', fontSize: '0.78rem' }}
          >
            {(jobs || []).length} openings
          </span>
        </div>
      </div>

      <div className="row g-3">
        {(jobs || []).length > 0 ? (
          jobs.map((job, i) => {
            const jNorm = normalizeJob(job);
            const key = buildJobKey(jNorm.company_name, jNorm.job_title);
            const isApplied = Boolean(appliedJobs[key]);
            return (
              <div key={`${roleName}-${jNorm.job_title}-${i}`} className="col-md-6 col-lg-4 col-xl-3">
                <JobCard
                  job={job}
                  index={i}
                  onDirectApply={onDirectApply}
                  isApplied={isApplied}
                  onOpenApplications={onOpenApplications}
                />
              </div>
            );
          })
        ) : (
          <div className="col-12">
            <div className="p-4 text-center text-muted border rounded-3" style={{ background: '#f7fef9', borderColor: '#bbf7d0' }}>
              No openings match your current location/search filters for {roleName}.
            </div>
          </div>
        )}
      </div>
    </section>
  );
}

export default function LiveJobOpenings({
  recommendedRoles = [],
  jobsByRole = {},
  jobsMessage = null,
  jobsCount = 0,
  loading = false,
  title = 'Live Job Openings — India',
  subtitle = null,
  candidateProfile = {},
  appliedJobsMap = {},
  authUserEmail,
  onApplySuccess = null,
  onOpenApplications = null,
}) {
  const isHostedApp = typeof authUserEmail === 'string';
  const cleanAuthEmail = isHostedApp ? authUserEmail.trim().toLowerCase() : '';
  const storageScopeEmail = isHostedApp ? cleanAuthEmail : (candidateProfile?.email || '');

  const [searchQuery, setSearchQuery] = useState('');
  const [selectedCity, setSelectedCity] = useState('All');
  const [selectedRoleTab, setSelectedRoleTab] = useState('All');
  const [localAppliedJobs, setLocalAppliedJobs] = useState(() =>
    (isHostedApp && !cleanAuthEmail ? {} : getAppliedJobsMapFromStorage(storageScopeEmail))
  );

  useEffect(() => {
    if (isHostedApp && !cleanAuthEmail) {
      setLocalAppliedJobs({});
      return;
    }
    setLocalAppliedJobs(getAppliedJobsMapFromStorage(storageScopeEmail));
    const emailParam = isHostedApp ? cleanAuthEmail : (candidateProfile?.email || '');
    if (!emailParam) return;
    apiService
      .getAppliedJobs(emailParam)
      .then((res) => {
        if (res?.applied_keys && Array.isArray(res.applied_keys)) {
          if (res.applications_map) {
            setLocalAppliedJobs((prev) => ({ ...prev, ...res.applications_map }));
          } else {
            const map = {};
            res.applied_keys.forEach((k) => {
              map[k] = { status: 'Applied', job_key: k };
            });
            setLocalAppliedJobs((prev) => ({ ...prev, ...map }));
          }
        }
      })
      .catch(() => {});
  }, [isHostedApp, cleanAuthEmail, storageScopeEmail, candidateProfile?.email]);

  const effectiveAppliedJobs = useMemo(() => {
    return { ...appliedJobsMap, ...localAppliedJobs };
  }, [appliedJobsMap, localAppliedJobs]);

  const handleDirectApply = (job) => {
    const key = buildJobKey(job.company_name, job.job_title);
    if (isHostedApp && !cleanAuthEmail) {
      setLocalAppliedJobs((prev) => ({ ...prev, [key]: { ...job, status: 'Applied', job_key: key } }));
    } else {
      saveStoredAppliedJob(job, storageScopeEmail);
      const updatedMap = getAppliedJobsMapFromStorage(storageScopeEmail);
      setLocalAppliedJobs((prev) => ({ ...prev, ...updatedMap }));
    }
    onApplySuccess?.(job, { status: 'Applied', job_key: key });

    // Also persist to backend if candidate email is available
    const candidateEmail = candidateProfile?.email || '';
    let hasAuthToken = false;
    try {
      const authRaw = localStorage.getItem('ra_auth');
      hasAuthToken = Boolean(authRaw && JSON.parse(authRaw)?.token);
    } catch {
      hasAuthToken = false;
    }

    if (hasAuthToken) {
      applicationsApi
        .submitApplication({
          job_id: key,
          company: job.company_name,
          job_title: job.job_title,
          job_description_reference: job.role_category || '',
          job_location: job.location || 'India',
          salary_range: job.salary_range || 'Competitive CTC',
          employment_type: job.job_employment_type || 'Full-time',
          apply_url: job.redirect_url || '',
          portal_name: job.portal || 'Official Website',
          application_method: 'external_portal',
          candidate_name: candidateProfile?.name || 'Candidate',
          candidate_email: candidateEmail,
          candidate_phone: candidateProfile?.phone || '',
          resume_id: candidateProfile?.resumeId || null,
          resume_reference: candidateProfile?.predictedRole
            ? `${candidateProfile.predictedRole} Resume`
            : 'Uploaded Resume',
          ats_score: Number(candidateProfile?.atsScore || 0),
          candidate_marked_submitted: false,
        })
        .catch(() => {});
    } else if (candidateEmail) {
      apiService
        .applyToJob({
          job_title: job.job_title,
          company_name: job.company_name,
          job_location: job.location,
          redirect_url: job.redirect_url,
          candidate_name: candidateProfile?.name || 'Candidate',
          candidate_email: candidateEmail,
          candidate_phone: candidateProfile?.phone || '',
          candidate_college: candidateProfile?.college || '',
          target_role: job.role_category || candidateProfile?.predictedRole || '',
          ats_score: candidateProfile?.atsScore || 0,
          matched_skills: candidateProfile?.matchedSkills || [],
          expected_ctc: job.salary_range || 'Competitive CTC',
          work_mode: job.job_employment_type || 'Full-time',
        })
        .catch(() => {});
    }
  };

  const roleOrder = useMemo(() => {
    if ((recommendedRoles || []).length > 0) return recommendedRoles;
    return Object.keys(jobsByRole || {});
  }, [recommendedRoles, jobsByRole]);

  const allJobsFlat = useMemo(() => {
    const list = [];
    Object.entries(jobsByRole || {}).forEach(([role, jobs]) => {
      (jobs || []).forEach((j) => {
        list.push({ ...j, role_category: j.role_category || role });
      });
    });
    return list;
  }, [jobsByRole]);

  const cities = useMemo(() => {
    const set = new Set();
    allJobsFlat.forEach((j) => {
      const loc = (j.location || '').toLowerCase();
      if (loc.includes('bengaluru') || loc.includes('bangalore')) set.add('Bengaluru');
      else if (loc.includes('hyderabad')) set.add('Hyderabad');
      else if (loc.includes('pune')) set.add('Pune');
      else if (loc.includes('mumbai')) set.add('Mumbai');
      else if (loc.includes('gurugram') || loc.includes('gurgaon') || loc.includes('noida') || loc.includes('delhi')) set.add('Delhi NCR');
      else if (loc.includes('chennai')) set.add('Chennai');
      else if (loc.includes('remote')) set.add('Remote');
    });
    return ['All', ...Array.from(set)];
  }, [allJobsFlat]);

  const filteredJobsByRole = useMemo(() => {
    const out = {};
    const query = searchQuery.trim().toLowerCase();

    roleOrder.forEach((role) => {
      if (selectedRoleTab !== 'All' && selectedRoleTab !== role) return;

      const rawList = jobsByRole[role] || [];
      const filtered = rawList.filter((job) => {
        const titleMatch =
          !query ||
          (job.job_title || '').toLowerCase().includes(query) ||
          (job.company_name || '').toLowerCase().includes(query) ||
          (job.role_category || '').toLowerCase().includes(query);
        const cityMatch =
          selectedCity === 'All' || (job.location || '').toLowerCase().includes(selectedCity.toLowerCase());
        return titleMatch && cityMatch;
      });
      out[role] = filtered;
    });
    return out;
  }, [jobsByRole, roleOrder, searchQuery, selectedCity, selectedRoleTab]);

  const totalFilteredCount = useMemo(() => {
    return Object.values(filteredJobsByRole).reduce((sum, l) => sum + (l?.length || 0), 0);
  }, [filteredJobsByRole]);

  const totalJobs = jobsCount ?? allJobsFlat.length;
  const appliedCount = Object.keys(effectiveAppliedJobs).length;

  return (
    <section className="tw-listings" id="live-jobs">
      <div className="d-flex flex-wrap align-items-center justify-content-between gap-2 mb-3">
        <div>
          <h3 className="tw-section-title mb-1" style={{ fontSize: '1.4rem' }}>{title}</h3>
          <p className="text-muted small mb-0">
            {subtitle || `${totalJobs} openings with direct official apply links`}
          </p>
        </div>

        {onOpenApplications && (
          <button
            type="button"
            className="btn btn-sm d-inline-flex align-items-center gap-2 fw-bold"
            style={{
              borderRadius: '999px',
              padding: '0.45rem 1rem',
              background: '#ecfdf5',
              color: '#065f46',
              border: '1px solid #86efac',
            }}
            onClick={onOpenApplications}
          >
            <Briefcase size={15} />
            <span>Applied Jobs</span>
            <span className="badge rounded-pill text-white" style={{ background: '#059669', fontSize: '0.72rem' }}>
              {appliedCount}
            </span>
          </button>
        )}
      </div>

      {/* Filter and Search Bar */}
      <div
        className="tw-job-filter-bar mb-4 p-3 rounded-4"
        style={{ background: '#ffffff', border: '1px solid #bbf7d0' }}
      >
        <div className="row g-2 align-items-center">
          <div className="col-md-5">
            <div className="input-group input-group-sm">
              <span className="input-group-text bg-transparent border-end-0">
                <Search size={15} className="text-muted" />
              </span>
              <input
                type="text"
                className="form-control border-start-0"
                placeholder="Search job title or company..."
                value={searchQuery}
                onChange={(e) => setSearchQuery(e.target.value)}
              />
            </div>
          </div>
          <div className="col-md-4">
            <div className="input-group input-group-sm">
              <span className="input-group-text bg-transparent border-end-0">
                <Filter size={15} className="text-muted" />
              </span>
              <select
                className="form-select border-start-0"
                value={selectedCity}
                onChange={(e) => setSelectedCity(e.target.value)}
              >
                <option value="All">All Locations (India &amp; Remote)</option>
                {cities
                  .filter((c) => c !== 'All')
                  .map((c) => (
                    <option key={c} value={c}>{c}</option>
                  ))}
              </select>
            </div>
          </div>
          <div className="col-md-3 text-md-end text-muted small">
            <span>Showing <strong>{totalFilteredCount}</strong> openings</span>
          </div>
        </div>

        {roleOrder.length > 1 && (
          <div className="d-flex flex-wrap gap-2 mt-3 pt-2 border-top" style={{ borderColor: '#dcfce7' }}>
            <span className="small text-muted align-self-center me-1">Role:</span>
            <button
              type="button"
              className={`btn btn-sm ${selectedRoleTab === 'All' ? 'btn-success' : 'btn-outline-secondary'}`}
              onClick={() => setSelectedRoleTab('All')}
            >
              All Roles ({totalJobs})
            </button>
            {roleOrder.map((r) => (
              <button
                key={r}
                type="button"
                className={`btn btn-sm ${selectedRoleTab === r ? 'btn-success' : 'btn-outline-secondary'}`}
                onClick={() => setSelectedRoleTab(r)}
              >
                {r} ({(jobsByRole[r] || []).length})
              </button>
            ))}
          </div>
        )}
      </div>

      {loading && (
        <p className="tw-listing-notice tw-listing-notice--loading" role="status">
          Fetching live career listings for your roles…
        </p>
      )}

      {!loading && jobsMessage && (
        <p className="tw-listing-notice" role="status">{jobsMessage}</p>
      )}

      {Object.keys(filteredJobsByRole).map((roleName) => (
        <RoleJobGroup
          key={roleName}
          roleName={roleName}
          jobs={filteredJobsByRole[roleName] || []}
          onDirectApply={handleDirectApply}
          appliedJobs={effectiveAppliedJobs}
          onOpenApplications={onOpenApplications}
        />
      ))}
    </section>
  );
}
