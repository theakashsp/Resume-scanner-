import React, { useState, useMemo, useCallback, useEffect } from 'react';
import { useDropzone } from 'react-dropzone';
import {
  Activity,
  AlertTriangle,
  BarChart3,
  CheckCircle2,
  Cpu,
  Eye,
  FileCheck2,
  FileText,
  Layers,
  LayoutDashboard,
  Loader2,
  Plus,
  RotateCcw,
  Search,
  SlidersHorizontal,
  Sparkles,
  Trash2,
  Upload,
  X,
} from 'lucide-react';
import { apiService, formatApiError } from './api/client';
import './MultiAtsSimulator.css';

const PRESET_JDS = [
  {
    id: 'preset-fullstack',
    title: 'Full Stack Developer',
    company: 'TechCorp India',
    description:
      'Seeking a Full Stack Developer with 2+ years experience in React, TypeScript, Node.js, Python, FastAPI, PostgreSQL, REST APIs, Docker, and Git. Experience with CI/CD, unit testing, and AWS cloud deployment is preferred.',
  },
  {
    id: 'preset-backend',
    title: 'Backend Python Engineer',
    company: 'FinStack Labs',
    description:
      'Looking for a Backend Engineer proficient in Python, FastAPI, Django, PostgreSQL, Redis, Microservices, Docker, Kubernetes, AWS, and System Design. Strong SQL optimization and automated testing skills required.',
  },
  {
    id: 'preset-devops',
    title: 'Cloud & DevOps Engineer',
    company: 'CloudScale Systems',
    description:
      'Hiring a Cloud & DevOps Engineer skilled in AWS, Docker, Kubernetes, Terraform, CI/CD, GitHub Actions, Linux, Prometheus, Grafana, and Python scripting for scalable infrastructure.',
  },
];

const EXTRA_PRESET_JDS = [
  {
    title: 'Frontend React Engineer',
    company: 'PixelWave',
    description:
      'Build modern web apps using React, JavaScript, TypeScript, Tailwind CSS, Redux, HTML5, CSS3, REST APIs, Jest, and performance optimization.',
  },
  {
    title: 'Data & AI Analyst',
    company: 'InsightMetrics',
    description:
      'Analyze datasets using Python, SQL, Pandas, NumPy, Scikit-Learn, Power BI, Tableau, Machine Learning, and statistical modeling.',
  },
  {
    title: 'VLSI RTL Engineer',
    company: 'SiliconCore',
    description:
      'Design and verify digital blocks using Verilog, SystemVerilog, RTL Design, UVM, ASIC, FPGA, Vivado, and Static Timing Analysis.',
  },
];

const SAMPLE_RESUME_TEXT = `Aarav Sharma
Email: aarav.sharma@example.com | Phone: +91 9876543210 | Bengaluru, India

PROFESSIONAL SUMMARY
Full Stack & Backend Software Engineer with 3 years of experience building scalable REST APIs and responsive React applications.

SKILLS
Python, FastAPI, React, JavaScript, TypeScript, PostgreSQL, Redis, Docker, AWS, Git, REST APIs, HTML, CSS

EXPERIENCE
Software Engineer | Nimbus Cloud Tech (2022 - Present)
- Architected FastAPI microservices serving 45k+ daily requests and reduced p95 latency by 34%.
- Built interactive analytics dashboards in React and TypeScript for 12 enterprise clients.
- Automated Docker image builds and AWS deployments with GitHub Actions, cutting release time by 40%.

EDUCATION
B.Tech in Computer Science | RV College of Engineering (2018 - 2022) | CGPA: 8.7/10

PROJECTS
Real-Time ATS Resume Platform: Built full-stack resume parser and skill matcher using Python, FastAPI, and React.`;

/**
 * Open-bottom radial arc gauge matching the reference dashboard UX.
 */
function GaugeArc({ score = 0, size = 'hero', label = 'Score', suffix = '' }) {
  const safe = Math.max(0, Math.min(100, Number(score) || 0));
  const isHero = size === 'hero';
  const radius = isHero ? 58 : 30;
  const strokeWidth = isHero ? 11 : 6.5;
  const cx = isHero ? 78 : 39;
  const cy = isHero ? 74 : 38;
  const circumference = 2 * Math.PI * radius;
  const arcFraction = 0.75; // 270 deg sweep
  const arcLength = circumference * arcFraction;
  const filledLength = arcLength * (safe / 100);
  const gradId = `mats-grad-${size}-${label.replace(/[^a-zA-Z0-9]/g, '')}`;

  return (
    <div className={isHero ? 'mats-hero-arc' : 'mats-mini-gauge__ring'}>
      <svg viewBox={isHero ? '0 0 156 138' : '0 0 78 68'}>
        <defs>
          <linearGradient id={gradId} x1="0%" y1="100%" x2="100%" y2="0%">
            <stop offset="0%" stopColor="#065f46" />
            <stop offset="55%" stopColor="#10b981" />
            <stop offset="100%" stopColor="#34d399" />
          </linearGradient>
        </defs>
        <circle
          cx={cx}
          cy={cy}
          r={radius}
          fill="none"
          stroke="#dcfce7"
          strokeWidth={strokeWidth}
          strokeDasharray={`${arcLength} ${circumference}`}
          strokeLinecap="round"
          transform={`rotate(135 ${cx} ${cy})`}
        />
        <circle
          cx={cx}
          cy={cy}
          r={radius}
          fill="none"
          stroke={`url(#${gradId})`}
          strokeWidth={strokeWidth}
          strokeDasharray={`${filledLength} ${circumference}`}
          strokeLinecap="round"
          transform={`rotate(135 ${cx} ${cy})`}
          style={{ transition: 'stroke-dasharray 0.45s ease' }}
        />
      </svg>
      <div className={isHero ? 'mats-hero-arc__center' : 'mats-mini-gauge__val'}>
        {isHero ? (
          <>
            <span className="mats-hero-arc__score">{safe}{suffix}</span>
            <span className="mats-hero-arc__caption">{label}</span>
          </>
        ) : (
          <span>{safe}{suffix}</span>
        )}
      </div>
    </div>
  );
}

