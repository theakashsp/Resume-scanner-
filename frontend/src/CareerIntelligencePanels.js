import React, { useState, useEffect } from 'react';
import {
  AlertCircle,
  Award,
  BookmarkPlus,
  CheckCircle2,
  Compass,
  FolderGit2,
  GitBranch,
  Info,
  Layers,
  ShieldCheck,
  Sparkles,
  Trash2,
  TrendingUp,
  Unlock,
} from 'lucide-react';
import { apiService } from './api/client';

const VERSIONS_LOCAL_KEY = 'ra_resume_versions';

/**
 * 1. Explainable AI Recommendations Panel
 */
export function ExplainableAiPanel({ recommendations = [] }) {
  if (!recommendations.length) return null;

  return (
    <div className="cm-radar-shell mt-4">
      <div className="d-flex justify-content-between align-items-center mb-3 flex-wrap gap-2">
        <div>
          <h3 className="mb-0 fw-bold" style={{ color: '#0f172a', fontSize: '1.15rem' }}>
            Explainable AI Recommendations
          </h3>
          <p className="text-muted small mb-0">
            Transparent reasoning showing exactly why each role is recommended for your resume
          </p>
        </div>
        <span className="badge rounded-pill" style={{ background: '#e6f4ea', color: '#166534' }}>
          <Sparkles size={12} className="me-1" /> Glass-Box AI
        </span>
      </div>

      <div className="row g-3">
        {recommendations.map((rec) => (
          <div key={rec.role} className="col-md-6">
            <div className="p-3 rounded-4 h-100" style={{ background: '#f8fafc', border: '1px solid #e2e8f0' }}>
              <div className="d-flex justify-content-between align-items-center mb-2 gap-2">
                <h5 className="fw-bold mb-0" style={{ color: '#0f172a', fontSize: '0.98rem' }}>{rec.role}</h5>
                <span className="badge rounded-pill" style={{ background: '#059669' }}>
                  {rec.confidence_score}% Match
                </span>
              </div>
              <ul className="small ps-3 mb-2" style={{ color: '#334155' }}>
                {(rec.why_recommended || []).map((reason, idx) => (
                  <li key={idx} className="mb-1">{reason}</li>
                ))}
              </ul>
              {rec.score_drivers && (
                <div className="d-flex flex-wrap gap-2 mt-2 pt-2 border-top" style={{ fontSize: '0.72rem', color: '#64748b' }}>
                  <span>Skill Overlap: <strong>{rec.score_drivers.skill_overlap_weight}</strong></span>
                  <span>Domain Fit: <strong>{rec.score_drivers.domain_alignment_weight}</strong></span>
                  <span>Structure/Exp: <strong>{rec.score_drivers.experience_and_structure_weight}</strong></span>
                </div>
              )}
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}

/**
 * 2. Application Readiness Score + 3. Interview Probability Insights
 */
export function ReadinessAndInterviewPanel({ readiness, interviewInsights }) {
  if (!readiness && !interviewInsights) return null;

  const statusColors = {
    'Ready to Apply': { bg: '#ecfdf5', border: '#6ee7b7', text: '#047857' },
    'Almost Ready': { bg: '#fffbeb', border: '#fcd34d', text: '#b45309' },
    'Prep Recommended': { bg: '#fef2f2', border: '#fecaca', text: '#b91c1c' },
  };
  const st = statusColors[readiness?.status] || statusColors['Almost Ready'];

  return (
    <div className="row g-4 mb-4">
      {readiness && (
        <div className="col-lg-6">
          <div className="cm-radar-shell h-100">
            <div className="d-flex justify-content-between align-items-start gap-2 mb-3">
              <div>
                <h4 className="fw-bold mb-0" style={{ color: '#0f172a', fontSize: '1.1rem' }}>
                  <ShieldCheck size={18} className="me-1 text-success" />
                  Application Readiness Score
                </h4>
                <p className="text-muted small mb-0">Evaluates whether your resume is ready to submit</p>
              </div>
              <div className="text-end">
                <div className="fw-bold fs-4" style={{ color: st.text, lineHeight: 1 }}>{readiness.readiness_score}%</div>
                <span
                  className="badge rounded-pill mt-1"
                  style={{ background: st.bg, color: st.text, border: `1px solid ${st.border}` }}
                >
                  {readiness.status}
                </span>
              </div>
            </div>

            <div className="p-2 px-3 rounded-3 small mb-3" style={{ background: st.bg, color: st.text, border: `1px solid ${st.border}` }}>
              {readiness.next_action}
            </div>

            <div className="d-flex flex-column gap-2">
              {(readiness.checklist || []).map((item) => (
                <div key={item.label} className="d-flex align-items-start gap-2 small p-2 rounded-3" style={{ background: '#f8fafc' }}>
                  {item.passed ? (
                    <CheckCircle2 size={16} className="text-success flex-shrink-0 mt-1" />
                  ) : (
                    <AlertCircle size={16} className="text-warning flex-shrink-0 mt-1" />
                  )}
                  <div>
                    <div className="fw-bold" style={{ color: '#0f172a' }}>{item.label}</div>
                    <div className="text-muted" style={{ fontSize: '0.76rem' }}>{item.detail}</div>
                  </div>
                </div>
              ))}
            </div>
          </div>
        </div>
      )}

      {interviewInsights && (
        <div className="col-lg-6">
          <div className="cm-match-card h-100 d-flex flex-column justify-content-between">
            <div>
              <div className="d-flex justify-content-between align-items-start gap-2 mb-3">
                <div>
                  <h4 className="fw-bold mb-0 text-white" style={{ fontSize: '1.1rem' }}>
                    <Award size={18} className="me-1" style={{ color: '#34d399' }} />
                    Interview Probability Insights
                  </h4>
                  <p className="small mb-0" style={{ color: '#94a3b8' }}>
                    Profile competitiveness estimate across ATS screening bars
                  </p>
                </div>
                <div className="text-end">
                  <div className="fw-bold fs-4" style={{ color: '#34d399', lineHeight: 1 }}>
                    {interviewInsights.competitiveness_score}%
                  </div>
                  <span className="badge rounded-pill mt-1" style={{ background: 'rgba(16,185,129,0.18)', color: '#a7f3d0' }}>
                    {interviewInsights.tier}
                  </span>
                </div>
              </div>

              <div className="d-flex flex-column gap-2 mb-3">
                {(interviewInsights.factors || []).map((f) => (
                  <div key={f.factor} className="p-2 px-3 rounded-3" style={{ background: 'rgba(255,255,255,0.04)', border: '1px solid rgba(148,163,184,0.14)' }}>
                    <div className="d-flex justify-content-between align-items-center">
                      <span className="fw-semibold small text-white">{f.factor}</span>
                      <span className="small fw-bold" style={{ color: f.impact === 'Positive' ? '#34d399' : '#fbbf24' }}>
                        {f.impact}
                      </span>
                    </div>
                    <div style={{ fontSize: '0.75rem', color: '#94a3b8' }}>{f.detail}</div>
                  </div>
                ))}
              </div>
            </div>

            <div className="p-2 px-3 rounded-3 d-flex align-items-start gap-2" style={{ background: 'rgba(245,158,11,0.12)', border: '1px solid rgba(245,158,11,0.3)', fontSize: '0.74rem', color: '#fde68a' }}>
              <Info size={15} className="flex-shrink-0 mt-1" />
              <span>{interviewInsights.disclaimer}</span>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}

/**
 * 4. Skill Gap Impact Predictor
 */
export function SkillGapImpactPanel({ impact }) {
  if (!impact?.items?.length) return null;

  return (
    <div className="cm-radar-shell mt-4">
      <div className="d-flex justify-content-between align-items-center flex-wrap gap-2 mb-3">
        <div>
          <h4 className="fw-bold mb-0" style={{ color: '#0f172a', fontSize: '1.15rem' }}>
            <Unlock size={18} className="me-1 text-primary" />
            Skill Gap Impact Predictor
          </h4>
          <p className="text-muted small mb-0">
            Predicts which missing skill improvements unlock additional roles and boost your ATS score
          </p>
        </div>
        <div className="d-flex gap-2">
          <span className="badge rounded-pill" style={{ background: '#dbeafe', color: '#1d4ed8' }}>
            +{impact.total_unlockable_roles} Unlockable Roles
          </span>
          <span className="badge rounded-pill" style={{ background: '#dcfce7', color: '#15803d' }}>
            Projected Score: {impact.max_projected_score}%
          </span>
        </div>
      </div>

      <div className="row g-3">
        {impact.items.map((item) => (
          <div key={item.skill} className="col-md-4">
            <div className="p-3 rounded-4 h-100" style={{ background: '#f8fafc', border: '1px solid #e2e8f0' }}>
              <div className="d-flex justify-content-between align-items-center mb-2">
                <span className="cm-skill-pill-name">{item.skill}</span>
                <span className="fw-bold small text-success">+{item.estimated_score_boost}% ATS</span>
              </div>
              <div className="small fw-semibold mb-1" style={{ color: item.impact_tier === 'High Impact' ? '#2563eb' : '#64748b' }}>
                {item.impact_tier}
              </div>
              <p className="text-muted small mb-2">{item.reason}</p>
              <div className="small fw-semibold text-dark mb-1">Unlocks Roles:</div>
              <div className="d-flex flex-wrap gap-1">
                {(item.unlocked_roles || []).map((r) => (
                  <span key={r} className="badge bg-white text-dark border" style={{ fontSize: '0.7rem' }}>
                    {r}
                  </span>
                ))}
              </div>
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}

/**
 * 5. Project Improvement Advisor (Real Job Requirements)
 */
export function ProjectImprovementAdvisorPanel({ projects = [] }) {
  if (!projects.length) return null;

  return (
    <div className="cm-radar-shell mb-4">
      <div className="d-flex justify-content-between align-items-center flex-wrap gap-2 mb-3">
        <div>
          <h3 className="fw-bold mb-0" style={{ color: '#0f172a', fontSize: '1.2rem' }}>
            <FolderGit2 size={19} className="me-1 text-success" />
            Project Improvement Advisor
          </h3>
          <p className="text-muted small mb-0">
            Targeted portfolio builds mapped directly to real job requirements and missing skills
          </p>
        </div>
        <span className="badge rounded-pill" style={{ background: '#e6f4ea', color: '#166534' }}>
          Job-Aligned Projects
        </span>
      </div>

      <div className="row g-3">
        {projects.map((proj) => (
          <div key={proj.title} className="col-lg-4">
            <div className="p-3 rounded-4 h-100 d-flex flex-column justify-content-between" style={{ background: '#f8fafc', border: '1px solid #e2e8f0' }}>
              <div>
                <div className="d-flex justify-content-between align-items-center gap-2 mb-2">
                  <span className="badge rounded-pill" style={{ background: '#0f172a' }}>{proj.target_role}</span>
                  <span className="fw-bold small text-success">+{proj.estimated_ats_boost}% ATS</span>
                </div>
                <h5 className="fw-bold" style={{ fontSize: '0.96rem', color: '#0f172a' }}>{proj.title}</h5>
                <div className="small fw-semibold mb-2" style={{ color: '#2563eb' }}>
                  Aligned with: {proj.real_job_alignment}
                </div>
                <p className="text-muted small mb-2">{proj.why_it_helps}</p>
                <ul className="ps-3 small mb-2" style={{ color: '#334155' }}>
                  {(proj.deliverables || []).map((d, i) => (
                    <li key={i} className="mb-1">{d}</li>
                  ))}
                </ul>
              </div>
              <div className="d-flex flex-wrap gap-1 pt-2 border-top">
                {(proj.target_skills || []).map((s) => (
                  <span key={s} className="cm-skill-pill-name">{s}</span>
                ))}
              </div>
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}

/**
 * 6. Career Path Simulator (Backend vs Full Stack vs AI vs Cloud)
 */
export function CareerPathSimulatorPanel({ simulator }) {
  if (!simulator?.paths?.length) return null;

  return (
    <div className="cm-radar-shell mb-4">
      <div className="d-flex justify-content-between align-items-center flex-wrap gap-2 mb-3">
        <div>
          <h3 className="fw-bold mb-0" style={{ color: '#0f172a', fontSize: '1.2rem' }}>
            <Compass size={19} className="me-1 text-success" />
            Career Path Simulator
          </h3>
          <p className="text-muted small mb-0">
            Side-by-side comparison across Backend, Full Stack, AI/ML, and Cloud tracks
          </p>
        </div>
        <span className="badge rounded-pill" style={{ background: '#e6f4ea', color: '#166534' }}>
          Best Fit: {simulator.best_fit_path}
        </span>
      </div>

      <div className="row g-3">
        {simulator.paths.map((path, idx) => {
          const isTop = idx === 0;
          return (
            <div key={path.path_id} className="col-md-6">
              <div
                className="p-3 rounded-4 h-100"
                style={{
                  background: isTop ? '#0d1a1d' : '#f8fafc',
                  color: isTop ? '#f8fafc' : '#0f172a',
                  border: isTop ? '1px solid rgba(52,211,153,0.4)' : '1px solid #e2e8f0',
                }}
              >
                <div className="d-flex justify-content-between align-items-start gap-2 mb-2">
                  <div>
                    <span
                      className="badge rounded-pill mb-1"
                      style={{ background: isTop ? '#10b981' : '#e2e8f0', color: isTop ? '#052e16' : '#334155' }}
                    >
                      {path.readiness_level}
                    </span>
                    <h5 className="fw-bold mb-0">{path.path_name}</h5>
                  </div>
                  <div className="text-end">
                    <div className="fw-bold fs-4" style={{ color: isTop ? '#34d399' : '#2563eb', lineHeight: 1 }}>
                      {path.fit_score}%
                    </div>
                    <div style={{ fontSize: '0.72rem', color: isTop ? '#94a3b8' : '#64748b' }}>
                      ~{path.estimated_upskill_weeks} wks · {path.salary_band_india}
                    </div>
                  </div>
                </div>

                <div className="progress mb-2" style={{ height: '7px', background: isTop ? 'rgba(255,255,255,0.12)' : '#e2e8f0' }}>
                  <div
                    className="progress-bar"
                    style={{ width: `${path.fit_score}%`, background: isTop ? '#34d399' : '#2563eb' }}
                  />
                </div>

                <p className="small mb-2" style={{ color: isTop ? '#cbd5e1' : '#475569' }}>{path.focus}</p>

                <div className="small mb-1">
                  <strong>Matched:</strong>{' '}
                  <span style={{ color: isTop ? '#a7f3d0' : '#059669' }}>
                    {(path.matched_skills || []).join(', ') || 'Foundational overlap'}
                  </span>
                </div>
                <div className="small">
                  <strong>To Learn:</strong>{' '}
                  <span style={{ color: isTop ? '#fcd34d' : '#dc2626' }}>
                    {(path.missing_skills || []).join(', ') || 'Ready for role interviews'}
                  </span>
                </div>
              </div>
            </div>
          );
        })}
      </div>
    </div>
  );
}

/**
 * 7. Hiring Trend Forecast
 */
export function HiringTrendForecastPanel({ forecast }) {
  if (!forecast?.emerging_skills?.length) return null;

  return (
    <div className="cm-radar-shell mb-4">
      <div className="d-flex justify-content-between align-items-center flex-wrap gap-2 mb-3">
        <div>
          <h3 className="fw-bold mb-0" style={{ color: '#0f172a', fontSize: '1.2rem' }}>
            <TrendingUp size={19} className="me-1 text-primary" />
            Hiring Trend Forecast
          </h3>
          <p className="text-muted small mb-0">{forecast.forecast_summary}</p>
        </div>
        <span className="badge rounded-pill" style={{ background: '#ede9fe', color: '#5b21b6' }}>
          {forecast.domain}
        </span>
      </div>

      <div className="d-flex flex-column gap-2">
        {forecast.emerging_skills.map((item) => (
          <div key={item.skill} className="p-3 rounded-3" style={{ background: '#f8fafc', border: '1px solid #e2e8f0' }}>
            <div className="d-flex justify-content-between align-items-center flex-wrap gap-2 mb-1">
              <div className="d-flex align-items-center gap-2">
                <span className="fw-bold" style={{ color: '#0f172a' }}>{item.skill}</span>
                <span className="badge bg-light text-dark border">{item.demand_level}</span>
                {item.candidate_has ? (
                  <span className="badge" style={{ background: '#dcfce7', color: '#15803d' }}>On Your Resume</span>
                ) : (
                  <span className="badge" style={{ background: '#fef3c7', color: '#b45309' }}>Emerging Opportunity</span>
                )}
              </div>
              <span className="fw-bold small" style={{ color: '#4338ca' }}>{item.momentum_pct}% Demand Index</span>
            </div>
            <div className="progress mb-1" style={{ height: '6px', background: '#e2e8f0' }}>
              <div
                className="progress-bar"
                style={{ width: `${item.momentum_pct}%`, background: 'linear-gradient(90deg, #2563eb, #10b981)' }}
              />
            </div>
            <div className="text-muted" style={{ fontSize: '0.76rem' }}>{item.note}</div>
          </div>
        ))}
      </div>
    </div>
  );
}

/**
 * 8. Resume Version Manager
 */
export function ResumeVersionManagerPanel({
  currentResults,
  readinessScore = 0,
  userEmail = '',
}) {
  const [versions, setVersions] = useState([]);
  const [versionName, setVersionName] = useState('');
  const [targetRole, setTargetRole] = useState(currentResults?.predicted_role || 'Backend Developer');
  const [notes, setNotes] = useState('');
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    if (currentResults?.predicted_role) {
      setTargetRole(currentResults.predicted_role);
    }
  }, [currentResults?.predicted_role]);

  useEffect(() => {
    let mounted = true;
    // Load local cache first, then sync with backend store
    try {
      const cached = JSON.parse(localStorage.getItem(VERSIONS_LOCAL_KEY) || '[]');
      if (Array.isArray(cached) && mounted) setVersions(cached);
    } catch {
      /* ignore */
    }
    apiService
      .listResumeVersions(userEmail)
      .then((res) => {
        if (mounted && Array.isArray(res?.versions)) {
          setVersions(res.versions);
          localStorage.setItem(VERSIONS_LOCAL_KEY, JSON.stringify(res.versions));
        }
      })
      .catch(() => {});
    return () => {
      mounted = false;
    };
  }, [userEmail]);

  const handleSaveVersion = async (e) => {
    e.preventDefault();
    if (!currentResults) return;
    const cleanName = versionName.trim() || `${targetRole} — v${versions.length + 1}`;
    setSaving(true);
    const payload = {
      version_name: cleanName,
      target_role: targetRole.trim() || currentResults.predicted_role || 'Software Developer',
      domain: currentResults.detected_domain || 'Information Technology',
      ats_score: currentResults.ats_score ?? 0,
      readiness_score: readinessScore || currentResults.ats_score || 0,
      matched_skills: currentResults.matched_skills || [],
      missing_skills: currentResults.missing_skills || [],
      notes: notes.trim(),
      user_email: userEmail || currentResults.candidate_email || '',
    };

    try {
      const res = await apiService.saveResumeVersion(payload);
      const savedEntry = res?.version || { ...payload, id: `local-${Date.now()}`, created_at: Math.floor(Date.now() / 1000) };
      const next = [savedEntry, ...versions];
      setVersions(next);
      localStorage.setItem(VERSIONS_LOCAL_KEY, JSON.stringify(next));
      setVersionName('');
      setNotes('');
    } catch {
      const fallbackEntry = { ...payload, id: `local-${Date.now()}`, created_at: Math.floor(Date.now() / 1000) };
      const next = [fallbackEntry, ...versions];
      setVersions(next);
      localStorage.setItem(VERSIONS_LOCAL_KEY, JSON.stringify(next));
      setVersionName('');
      setNotes('');
    } finally {
      setSaving(false);
    }
  };

  const handleDelete = async (id) => {
    const next = versions.filter((v) => v.id !== id);
    setVersions(next);
    localStorage.setItem(VERSIONS_LOCAL_KEY, JSON.stringify(next));
    try {
      await apiService.deleteResumeVersion(id);
    } catch {
      /* ignore if local-only */
    }
  };

  return (
    <div className="cm-radar-shell mb-4">
      <div className="d-flex justify-content-between align-items-center flex-wrap gap-2 mb-3">
        <div>
          <h3 className="fw-bold mb-0" style={{ color: '#0f172a', fontSize: '1.2rem' }}>
            <GitBranch size={19} className="me-1 text-primary" />
            Resume Version Manager
          </h3>
          <p className="text-muted small mb-0">
            Save and compare role-tailored resume versions (e.g., Backend vs Full Stack vs AI)
          </p>
        </div>
        <span className="badge rounded-pill" style={{ background: '#ede9fe', color: '#5b21b6' }}>
          <Layers size={12} className="me-1" /> {versions.length} Saved Version(s)
        </span>
      </div>

      {currentResults && (
        <form onSubmit={handleSaveVersion} className="row g-2 mb-4 p-3 rounded-4" style={{ background: '#f8fafc', border: '1px solid #e2e8f0' }}>
          <div className="col-md-4">
            <input
              type="text"
              className="form-control form-control-sm"
              placeholder="Version label (e.g. Backend Python v2)"
              value={versionName}
              onChange={(e) => setVersionName(e.target.value)}
            />
          </div>
          <div className="col-md-3">
            <input
              type="text"
              className="form-control form-control-sm"
              placeholder="Target Role"
              value={targetRole}
              onChange={(e) => setTargetRole(e.target.value)}
            />
          </div>
          <div className="col-md-3">
            <input
              type="text"
              className="form-control form-control-sm"
              placeholder="Notes (optional)"
              value={notes}
              onChange={(e) => setNotes(e.target.value)}
            />
          </div>
          <div className="col-md-2 d-grid">
            <button type="submit" className="btn btn-primary btn-sm fw-semibold" disabled={saving}>
              <BookmarkPlus size={14} className="me-1" />
              {saving ? 'Saving…' : 'Save Snapshot'}
            </button>
          </div>
        </form>
      )}

      {versions.length === 0 ? (
        <p className="text-muted small mb-0">
          No resume versions saved yet. Save your current scan above to track and compare role-specific iterations.
        </p>
      ) : (
        <div className="table-responsive">
          <table className="cm-prof-table">
            <thead>
              <tr>
                <th>Version Name</th>
                <th>Target Role</th>
                <th>ATS Score</th>
                <th>Readiness</th>
                <th>Key Skills</th>
                <th>Action</th>
              </tr>
            </thead>
            <tbody>
              {versions.map((v) => (
                <tr key={v.id}>
                  <td>
                    <div className="fw-bold" style={{ color: '#0f172a' }}>{v.version_name}</div>
                    {v.notes && <div className="text-muted" style={{ fontSize: '0.72rem' }}>{v.notes}</div>}
                  </td>
                  <td><span className="cm-skill-pill-name">{v.target_role}</span></td>
                  <td><span className="fw-bold text-primary">{v.ats_score}%</span></td>
                  <td><span className="fw-bold text-success">{v.readiness_score}%</span></td>
                  <td style={{ fontSize: '0.76rem', color: '#475569' }}>
                    {(v.matched_skills || []).slice(0, 4).join(', ')}
                  </td>
                  <td>
                    <button
                      type="button"
                      className="btn btn-outline-danger btn-sm"
                      onClick={() => handleDelete(v.id)}
                      aria-label={`Delete ${v.version_name}`}
                    >
                      <Trash2 size={13} />
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}
