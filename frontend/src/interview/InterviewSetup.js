import React, { useEffect, useState } from 'react';
import {
  Briefcase,
  CheckCircle2,
  Clock,
  FileText,
  Layers,
  Lock,
  MessageSquare,
  Mic,
  Play,
  Sliders,
  Sparkles,
  Upload,
} from 'lucide-react';
import interviewApi from './interviewApi';

const PRESET_ROLES = [
  'Backend Developer',
  'MERN Stack Developer',
  'Full Stack Developer',
  'Python Developer',
  'Software Engineer',
  'AI Application Developer',
  'Custom job role',
];

const INTERVIEW_TYPES = [
  'HR Interview',
  'Technical Interview',
  'Project-Based Interview',
  'Coding Interview',
  'Complete Mock Interview',
];

const DIFFICULTIES = ['Beginner', 'Intermediate', 'Advanced', 'Adaptive'];

const DURATIONS = [
  { minutes: 15, label: '15 min (5 Qs)' },
  { minutes: 30, label: '30 min (8 Qs)' },
  { minutes: 45, label: '45 min (12 Qs)' },
  { minutes: 60, label: '60 min (15 Qs)' },
];

export default function InterviewSetup({
  user,
  currentResults,
  onOpenAuth,
  onGoAnalyze,
  onSessionStarted,
}) {
  const [savedResumes, setSavedResumes] = useState([]);
  const [selectedResumeId, setSelectedResumeId] = useState('');
  const [selectedRolePreset, setSelectedRolePreset] = useState('Backend Developer');
  const [customRole, setCustomRole] = useState('');
  const [interviewType, setInterviewType] = useState('Technical Interview');
  const [difficulty, setDifficulty] = useState('Adaptive');
  const [durationMinutes, setDurationMinutes] = useState(30);
  const [mode, setMode] = useState('text');
  const [jobDescription, setJobDescription] = useState('');
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState('');

  // Auto-select role from analyzed resume if it aligns with a preset
  useEffect(() => {
    const predicted = (currentResults?.predicted_role || currentResults?.target_role || '').trim();
    if (!predicted) return;
    const match = PRESET_ROLES.find(
      (r) => r !== 'Custom job role' && r.toLowerCase() === predicted.toLowerCase()
    );
    if (match) {
      setSelectedRolePreset(match);
    } else {
      setSelectedRolePreset('Custom job role');
      setCustomRole(predicted);
    }
  }, [currentResults]);

  // Load user's previously saved analyzed resumes when authenticated
  useEffect(() => {
    if (!user) {
      setSavedResumes([]);
      return;
    }
    let mounted = true;
    interviewApi
      .listResumes()
      .then((list) => {
        if (!mounted) return;
        setSavedResumes(list);
        if (currentResults?.resume_id) {
          setSelectedResumeId(currentResults.resume_id);
        } else if (list.length > 0) {
          setSelectedResumeId(list[0].resume_id || '');
        }
      })
      .catch(() => {
        // Non-fatal: currentResults fallback remains available
      });
    return () => {
      mounted = false;
    };
  }, [user, currentResults]);

  const effectiveRole =
    selectedRolePreset === 'Custom job role' ? customRole.trim() : selectedRolePreset;

  const activeResumeContext = React.useMemo(() => {
    if (currentResults && (!selectedResumeId || selectedResumeId === currentResults.resume_id)) {
      if (currentResults.resume_context) {
        return currentResults.resume_context;
      }
      return {
        resume_id: currentResults.resume_id || null,
        candidate_name: currentResults.candidate_name || '',
        detected_domain: currentResults.detected_domain || 'Information Technology',
        predicted_role: currentResults.predicted_role || '',
        ats_score: Number(currentResults.ats_score || 0),
        matched_skills: currentResults.matched_skills || [],
        missing_skills: currentResults.missing_skills || [],
        projects: [],
        experience_years:
          Number(currentResults.career_intelligence?.candidate_summary?.experience_years || 0),
        seniority:
          currentResults.career_intelligence?.candidate_summary?.seniority || 'Entry-Level / Fresher',
        resume_excerpt: '',
      };
    }
    return savedResumes.find((r) => r.resume_id === selectedResumeId) || null;
  }, [currentResults, savedResumes, selectedResumeId]);

  const handleStart = async (e) => {
    e.preventDefault();
    setError('');
    if (!user) {
      onOpenAuth?.('signin');
      return;
    }
    if (!effectiveRole || effectiveRole.length < 2) {
      setError('Please select a target job role or enter a custom role title.');
      return;
    }

    setSubmitting(true);
    try {
      const payload = {
        target_role: effectiveRole,
        interview_type: interviewType,
        difficulty,
        duration_minutes: durationMinutes,
        mode,
        job_description: jobDescription.trim() || null,
        resume_id: activeResumeContext?.resume_id || selectedResumeId || null,
        resume_context: activeResumeContext || null,
      };
      const data = await interviewApi.createSession(payload);
      onSessionStarted?.(data);
    } catch (err) {
      setError(interviewApi.formatError(err));
    } finally {
      setSubmitting(false);
    }
  };

  if (!user) {
    return (
      <div className="iv-card text-center py-5">
        <div className="d-inline-flex align-items-center justify-content-center rounded-circle mb-3" style={{ width: 64, height: 64, background: '#dcfce7', color: '#047857' }}>
          <Lock size={28} />
        </div>
        <h3 className="fw-bold mb-2">Sign in to Start Your Adaptive AI Interview</h3>
        <p className="text-muted mx-auto mb-4" style={{ maxWidth: 520 }}>
          Interview sessions, resume-grounded follow-ups, evaluations, and your cross-session performance profile are privately saved to your account.
        </p>
        <div className="d-flex justify-content-center gap-2 flex-wrap">
          <button type="button" className="btn btn-success px-4" onClick={() => onOpenAuth?.('signin')}>
            Sign In
          </button>
          <button type="button" className="btn btn-outline-success px-4" onClick={() => onOpenAuth?.('register')}>
            Create Account
          </button>
        </div>
      </div>
    );
  }

  return (
    <form onSubmit={handleStart} className="row g-4">
      <div className="col-lg-8">
        <div className="iv-card">
          {/* Resume Context Reuse Banner */}
          <div className="iv-resume-banner mb-4">
            <div className="d-flex justify-content-between align-items-start flex-wrap gap-2">
              <div>
                <div className="fw-bold d-flex align-items-center gap-2" style={{ color: '#064e3b' }}>
                  <CheckCircle2 size={18} className="text-success" />
                  {activeResumeContext
                    ? 'Analyzed Resume Ready for Personalized Interview'
                    : 'No Analyzed Resume Attached Yet'}
                </div>
                {activeResumeContext ? (
                  <div className="small mt-1" style={{ color: '#065f46' }}>
                    <strong>{activeResumeContext.candidate_name || user.name}</strong>
                    {activeResumeContext.predicted_role ? ` · ${activeResumeContext.predicted_role}` : ''}
                    {activeResumeContext.ats_score ? ` · ATS ${activeResumeContext.ats_score}%` : ''}
                    {(activeResumeContext.matched_skills || []).length > 0 && (
                      <div className="d-flex flex-wrap gap-1 mt-2">
                        {activeResumeContext.matched_skills.slice(0, 8).map((sk) => (
                          <span key={sk} className="iv-chip iv-chip--green">
                            {sk}
                          </span>
                        ))}
                        {(activeResumeContext.projects || []).length > 0 && (
                          <span className="iv-chip iv-chip--blue">
                            {activeResumeContext.projects.length} Resume Project(s) Detected
                          </span>
                        )}
                      </div>
                    )}
                  </div>
                ) : (
                  <p className="small text-muted mb-0 mt-1">
                    You can start right away by role &amp; job description, or analyze your PDF resume once so questions reflect your real projects and skills.
                  </p>
                )}
              </div>
              <div className="d-flex gap-2 align-items-center">
                {savedResumes.length > 1 && (
                  <select
                    className="form-select form-select-sm"
                    aria-label="Select analyzed resume"
                    value={selectedResumeId}
                    onChange={(e) => setSelectedResumeId(e.target.value)}
                  >
                    {savedResumes.map((r) => (
                      <option key={r.resume_id} value={r.resume_id}>
                        {r.predicted_role || r.detected_domain || 'Resume'} ({r.ats_score || 0}% ATS)
                      </option>
                    ))}
                  </select>
                )}
                {!activeResumeContext && onGoAnalyze && (
                  <button type="button" className="btn btn-sm btn-outline-success d-inline-flex align-items-center gap-1" onClick={onGoAnalyze}>
                    <Upload size={14} /> Analyze Resume
                  </button>
                )}
              </div>
            </div>
          </div>

          {/* 1. Target Job Role */}
          <div className="mb-4">
            <div className="iv-section-title">
              <Briefcase size={18} className="text-success" />
              1. Target Interview Role
            </div>
            <div className="iv-pill-group">
              {PRESET_ROLES.map((role) => (
                <button
                  key={role}
                  type="button"
                  className={`iv-option-btn ${selectedRolePreset === role ? 'iv-option-btn--selected' : ''}`}
                  onClick={() => setSelectedRolePreset(role)}
                >
                  {role}
                </button>
              ))}
            </div>
            {selectedRolePreset === 'Custom job role' && (
              <div className="mt-2">
                <input
                  type="text"
                  className="form-control"
                  placeholder="Enter custom role (e.g. DevOps Engineer, Data Analyst, ML Engineer)"
                  value={customRole}
                  onChange={(e) => setCustomRole(e.target.value)}
                  maxLength={120}
                />
              </div>
            )}
          </div>

          {/* 2. Interview Type */}
          <div className="mb-4">
            <div className="iv-section-title">
              <Layers size={18} className="text-success" />
              2. Interview Round Type
            </div>
            <div className="iv-pill-group">
              {INTERVIEW_TYPES.map((type) => (
                <button
                  key={type}
                  type="button"
                  className={`iv-option-btn ${interviewType === type ? 'iv-option-btn--selected' : ''}`}
                  onClick={() => setInterviewType(type)}
                >
                  {type}
                </button>
              ))}
            </div>
          </div>

          {/* 3. Difficulty & Duration */}
          <div className="row g-3 mb-4">
            <div className="col-md-6">
              <div className="iv-section-title">
                <Sliders size={18} className="text-success" />
                3. Difficulty Mode
              </div>
              <div className="iv-pill-group">
                {DIFFICULTIES.map((diff) => (
                  <button
                    key={diff}
                    type="button"
                    className={`iv-option-btn ${difficulty === diff ? 'iv-option-btn--selected' : ''}`}
                    onClick={() => setDifficulty(diff)}
                  >
                    {diff}
                  </button>
                ))}
              </div>
            </div>
            <div className="col-md-6">
              <div className="iv-section-title">
                <Clock size={18} className="text-success" />
                4. Interview Duration
              </div>
              <div className="iv-pill-group">
                {DURATIONS.map((d) => (
                  <button
                    key={d.minutes}
                    type="button"
                    className={`iv-option-btn ${durationMinutes === d.minutes ? 'iv-option-btn--selected' : ''}`}
                    onClick={() => setDurationMinutes(d.minutes)}
                  >
                    {d.label}
                  </button>
                ))}
              </div>
            </div>
          </div>

          {/* 5. Interview Mode */}
          <div className="mb-4">
            <div className="iv-section-title">
              <Mic size={18} className="text-success" />
              5. Interview Mode (Text or Real-Time Voice Q&amp;A)
            </div>
            <div className="iv-pill-group">
              <button
                type="button"
                className={`iv-option-btn d-inline-flex align-items-center gap-1 ${mode === 'text' ? 'iv-option-btn--selected' : ''}`}
                onClick={() => setMode('text')}
              >
                <MessageSquare size={15} /> Text Q&amp;A Interview
              </button>
              <button
                type="button"
                className={`iv-option-btn d-inline-flex align-items-center gap-1 ${mode === 'voice' ? 'iv-option-btn--selected' : ''}`}
                onClick={() => setMode('voice')}
              >
                <Mic size={15} /> Voice Q&amp;A Interview (Live Mic &amp; AI Speech)
              </button>
            </div>
          </div>

          {/* 6. Optional Job Description */}
          <div className="mb-4">
            <div className="iv-section-title">
              <FileText size={18} className="text-success" />
              6. Optional Target Job Description
            </div>
            <textarea
              className="form-control"
              rows={3}
              placeholder="Paste a specific job description to tailor questions toward required technologies, architecture, and responsibilities..."
              value={jobDescription}
              onChange={(e) => setJobDescription(e.target.value)}
              maxLength={12000}
            />
          </div>

          {error && (
            <div className="alert alert-danger py-2 mb-3" role="alert">
              {error}
            </div>
          )}

          <button
            type="submit"
            className="btn btn-success btn-lg px-4 d-inline-flex align-items-center gap-2"
            disabled={submitting}
          >
            {mode === 'voice' ? <Mic size={18} /> : <Play size={18} />}
            {submitting
              ? 'Generating Personalized First Question...'
              : mode === 'voice'
              ? 'Start Voice Interview'
              : 'Start Text Interview'}
          </button>
        </div>
      </div>

      {/* Right Sidebar: Rubric & Adaptive Info */}
      <div className="col-lg-4">
        <div className="iv-card iv-card--mint h-100">
          <div className="iv-section-title">
            <Sparkles size={18} className="text-success" />
            How Adaptive Evaluation Works
          </div>
          <p className="small text-muted">
            Questions dynamically adapt to your answers. Strong responses unlock deeper architectural follow-ups; gaps trigger focused clarifying probes.
          </p>

          <div className="fw-bold small mb-2" style={{ color: '#064e3b' }}>
            Structured Scoring Rubric
          </div>
          <ul className="list-unstyled small mb-4">
            <li className="d-flex justify-content-between py-1 border-bottom border-success-subtle">
              <span>Technical Correctness</span>
              <strong>40%</strong>
            </li>
            <li className="d-flex justify-content-between py-1 border-bottom border-success-subtle">
              <span>Concept Coverage</span>
              <strong>25%</strong>
            </li>
            <li className="d-flex justify-content-between py-1 border-bottom border-success-subtle">
              <span>Practical Understanding</span>
              <strong>20%</strong>
            </li>
            <li className="d-flex justify-content-between py-1">
              <span>Explanation Clarity</span>
              <strong>15%</strong>
            </li>
          </ul>

          <div className="small p-3 rounded-3" style={{ background: '#ffffff', border: '1px solid #a7f3d0' }}>
            <strong className="d-block mb-1" style={{ color: '#064e3b' }}>Strict Resume Grounding</strong>
            Your interviewer only references projects and skills present on your analyzed resume or target job description—never fabricated experience.
          </div>
        </div>
      </div>
    </form>
  );
}