function ScoreTrendsChart({ data = [] }) {
  if (!data.length) {
    return <p className="text-muted small mb-0">Run a simulation to compare score curves.</p>;
  }

  const width = 260;
  const height = 110;
  const padX = 18;
  const padY = 14;
  const innerW = width - padX * 2;
  const innerH = height - padY * 2;

  const toPoints = (key) => {
    if (data.length === 1) {
      const y = padY + innerH * (1 - (data[0][key] || 0) / 100);
      return [
        [padX, y],
        [width - padX, y],
      ];
    }
    return data.map((d, i) => {
      const x = padX + (i / (data.length - 1)) * innerW;
      const y = padY + innerH * (1 - Math.max(0, Math.min(100, d[key] || 0)) / 100);
      return [x, y];
    });
  };

  const smoothPath = (pts) => {
    if (pts.length < 2) return '';
    let d = `M ${pts[0][0].toFixed(1)} ${pts[0][1].toFixed(1)}`;
    for (let i = 0; i < pts.length - 1; i += 1) {
      const [x0, y0] = pts[i];
      const [x1, y1] = pts[i + 1];
      const cx = ((x0 + x1) / 2).toFixed(1);
      d += ` C ${cx} ${y0.toFixed(1)}, ${cx} ${y1.toFixed(1)}, ${x1.toFixed(1)} ${y1.toFixed(1)}`;
    }
    return d;
  };

  const overallPts = toPoints('overall_score');
  const kwPts = toPoints('keyword_score');
  const overallLine = smoothPath(overallPts);
  const kwLine = smoothPath(kwPts);
  const overallArea = `${overallLine} L ${overallPts[overallPts.length - 1][0].toFixed(1)} ${height - padY} L ${overallPts[0][0].toFixed(1)} ${height - padY} Z`;

  return (
    <div>
      <svg viewBox={`0 0 ${width} ${height}`} className="mats-chart-svg" role="img" aria-label="ATS score comparison curve">
        <defs>
          <linearGradient id="matsAreaFill" x1="0%" y1="0%" x2="0%" y2="100%">
            <stop offset="0%" stopColor="#10b981" stopOpacity="0.28" />
            <stop offset="100%" stopColor="#10b981" stopOpacity="0.02" />
          </linearGradient>
        </defs>
        {[25, 50, 75].map((pct) => {
          const y = padY + innerH * (1 - pct / 100);
          return (
            <line
              key={pct}
              x1={padX}
              y1={y}
              x2={width - padX}
              y2={y}
              stroke="#dcfce7"
              strokeDasharray="3 3"
            />
          );
        })}
        <path d={overallArea} fill="url(#matsAreaFill)" />
        <path d={kwLine} fill="none" stroke="#34d399" strokeWidth="2.2" strokeLinecap="round" />
        <path d={overallLine} fill="none" stroke="#059669" strokeWidth="2.6" strokeLinecap="round" />
        {overallPts.slice(0, data.length).map(([x, y], idx) => (
          <circle key={idx} cx={x} cy={y} r="3.4" fill="#ffffff" stroke="#059669" strokeWidth="2" />
        ))}
      </svg>
      <div className="d-flex justify-content-between px-2" style={{ fontSize: '0.68rem', color: '#64748b' }}>
        {data.map((d, i) => (
          <span key={i} title={d.full_title} style={{ maxWidth: '72px', overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>
            {d.label}
          </span>
        ))}
      </div>
      <div className="d-flex gap-3 mt-2" style={{ fontSize: '0.7rem', color: '#64748b' }}>
        <span><strong style={{ color: '#059669' }}>●</strong> Overall ATS</span>
        <span><strong style={{ color: '#34d399' }}>●</strong> Keyword Match</span>
      </div>
    </div>
  );
}

function VerticalBarChart({ items = [], valueKey, labelKey, emptyText, variant = 'primary' }) {
  if (!items.length) {
    return <p className="text-muted small mb-0 mt-3">{emptyText}</p>;
  }
  const maxVal = Math.max(1, ...items.map((it) => Number(it[valueKey]) || 0));

  return (
    <div className="mats-bar-chart">
      {items.map((item, idx) => {
        const val = Number(item[valueKey]) || 0;
        const pct = Math.max(14, Math.round((val / maxVal) * 100));
        return (
          <div key={idx} className="mats-bar-col" title={`${item[labelKey]}: ${val}`}>
            <span className="mats-bar-val">{val}</span>
            <div className="mats-bar-track">
              <div
                className={`mats-bar-fill ${variant === 'gap' ? 'mats-bar-fill--gap' : ''}`}
                style={{ height: `${pct}%` }}
              />
            </div>
            <span className="mats-bar-label">{item[labelKey]}</span>
          </div>
        );
      })}
    </div>
  );
}

function verdictClass(verdict) {
  if (verdict === 'Strong Match') return 'mats-verdict-badge--strong';
  if (verdict === 'Moderate Fit') return 'mats-verdict-badge--moderate';
  if (verdict === 'Needs Tuning') return 'mats-verdict-badge--tuning';
  return 'mats-verdict-badge--low';
}

function scorePillClass(score) {
  if (score >= 75) return '';
  if (score >= 58) return 'mats-score-pill--mid';
  return 'mats-score-pill--low';
}

function JobInspectorModal({ job, onClose }) {
  if (!job) return null;

  return (
    <div className="mats-modal-backdrop" role="dialog" aria-modal="true" aria-label={`ATS breakdown for ${job.title}`}>
      <div className="mats-modal">
        <div className="d-flex justify-content-between align-items-start gap-3 mb-3">
          <div>
            <span className={`mats-verdict-badge ${verdictClass(job.verdict)}`}>{job.verdict}</span>
            <h4 className="mt-2 mb-0 fw-bold" style={{ color: '#1e1b4b' }}>{job.title}</h4>
            <p className="text-muted small mb-0">
              {job.company} · Domain: {job.detected_domain} · {job.experience_note}
            </p>
          </div>
          <button type="button" className="mats-icon-btn" onClick={onClose} aria-label="Close breakdown">
            <X size={16} />
          </button>
        </div>

        <div className="row g-2 mb-3">
          {[
            ['Overall ATS', job.overall_ats_score],
            ['Keyword Match', `${job.keyword_match_score}%`],
            ['Section Score', `${job.section_coverage_score}%`],
            ['Readability', `${job.readability_score}%`],
            ['Formatting', `${job.formatting_score}%`],
          ].map(([lbl, val]) => (
            <div key={lbl} className="col">
              <div className="mats-perf-tile text-center">
                <div className="mats-perf-tile__val">{val}</div>
                <div className="mats-perf-tile__label">{lbl}</div>
              </div>
            </div>
          ))}
        </div>

        <h6 className="fw-bold mb-2" style={{ color: '#312e81' }}>Simulated ATS Engine Responses</h6>
        <div className="mats-engine-grid mb-3">
          {(job.ats_engines || []).map((eng) => (
            <div key={eng.engine} className="mats-engine-card">
              <div className="d-flex justify-content-between align-items-center mb-1">
                <strong style={{ fontSize: '0.82rem', color: '#1e293b' }}>{eng.engine}</strong>
                <span className={`mats-score-pill ${scorePillClass(eng.score)}`} style={{ height: '24px', fontSize: '0.75rem' }}>
                  {eng.score}
                </span>
              </div>
              <div className="small fw-semibold mb-1" style={{ color: eng.status === 'Pass' ? '#059669' : eng.status === 'Borderline' ? '#d97706' : '#dc2626' }}>
                {eng.status}
              </div>
              <p className="text-muted mb-0" style={{ fontSize: '0.72rem', lineHeight: 1.35 }}>{eng.note}</p>
            </div>
          ))}
        </div>

        <div className="row g-3 mb-3">
          <div className="col-md-6">
            <div className="p-3 rounded-3" style={{ background: '#f8fafc', border: '1px solid #e2e8f0' }}>
              <div className="fw-bold small mb-2" style={{ color: '#047857' }}>
                Matched Keywords ({job.matched_keywords?.length || 0})
              </div>
              <div className="d-flex flex-wrap gap-1">
                {(job.matched_keywords || []).length > 0 ? (
                  job.matched_keywords.map((kw) => (
                    <span key={kw} className="mats-mini-chip">{kw}</span>
                  ))
                ) : (
                  <span className="text-muted small">No exact JD keywords matched.</span>
                )}
              </div>
              {(job.related_keywords || []).length > 0 && (
                <div className="mt-2">
                  <div className="small fw-semibold text-muted mb-1">Related Skills Detected:</div>
                  <div className="d-flex flex-wrap gap-1">
                    {job.related_keywords.map((kw) => (
                      <span key={kw} className="mats-mini-chip" style={{ background: '#fffbeb', color: '#b45309', borderColor: '#fde68a' }}>
                        {kw}
                      </span>
                    ))}
                  </div>
                </div>
              )}
            </div>
          </div>

          <div className="col-md-6">
            <div className="p-3 rounded-3" style={{ background: '#fef2f2', border: '1px solid #fecaca' }}>
              <div className="fw-bold small mb-2" style={{ color: '#b91c1c' }}>
                Missing Keywords ({job.missing_keywords?.length || 0})
              </div>
              <div className="d-flex flex-wrap gap-1">
                {(job.missing_keywords || []).length > 0 ? (
                  job.missing_keywords.map((kw) => (
                    <span key={kw} className="mats-mini-chip mats-mini-chip--miss">{kw}</span>
                  ))
                ) : (
                  <span className="text-success small fw-semibold">All extracted JD keywords covered!</span>
                )}
              </div>
            </div>
          </div>
        </div>

        {(job.top_fixes || []).length > 0 && (
          <div className="p-3 rounded-3" style={{ background: '#eef2ff', border: '1px solid #c7d2fe' }}>
            <div className="fw-bold small mb-2" style={{ color: '#312e81' }}>Priority ATS Optimization Fixes</div>
            <ul className="mb-0 ps-3 small" style={{ color: '#1e293b' }}>
              {job.top_fixes.map((fix, idx) => (
                <li key={idx} className="mb-1">{fix}</li>
              ))}
            </ul>
          </div>
        )}
      </div>
    </div>
  );
}

export default function MultiAtsSimulator({ sharedFile = null, onFileChange = null }) {
  const [activeTab, setActiveTab] = useState('dashboard');
  const [resumeMode, setResumeMode] = useState('pdf'); // 'pdf' | 'text'
  const [localFile, setLocalFile] = useState(sharedFile);
  const [resumeText, setResumeText] = useState('');
  const [jobInputs, setJobInputs] = useState(PRESET_JDS);

  const [simulation, setSimulation] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);

  const [selectedJobId, setSelectedJobId] = useState(null);
  const [inspectedJob, setInspectedJob] = useState(null);
  const [searchQuery, setSearchQuery] = useState('');
  const [verdictFilter, setVerdictFilter] = useState('all');
  const [scoreFilter, setScoreFilter] = useState('all');
  const [showSetupDrawer, setShowSetupDrawer] = useState(true);

  useEffect(() => {
    if (sharedFile) {
      setLocalFile(sharedFile);
      setResumeMode('pdf');
    }
  }, [sharedFile]);

  const activeFile = localFile || sharedFile;

  const onDrop = useCallback(
    (accepted) => {
      if (accepted?.[0]) {
        setLocalFile(accepted[0]);
        setResumeMode('pdf');
        onFileChange?.(accepted[0]);
        setError(null);
      }
    },
    [onFileChange],
  );

  const { getRootProps, getInputProps, isDragActive } = useDropzone({
    onDrop,
    accept: { 'application/pdf': ['.pdf'] },
    maxFiles: 1,
    multiple: false,
    disabled: loading,
  });

  const handleAddJd = () => {
    if (jobInputs.length >= 10) return;
    setJobInputs((prev) => [
      ...prev,
      {
        id: `jd-${Date.now()}`,
        title: `Target Role #${prev.length + 1}`,
        company: 'Company',
        description: '',
      },
    ]);
  };

  const handleAddPreset = (preset) => {
    if (jobInputs.length >= 10) return;
    setJobInputs((prev) => [
      ...prev,
      {
        id: `jd-${Date.now()}-${Math.random().toString(36).slice(2, 6)}`,
        ...preset,
      },
    ]);
  };

  const handleUpdateJd = (id, field, value) => {
    setJobInputs((prev) => prev.map((j) => (j.id === id ? { ...j, [field]: value } : j)));
  };

  const handleRemoveJd = (id) => {
    if (jobInputs.length <= 1) return;
    setJobInputs((prev) => prev.filter((j) => j.id !== id));
  };

  const handleRunSimulation = async (overrideText = null) => {
    const validJds = jobInputs.filter((j) => String(j.description || '').trim().length > 0);
    if (!validJds.length) {
      setError('Add at least one non-empty job description to simulate.');
      return;
    }

    const useText = typeof overrideText === 'string' ? overrideText : resumeMode === 'text' ? resumeText : '';
    const useFile = typeof overrideText === 'string' ? null : resumeMode === 'pdf' ? activeFile : null;

    if (!useFile && (!useText || useText.trim().length < 30)) {
      setError('Upload a PDF resume or paste at least 30 characters of resume text (or click "Load Sample Resume").');
      setShowSetupDrawer(true);
      setActiveTab('jobs');
      return;
    }

    setLoading(true);
    setError(null);
    try {
      const data = await apiService.simulateMultiAts({
        file: useFile,
        resumeText: useText,
        jobDescriptions: validJds,
      });
      setSimulation(data);
      setSelectedJobId(null);
      setShowSetupDrawer(false);
      setActiveTab('dashboard');
    } catch (err) {
      setError(formatApiError(err));
    } finally {
      setLoading(false);
    }
  };

  const handleLoadSampleAndRun = () => {
    setResumeMode('text');
    setResumeText(SAMPLE_RESUME_TEXT);
    handleRunSimulation(SAMPLE_RESUME_TEXT);
  };

  const filteredJobs = useMemo(() => {
    const jobs = simulation?.job_results || [];
    const q = searchQuery.trim().toLowerCase();
    return jobs.filter((job) => {
      if (verdictFilter !== 'all' && job.verdict !== verdictFilter) return false;
      if (scoreFilter === '75+' && job.overall_ats_score < 75) return false;
      if (scoreFilter === '50-74' && (job.overall_ats_score < 50 || job.overall_ats_score >= 75)) return false;
      if (scoreFilter === '<50' && job.overall_ats_score >= 50) return false;
      if (q) {
        const hay = `${job.title} ${job.company} ${(job.matched_keywords || []).join(' ')} ${(job.missing_keywords || []).join(' ')}`.toLowerCase();
        if (!hay.includes(q)) return false;
      }
      return true;
    });
  }, [simulation, searchQuery, verdictFilter, scoreFilter]);

  const activeJob = useMemo(() => {
    if (!selectedJobId || !simulation?.job_results) return null;
    return simulation.job_results.find((j) => j.id === selectedJobId) || null;
  }, [selectedJobId, simulation]);

  const gaugeMetrics = useMemo(() => {
    if (activeJob) {
      return {
        label: activeJob.title,
        overall: activeJob.overall_ats_score,
        keywordMatch: activeJob.keyword_match_score,
        sectionScore: activeJob.section_coverage_score,
        readability: activeJob.readability_score,
        formatting: activeJob.formatting_score,
      };
    }
    const s = simulation?.summary;
    return {
      label: 'Multi-ATS Score',
      overall: s?.overall_score ?? 0,
      keywordMatch: s?.avg_keyword_match ?? 0,
      sectionScore: s?.section_coverage_score ?? 0,
      readability: s?.readability_score ?? 0,
      formatting: s?.formatting_score ?? 0,
    };
  }, [activeJob, simulation]);

  const summary = simulation?.summary;
  const sectionsAnalysis = simulation?.sections_analysis;
  const readability = simulation?.readability;
  const formatting = simulation?.formatting;

  return (
    <section id="multi-ats" className="mats-shell">
      <div className="container">
        <div className="mats-frame">
          {/* Top SaaS Navigation Bar */}
          <div className="mats-topbar">
            <div className="mats-topbar__left">
              <div className="mats-logo-tile" title="Multi-ATS Score Simulator">
                <Sparkles size={17} />
              </div>
              <div className="mats-nav-tabs" role="tablist" aria-label="Multi-ATS Simulator Views">
                <button
                  type="button"
                  role="tab"
                  aria-selected={activeTab === 'dashboard'}
                  className={`mats-nav-tab ${activeTab === 'dashboard' ? 'mats-nav-tab--active' : ''}`}
                  onClick={() => {
                    setActiveTab('dashboard');
                    if (simulation) setShowSetupDrawer(false);
                  }}
                >
                  <LayoutDashboard size={15} /> Dashboard
                </button>
                <button
                  type="button"
                  role="tab"
                  aria-selected={activeTab === 'jobs'}
                  className={`mats-nav-tab ${activeTab === 'jobs' ? 'mats-nav-tab--active' : ''}`}
                  onClick={() => {
                    setActiveTab('jobs');
                    setShowSetupDrawer(true);
                  }}
                >
                  <Layers size={15} /> Job Descriptions ({jobInputs.length})
                </button>
                <button
                  type="button"
                  role="tab"
                  aria-selected={activeTab === 'audit'}
                  className={`mats-nav-tab ${activeTab === 'audit' ? 'mats-nav-tab--active' : ''}`}
                  onClick={() => {
                    setActiveTab('audit');
                    if (simulation) setShowSetupDrawer(false);
                  }}
                >
                  <FileCheck2 size={15} /> Sections &amp; Formatting
                </button>
                <button
                  type="button"
                  role="tab"
                  aria-selected={activeTab === 'engines'}
                  className={`mats-nav-tab ${activeTab === 'engines' ? 'mats-nav-tab--active' : ''}`}
                  onClick={() => {
                    setActiveTab('engines');
                    if (simulation) setShowSetupDrawer(false);
                  }}
                >
                  <Cpu size={15} /> ATS Engines
                </button>
              </div>
            </div>

            <div className="mats-topbar__right">
              <div className="mats-search">
                <Search size={14} className="mats-search__icon" />
                <input
                  type="text"
                  className="mats-search__input"
                  placeholder="Search roles or keywords..."
                  value={searchQuery}
                  onChange={(e) => setSearchQuery(e.target.value)}
                  aria-label="Filter simulated jobs"
                />
              </div>

              <span
                className={`mats-resume-pill ${
                  activeFile || resumeText.trim().length >= 30 ? 'mats-resume-pill--ready' : ''
                }`}
                title={activeFile ? activeFile.name : resumeText ? 'Pasted resume text ready' : 'No resume selected'}
              >
                <FileText size={13} />
                {resumeMode === 'pdf' && activeFile
                  ? activeFile.name
                  : resumeMode === 'text' && resumeText.trim().length >= 30
                  ? 'Text Resume Ready'
                  : 'No Resume Loaded'}
              </span>

              <button
                type="button"
                className="mats-btn-violet"
                onClick={() => handleRunSimulation()}
                disabled={loading}
              >
                {loading ? <Loader2 size={15} style={{ animation: 'tw-spin 0.9s linear infinite' }} /> : <ZapIcon />}
                {loading ? 'Simulating…' : simulation ? 'Re-Run Simulation' : 'New Simulation'}
              </button>
            </div>
          </div>

          {/* Workspace Body */}
          <div className="mats-body">
            <div className="mats-page-head">
              <div>
                <h2 className="mats-page-head__title">
                  Multi-ATS Score Simulator
                </h2>
                <p className="mats-page-head__sub">
                  {simulation
                    ? `Evaluated against ${summary.total_jobs_simulated} job description(s) · Domain: ${simulation.resume_domain} · Keyword, section, readability & formatting simulation`
                    : 'Compare your resume side-by-side against multiple job descriptions across Workday, Greenhouse, Lever & Taleo ATS rules'}
                </p>
              </div>
              <div className="mats-page-head__actions">
                {activeJob && (
                  <button
                    type="button"
                    className="mats-btn-soft"
                    onClick={() => setSelectedJobId(null)}
                  >
                    <RotateCcw size={14} /> Show All-Jobs Avg
                  </button>
                )}
                <button
                  type="button"
                  className="mats-btn-soft"
                  onClick={() => setShowSetupDrawer((v) => !v)}
                >
                  <SlidersHorizontal size={14} />
                  {showSetupDrawer ? 'Hide Job Inputs' : 'Edit Resume & Jobs'}
                </button>
                {!simulation && (
                  <button type="button" className="mats-btn-soft" onClick={handleLoadSampleAndRun} disabled={loading}>
                    <Sparkles size={14} /> Demo with Sample Resume
                  </button>
                )}
              </div>
            </div>

            {error && (
              <div className="alert alert-danger d-flex align-items-center gap-2 py-2 px-3 rounded-3 mb-3" role="alert">
                <AlertTriangle size={16} />
                <span className="small fw-medium">{error}</span>
              </div>
            )}

            {/* Setup / Input Panel (visible on Job Descriptions tab or toggled) */}
            {(showSetupDrawer || activeTab === 'jobs' || !simulation) && (
              <div className="mats-card mb-3">
                <div className="mats-setup-grid">
                  <div>
                    <div className="mats-card__title">
                      <span>1. Resume Source</span>
                      <div className="btn-group btn-group-sm" role="group" aria-label="Resume input mode">
                        <button
                          type="button"
                          className={`btn ${resumeMode === 'pdf' ? 'btn-primary' : 'btn-outline-secondary'}`}
                          onClick={() => setResumeMode('pdf')}
                        >
                          PDF Upload
                        </button>
                        <button
                          type="button"
                          className={`btn ${resumeMode === 'text' ? 'btn-primary' : 'btn-outline-secondary'}`}
                          onClick={() => setResumeMode('text')}
                        >
                          Paste Text
                        </button>
                      </div>
                    </div>

                    {resumeMode === 'pdf' ? (
                      <div {...getRootProps()} className="mats-dropzone">
                        <input {...getInputProps()} />
                        <Upload size={26} style={{ color: '#059669', marginBottom: '0.4rem' }} />
                        {activeFile ? (
                          <>
                            <div className="fw-bold small" style={{ color: '#1e1b4b' }}>{activeFile.name}</div>
                            <div className="text-muted" style={{ fontSize: '0.74rem' }}>
                              {(activeFile.size / 1024).toFixed(1)} KB · Click or drop to replace
                            </div>
                          </>
                        ) : (
                          <>
                            <div className="fw-bold small" style={{ color: '#1e1b4b' }}>
                              {isDragActive ? 'Drop PDF resume here' : 'Drop your resume PDF or click to browse'}
                            </div>
                            <div className="text-muted" style={{ fontSize: '0.74rem' }}>
                              Evaluates exact text, sections &amp; PDF formatting
                            </div>
                          </>
                        )}
                      </div>
                    ) : (
                      <div>
                        <textarea
                          className="mats-textarea"
                          style={{ minHeight: '132px' }}
                          placeholder="Paste your plain-text resume here..."
                          value={resumeText}
                          onChange={(e) => setResumeText(e.target.value)}
                        />
                        <div className="d-flex justify-content-end mt-2">
                          <button
                            type="button"
                            className="mats-preset-chip"
                            onClick={() => setResumeText(SAMPLE_RESUME_TEXT)}
                          >
                            Insert Sample Resume
                          </button>
                        </div>
                      </div>
                    )}

                    <div className="mt-3">
                      <div className="small fw-bold mb-1" style={{ color: '#475569' }}>
                        Quick-Add Job Presets:
                      </div>
                      <div className="mats-preset-chips">
                        {EXTRA_PRESET_JDS.map((p) => (
                          <button
                            key={p.title}
                            type="button"
                            className="mats-preset-chip"
                            onClick={() => handleAddPreset(p)}
                          >
                            + {p.title}
                          </button>
                        ))}
                      </div>
                    </div>
                  </div>

                  <div>
                    <div className="mats-card__title">
                      <span>2. Target Job Descriptions ({jobInputs.length}/10)</span>
                      <div className="d-flex gap-2">
                        <button
                          type="button"
                          className="mats-btn-soft"
                          onClick={handleAddJd}
                          disabled={jobInputs.length >= 10}
                        >
                          <Plus size={14} /> Add Job
                        </button>
                        <button
                          type="button"
                          className="mats-btn-violet"
                          onClick={() => handleRunSimulation()}
                          disabled={loading}
                        >
                          {loading ? (
                            <Loader2 size={14} style={{ animation: 'tw-spin 0.9s linear infinite' }} />
                          ) : (
                            <BarChart3 size={14} />
                          )}
                          Run Multi-ATS Check
                        </button>
                      </div>
                    </div>

                    <div style={{ maxHeight: '300px', overflowY: 'auto', paddingRight: '0.2rem' }}>
                      {jobInputs.map((jd, idx) => (
                        <div key={jd.id} className="mats-jd-card">
                          <div className="mats-jd-card__head">
                            <span className="badge rounded-pill" style={{ background: '#10b981' }}>#{idx + 1}</span>
                            <div style={{ flex: '1 1 180px' }}>
                              <input
                                type="text"
                                className="mats-input"
                                placeholder="Job Title (e.g. Backend Engineer)"
                                value={jd.title}
                                onChange={(e) => handleUpdateJd(jd.id, 'title', e.target.value)}
                              />
                            </div>
                            <div style={{ flex: '1 1 140px' }}>
                              <input
                                type="text"
                                className="mats-input"
                                placeholder="Company (optional)"
                                value={jd.company}
                                onChange={(e) => handleUpdateJd(jd.id, 'company', e.target.value)}
                              />
                            </div>
                            <button
                              type="button"
                              className="mats-icon-btn"
                              onClick={() => handleRemoveJd(jd.id)}
                              disabled={jobInputs.length <= 1}
                              title="Remove job description"
                              aria-label={`Remove job ${idx + 1}`}
                            >
                              <Trash2 size={14} />
                            </button>
                          </div>
                          <textarea
                            className="mats-textarea"
                            placeholder="Paste full job description, required skills, and responsibilities..."
                            value={jd.description}
                            onChange={(e) => handleUpdateJd(jd.id, 'description', e.target.value)}
                          />
                        </div>
                      ))}
                    </div>
                  </div>
                </div>
              </div>
            )}

            {/* DASHBOARD TAB (Reference UX Bento Grid) */}
            {simulation && activeTab === 'dashboard' && (
              <div className="mats-bento">
                <div className="mats-main-col">
                  <div className="mats-top-row">
                    {/* Left Hero Score + 2x2 Circular Sub-Gauges */}
                    <div className="mats-card mats-gauge-card">
                      <div className="w-100 d-flex justify-content-between align-items-center mb-1">
                        <span className="small fw-bold" style={{ color: '#059669' }}>
                          {activeJob ? 'Selected Job' : 'All Jobs Average'}
                        </span>
                        {activeJob && (
                          <button
                            type="button"
                            className="btn btn-link btn-sm p-0 text-decoration-none"
                            style={{ fontSize: '0.72rem', color: '#6366f1' }}
                            onClick={() => setSelectedJobId(null)}
                          >
                            Reset
                          </button>
                        )}
                      </div>

                      <GaugeArc
                        score={gaugeMetrics.overall}
                        size="hero"
                        label={gaugeMetrics.label.length > 20 ? `${gaugeMetrics.label.slice(0, 20)}…` : gaugeMetrics.label}
                      />

                      <div className="mats-mini-gauges">
                        <div className="mats-mini-gauge">
                          <GaugeArc score={gaugeMetrics.keywordMatch} size="mini" label="Keyword Match" suffix="%" />
                          <span className="mats-mini-gauge__label">Keyword Match</span>
                        </div>
                        <div className="mats-mini-gauge">
                          <GaugeArc score={gaugeMetrics.sectionScore} size="mini" label="Section Score" suffix="%" />
                          <span className="mats-mini-gauge__label">Section Score</span>
                        </div>
                        <div className="mats-mini-gauge">
                          <GaugeArc score={gaugeMetrics.readability} size="mini" label="Readability" suffix="%" />
                          <span className="mats-mini-gauge__label">Readability</span>
                        </div>
                        <div className="mats-mini-gauge">
                          <GaugeArc score={gaugeMetrics.formatting} size="mini" label="Formatting Fit" suffix="%" />
                          <span className="mats-mini-gauge__label">Formatting Fit</span>
                        </div>
                      </div>
                    </div>

                    {/* Center Job Comparison Table */}
                    <div className="mats-card mats-table-card">
                      <div className="mats-filters">
                        <div className="mats-filters__pills">
                          <select
                            className="mats-select"
                            value={verdictFilter}
                            onChange={(e) => setVerdictFilter(e.target.value)}
                            aria-label="Filter by verdict"
                          >
                            <option value="all">Verdict: All</option>
                            <option value="Strong Match">Strong Match</option>
                            <option value="Moderate Fit">Moderate Fit</option>
                            <option value="Needs Tuning">Needs Tuning</option>
                            <option value="Low Fit">Low Fit</option>
                          </select>
                          <select
                            className="mats-select"
                            value={scoreFilter}
                            onChange={(e) => setScoreFilter(e.target.value)}
                            aria-label="Filter by score range"
                          >
                            <option value="all">Score Range: All</option>
                            <option value="75+">75+ (High)</option>
                            <option value="50-74">50–74 (Medium)</option>
                            <option value="<50">Below 50</option>
                          </select>
                        </div>
                        <span className="small text-muted fw-semibold">
                          Showing {filteredJobs.length} of {simulation.job_results.length} JDs
                        </span>
                      </div>

                      <div className="mats-table-wrap">
                        <table className="mats-table">
                          <thead>
                            <tr>
                              <th>Job Role</th>
                              <th>Score</th>
                              <th>Status</th>
                              <th>Key Skills</th>
                              <th>Actions</th>
                            </tr>
                          </thead>
                          <tbody>
                            {filteredJobs.map((job) => {
                              const isSelected = selectedJobId === job.id;
                              return (
                                <tr
                                  key={job.id}
                                  className={isSelected ? 'mats-row--selected' : ''}
                                  onClick={() => setSelectedJobId(isSelected ? null : job.id)}
                                >
                                  <td>
                                    <div className="mats-job-cell">
                                      <span className="mats-job-avatar">
                                        {(job.title || 'J').charAt(0).toUpperCase()}
                                      </span>
                                      <div>
                                        <div className="mats-job-title">{job.title}</div>
                                        <div className="mats-job-company">{job.company}</div>
                                      </div>
                                    </div>
                                  </td>
                                  <td>
                                    <span className={`mats-score-pill ${scorePillClass(job.overall_ats_score)}`}>
                                      {job.overall_ats_score}
                                    </span>
                                  </td>
                                  <td>
                                    <span className={`mats-verdict-badge ${verdictClass(job.verdict)}`}>
                                      {job.verdict}
                                    </span>
                                  </td>
                                  <td>
                                    <div className="mats-skill-icons">
                                      {(job.matched_keywords || []).slice(0, 2).map((k) => (
                                        <span key={k} className="mats-mini-chip">{k}</span>
                                      ))}
                                      {(job.missing_keywords || []).length > 0 && (
                                        <span className="mats-mini-chip mats-mini-chip--miss">
                                          -{job.missing_keywords.length} missing
                                        </span>
                                      )}
                                    </div>
                                  </td>
                                  <td>
                                    <div className="mats-action-btns">
                                      <button
                                        type="button"
                                        className="mats-icon-btn"
                                        title="Inspect keywords, ATS engines & fixes"
                                        aria-label={`Inspect ${job.title}`}
                                        onClick={(e) => {
                                          e.stopPropagation();
                                          setInspectedJob(job);
                                        }}
                                      >
                                        <Eye size={14} />
                                      </button>
                                      <button
                                        type="button"
                                        className="mats-icon-btn"
                                        title="Compare across ATS engines"
                                        aria-label={`Compare ATS engines for ${job.title}`}
                                        onClick={(e) => {
                                          e.stopPropagation();
                                          setActiveTab('engines');
                                        }}
                                      >
                                        <Cpu size={14} />
                                      </button>
                                    </div>
                                  </td>
                                </tr>
                              );
                            })}
                            {filteredJobs.length === 0 && (
                              <tr>
                                <td colSpan={5} className="text-center text-muted py-4">
                                  No simulated jobs match your active filters.
                                </td>
                              </tr>
                            )}
                          </tbody>
                        </table>
                      </div>
                    </div>
                  </div>

                  {/* Bottom 3 Analytics Charts Row */}
                  <div className="mats-bottom-row">
                    <div className="mats-card">
                      <h5 className="mats-card__title">
                        <span>ATS Score Trends</span>
                        <Activity size={15} style={{ color: '#059669' }} />
                      </h5>
                      <ScoreTrendsChart data={simulation.charts?.score_trends || []} />
                    </div>

                    <div className="mats-card">
                      <h5 className="mats-card__title">
                        <span>Top Required Skills</span>
                        <span className="small text-muted fw-normal">JD Demand</span>
                      </h5>
                      <VerticalBarChart
                        items={simulation.charts?.top_required_skills || []}
                        valueKey="demand_count"
                        labelKey="skill"
                        emptyText="No recurring skills detected across JDs."
                      />
                    </div>

                    <div className="mats-card">
                      <h5 className="mats-card__title">
                        <span>Missing Keywords</span>
                        <span className="small text-muted fw-normal">Jobs Missed</span>
                      </h5>
                      <VerticalBarChart
                        items={simulation.charts?.missing_keywords || []}
                        valueKey="missing_in_jobs"
                        labelKey="keyword"
                        variant="gap"
                        emptyText="Zero missing keywords across your target JDs!"
                      />
                    </div>
                  </div>
                </div>

                {/* Right Sidebar: Recent Diagnostics & Performance */}
                <div className="mats-sidebar-col">
                  <div className="mats-card flex-grow-1">
                    <h5 className="mats-card__title">
                      <span>ATS Diagnostics</span>
                      <span className="small text-muted fw-normal">Audit Feed</span>
                    </h5>
                    <div className="mats-diag-list">
                      {(simulation.recent_diagnostics || []).map((item, idx) => (
                        <div key={idx} className="mats-diag-item">
                          <span className={`mats-diag-dot mats-diag-dot--${item.severity || 'medium'}`}>
                            {item.severity === 'low' ? <CheckCircle2 size={14} /> : <AlertTriangle size={14} />}
                          </span>
                          <div>
                            <div className="mats-diag-title">{item.title}</div>
                            <div className="mats-diag-sub">{item.subtitle}</div>
                          </div>
                        </div>
                      ))}
                    </div>
                  </div>

                  <div className="mats-card">
                    <h5 className="mats-card__title">
                      <span>Simulation Performance</span>
                    </h5>
                    <div className="mats-perf-grid">
                      <div className="mats-perf-tile">
                        <div className="mats-perf-tile__val">{summary.total_jobs_simulated}</div>
                        <div className="mats-perf-tile__label">JDs Checked</div>
                      </div>
                      <div className="mats-perf-tile">
                        <div className="mats-perf-tile__val">{summary.readability_score}%</div>
                        <div className="mats-perf-tile__label">{readability?.readability_grade || 'Readability'}</div>
                      </div>
                      <div className="mats-perf-tile">
                        <div className="mats-perf-tile__val">{summary.missing_sections_count}</div>
                        <div className="mats-perf-tile__label">Missing Sections</div>
                      </div>
                      <div className="mats-perf-tile">
                        <div className="mats-perf-tile__val">{summary.formatting_issues_count}</div>
                        <div className="mats-perf-tile__label">Format Issues</div>
                      </div>
                    </div>
                  </div>
                </div>
              </div>
            )}

            {/* SECTIONS & FORMATTING AUDIT TAB */}
            {simulation && activeTab === 'audit' && (
              <div className="row g-3">
                <div className="col-lg-4">
                  <div className="mats-card h-100">
                    <h5 className="mats-card__title">
                      <span>Section Completeness</span>
                      <span className="mats-score-pill">{sectionsAnalysis?.section_coverage_score ?? 0}%</span>
                    </h5>
                    <div className="mb-3">
                      <div className="small fw-bold text-success mb-2">
                        Detected Sections ({sectionsAnalysis?.present_sections?.length || 0})
                      </div>
                      {(sectionsAnalysis?.present_sections || []).map((s) => (
                        <div key={s.key} className="d-flex align-items-center justify-content-between py-1 border-bottom small">
                          <span><CheckCircle2 size={14} className="text-success me-1" /> {s.label}</span>
                          <span className="badge bg-light text-dark">{s.importance}</span>
                        </div>
                      ))}
                    </div>
                    <div>
                      <div className="small fw-bold text-danger mb-2">
                        Missing Sections ({sectionsAnalysis?.missing_sections?.length || 0})
                      </div>
                      {(sectionsAnalysis?.missing_sections || []).length === 0 ? (
                        <p className="text-success small mb-0">All standard ATS sections are present.</p>
                      ) : (
                        sectionsAnalysis.missing_sections.map((s) => (
                          <div key={s.key} className="p-2 rounded-3 mb-2" style={{ background: '#fef2f2', border: '1px solid #fecaca' }}>
                            <div className="fw-bold small text-danger">{s.label} ({s.importance})</div>
                            <div className="text-muted" style={{ fontSize: '0.75rem' }}>{s.recommendation}</div>
                          </div>
                        ))
                      )}
                    </div>
                  </div>
                </div>

                <div className="col-lg-4">
                  <div className="mats-card h-100">
                    <h5 className="mats-card__title">
                      <span>Readability &amp; Scannability</span>
                      <span className="mats-score-pill">{readability?.readability_score ?? 0}%</span>
                    </h5>
                    <div className="mats-perf-grid mb-3">
                      <div className="mats-perf-tile">
                        <div className="mats-perf-tile__val">{readability?.word_count ?? 0}</div>
                        <div className="mats-perf-tile__label">Total Words</div>
                      </div>
                      <div className="mats-perf-tile">
                        <div className="mats-perf-tile__val">{readability?.avg_words_per_sentence ?? 0}</div>
                        <div className="mats-perf-tile__label">Avg Words / Line</div>
                      </div>
                      <div className="mats-perf-tile">
                        <div className="mats-perf-tile__val">{readability?.bullet_count ?? 0}</div>
                        <div className="mats-perf-tile__label">Bullet Points</div>
                      </div>
                      <div className="mats-perf-tile">
                        <div className="mats-perf-tile__val">{readability?.metrics_count ?? 0}</div>
                        <div className="mats-perf-tile__label">Quantified Metrics</div>
                      </div>
                    </div>
                    {(readability?.issues || []).length === 0 ? (
                      <div className="p-3 rounded-3 small text-success fw-semibold" style={{ background: '#ecfdf5' }}>
                        <CheckCircle2 size={15} className="me-1" /> Crisp, scannable bullet structure and strong impact density.
                      </div>
                    ) : (
                      readability.issues.map((iss, idx) => (
                        <div key={idx} className="mats-diag-item mb-2">
                          <span className={`mats-diag-dot mats-diag-dot--${iss.severity}`}>
                            <AlertTriangle size={14} />
                          </span>
                          <div>
                            <div className="mats-diag-title">{iss.title}</div>
                            <div className="mats-diag-sub">{iss.detail}</div>
                            <div className="mats-diag-sub fw-semibold" style={{ color: '#4338ca' }}>Fix: {iss.fix}</div>
                          </div>
                        </div>
                      ))
                    )}
                  </div>
                </div>

                <div className="col-lg-4">
                  <div className="mats-card h-100">
                    <h5 className="mats-card__title">
                      <span>Formatting &amp; Parser Issues</span>
                      <span className="mats-score-pill">{formatting?.formatting_score ?? 0}%</span>
                    </h5>
                    {(formatting?.issues || []).length === 0 ? (
                      <div className="p-3 rounded-3 small text-success fw-semibold" style={{ background: '#ecfdf5' }}>
                        <CheckCircle2 size={15} className="me-1" /> Zero ATS parsing or layout hazards detected.
                      </div>
                    ) : (
                      formatting.issues.map((iss) => (
                        <div key={iss.id} className="mats-diag-item mb-2">
                          <span className={`mats-diag-dot mats-diag-dot--${iss.severity}`}>
                            <AlertTriangle size={14} />
                          </span>
                          <div>
                            <div className="mats-diag-title">
                              {iss.title} <span className="badge bg-light text-dark ms-1">{iss.category}</span>
                            </div>
                            <div className="mats-diag-sub">{iss.detail}</div>
                            <div className="mats-diag-sub fw-semibold" style={{ color: '#4338ca' }}>Fix: {iss.fix}</div>
                          </div>
                        </div>
                      ))
                    )}
                  </div>
                </div>
              </div>
            )}

            {/* ATS ENGINES COMPARISON TAB */}
            {simulation && activeTab === 'engines' && (
              <div className="mats-card">
                <h5 className="mats-card__title">
                  <span>Multi-Engine ATS Simulation Matrix</span>
                  <span className="small text-muted fw-normal">Workday · Greenhouse · Lever · Taleo</span>
                </h5>
                <div className="mats-table-wrap">
                  <table className="mats-table">
                    <thead>
                      <tr>
                        <th>Target Role</th>
                        <th>Workday ATS</th>
                        <th>Greenhouse ATS</th>
                        <th>Lever ATS</th>
                        <th>Taleo Legacy ATS</th>
                        <th>Keyword Match</th>
                        <th>Inspect</th>
                      </tr>
                    </thead>
                    <tbody>
                      {simulation.job_results.map((job) => (
                        <tr key={job.id}>
                          <td>
                            <div className="mats-job-title">{job.title}</div>
                            <div className="mats-job-company">{job.company}</div>
                          </td>
                          {(job.ats_engines || []).map((eng) => (
                            <td key={eng.engine}>
                              <span className={`mats-score-pill ${scorePillClass(eng.score)}`}>
                                {eng.score}
                              </span>
                              <span className="ms-2 small text-muted">{eng.status}</span>
                            </td>
                          ))}
                          <td>
                            <span className="fw-bold" style={{ color: '#4338ca' }}>{job.keyword_match_score}%</span>
                          </td>
                          <td>
                            <button
                              type="button"
                              className="mats-icon-btn"
                              onClick={() => setInspectedJob(job)}
                              title="Open full job breakdown"
                            >
                              <Eye size={14} />
                            </button>
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </div>
            )}
          </div>
        </div>
      </div>

      <JobInspectorModal job={inspectedJob} onClose={() => setInspectedJob(null)} />
    </section>
  );
}

function ZapIcon() {
  return <Sparkles size={14} />;
}
