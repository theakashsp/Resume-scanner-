// ==============================================================================
// TECH STACK OVERVIEW - FRONTEND:
// - UI Framework: React 19 (Hooks, Concurrent Rendering)
// - Drag & Drop File Upload: react-dropzone
// - HTTP & API Client: Axios
// - Icon System: Lucide React
// - Client-Side PDF Generation: jsPDF + jspdf-autotable (via pdfReport module)
// - Styling & Layout: Vanilla CSS (Custom Design Tokens, Glassmorphism, Bootstrap Grid)
// ==============================================================================

// --- [TECH STACK: React 19] Core UI Library & Lifecycle Hooks ---
import React, { useState, useCallback, useMemo, useEffect, useRef } from 'react';

// --- [TECH STACK: react-dropzone] Drag-and-drop file upload engine ---
import { useDropzone } from 'react-dropzone';

// --- [TECH STACK: Axios] Centralized Production API Client ---
import { apiService, formatApiError } from './api/client';

// --- [TECH STACK: Lucide React] Clean, customizable SVG icons ---
import {
  Upload,
  FileSearch,
  FileText,
  Target,
  Briefcase,
  CheckCircle2,
  Loader2,
  Layers,
  Globe,
  Shield,
  Route,
  Zap,
  Mail,
  Phone,
  UserPlus,
  LogIn,
  LogOut,
  User,
  MessageSquare,
} from 'lucide-react';

import LiveJobOpenings from './LiveJobOpenings';
import { getAppliedJobsMapFromStorage } from './appliedJobsStorage';
import MultiAtsSimulator from './MultiAtsSimulator';
import InterviewDashboard from './interview/InterviewDashboard';
import {
  BestFitRolesCards,
  CareerAnalysisSidebar,
  CareerMatchHero,
  GapClosingProjectsPanel,
  JobMatchScoreCard,
  ProgressCheckPanel,
  SkillGapRadarCard,
} from './CareerMatchExperience';
import {
  CareerPathSimulatorPanel,
  ExplainableAiPanel,
  HiringTrendForecastPanel,
  ProjectImprovementAdvisorPanel,
  ReadinessAndInterviewPanel,
  ResumeVersionManagerPanel,
  SkillGapImpactPanel,
} from './CareerIntelligencePanels';
import SignInPage from './SignInPage';
import RegisterPage from './RegisterPage';
import ApplicationsModal from './ApplicationsModal';

// --- [TECH STACK: jsPDF & jspdf-autotable] Career Report Generator ---
import { generateCareerReportPdf } from './pdfReport';

// --- [TECH STACK: Custom CSS & Styling] ---
import './App.css';

const AUTH_STORAGE_KEY = 'ra_auth';

const FEATURE_ICONS = {
  target: Target,
  layers: Layers,
  briefcase: Briefcase,
  route: Route,
  globe: Globe,
  shield: Shield,
};

function useCountUp(target, duration = 1200) {
  const [value, setValue] = useState(0);
  const started = useRef(false);

  useEffect(() => {
    if (started.current || !target) return undefined;
    started.current = true;
    const start = performance.now();
    const tick = (now) => {
      const progress = Math.min((now - start) / duration, 1);
      const eased = 1 - (1 - progress) ** 3;
      setValue(Math.round(eased * target));
      if (progress < 1) requestAnimationFrame(tick);
    };
    requestAnimationFrame(tick);
    return undefined;
  }, [target, duration]);

  return value;
}

function BrandName({ variant = 'header' }) {
  return (
    <div className={`ra-brand ra-brand--${variant}`}>
      <span className="ra-brand__resume">Resume</span>
      <span className="ra-brand__analyzer">Analyzer</span>
    </div>
  );
}

function Navbar({
  scrolled,
  user,
  onOpenAuth,
  onLogout,
  onGoHome,
  onOpenApplications,
  onGoRecommendedJobs,
  onOpenInterview,
  isInterviewOpen = false,
  appliedCount = 0,
  hasResults = false,
}) {
  const scrollTo = (id) => {
    onGoHome?.();
    setTimeout(() => {
      document.getElementById(id)?.scrollIntoView({ behavior: 'smooth' });
    }, 50);
  };

  return (
    <nav className={`tw-navbar ${scrolled ? 'tw-navbar--scrolled' : ''}`}>
      <div className="container tw-navbar__inner">
        <div className="tw-brand" role="button" tabIndex={0} onClick={onGoHome} onKeyDown={(e) => e.key === 'Enter' && onGoHome?.()} style={{ cursor: 'pointer' }}>
          <div className="tw-brand__icon">RA</div>
          <BrandName variant="header" />
        </div>
        <div className="tw-nav">
          <a href="#home" onClick={(e) => { e.preventDefault(); scrollTo('home'); }}>Home</a>
          <a href="#services" onClick={(e) => { e.preventDefault(); scrollTo('services'); }}>Services</a>
          <a href="#upload" onClick={(e) => { e.preventDefault(); scrollTo('upload'); }}>Analyze</a>
          <a href="#multi-ats" onClick={(e) => { e.preventDefault(); scrollTo('multi-ats'); }}>Multi-ATS Simulator</a>
          <a
            href="#ai-interview"
            className={isInterviewOpen ? 'fw-bold text-success' : ''}
            onClick={(e) => {
              e.preventDefault();
              onOpenInterview?.();
            }}
          >
            <MessageSquare size={14} className="me-1" style={{ verticalAlign: '-2px' }} />
            AI Interview
          </a>
          <a href="#process" onClick={(e) => { e.preventDefault(); scrollTo('process'); }}>Process</a>
          {hasResults && (
            <a
              href="#listings"
              onClick={(e) => {
                e.preventDefault();
                onGoRecommendedJobs?.();
              }}
            >
              Recommended Jobs
            </a>
          )}
        </div>
        <div className="tw-navbar__actions">
          <button
            type="button"
            className="btn btn-outline-success btn-sm d-inline-flex align-items-center gap-1"
            style={{ borderRadius: '20px', padding: '0.3rem 0.8rem', fontSize: '0.82rem', fontWeight: 600 }}
            onClick={onOpenApplications}
            title="Track applied jobs, emails, and recruiter replies"
          >
            <Briefcase size={14} />
            <span>Applied Jobs</span>
            {appliedCount > 0 && (
              <span className="badge bg-success text-white ms-1 rounded-pill" style={{ fontSize: '0.7rem' }}>
                {appliedCount}
              </span>
            )}
          </button>
          {user ? (
            <>
              <span className="tw-navbar__user" title={user.email || user.phone || user.name}>
                <User size={16} />
                {user.name}
              </span>
              <button type="button" className="tw-nav-icon-btn" onClick={onLogout} title="Sign out" aria-label="Sign out">
                <LogOut size={18} />
                <span>Sign out</span>
              </button>
            </>
          ) : (
            <>
              <button type="button" className="tw-nav-icon-btn" onClick={() => onOpenAuth('register')} title="Register" aria-label="Register">
                <UserPlus size={18} />
                <span>Register</span>
              </button>
              <button type="button" className="tw-nav-icon-btn" onClick={() => onOpenAuth('signin')} title="Sign in" aria-label="Sign in">
                <LogIn size={18} />
                <span>Sign in</span>
              </button>
            </>
          )}
          <button type="button" className="btn btn-primary tw-btn-primary btn-sm" onClick={() => scrollTo('upload')}>
            Get Started
          </button>
        </div>
      </div>
    </nav>
  );
}

function StatsBar({ stats }) {
  const analyses = useCountUp(stats?.total_analyses ?? 0);
  const domains = useCountUp(stats?.domains_supported ?? 8);
  const roles = useCountUp(stats?.job_roles_per_scan ?? 5);
  const jobsPerRole = stats?.jobs_per_role ?? 4;

  const items = [
    { value: analyses, label: 'Resumes Analyzed' },
    { value: domains, label: 'Career Domains' },
    { value: roles, label: 'Roles Per Scan' },
    { value: jobsPerRole, label: 'Listings Per Role' },
  ];

  return (
    <div className="tw-stats">
      {items.map((item) => (
        <article key={item.label} className="tw-stat">
          <div className="tw-stat__value">{item.value}{item.label === 'Listings Per Role' ? '' : '+'}</div>
          <div className="tw-stat__label">{item.label}</div>
        </article>
      ))}
    </div>
  );
}

function ServicesGrid({ features }) {
  return (
    <section id="services" className="tw-section tw-section--alt">
      <div className="container">
        <div className="tw-section-head text-center">
          <span className="tw-section-label">Our Services</span>
          <h2 className="tw-section-title">Professional Career Solutions</h2>
          <p className="tw-section-sub">
            Complete talent intelligence services — like a premium real estate agency, but for your career path
          </p>
        </div>
        <div className="row g-4">
          {(features || []).map((feat) => {
            const Icon = FEATURE_ICONS[feat.icon] || Zap;
            return (
              <div key={feat.id} className="col-md-6 col-lg-4">
                <article className="tw-service-card">
                  <div className="tw-service-card__icon">
                    <Icon size={24} strokeWidth={2} />
                  </div>
                  <h3>{feat.title}</h3>
                  <p>{feat.description}</p>
                </article>
              </div>
            );
          })}
        </div>
      </div>
    </section>
  );
}

function ProcessSteps({ step }) {
  const steps = [
    { id: 1, label: 'Upload Resume', icon: Upload },
    { id: 2, label: 'AI Deep Scan', icon: FileSearch },
    { id: 3, label: 'Career Report', icon: FileText },
  ];
  return (
    <section className="tw-section tw-section--after-upload" id="process">
      <div className="container">
        <div className="tw-section-head text-center">
          <span className="tw-section-label">Process</span>
          <h2 className="tw-section-title">Your Career Journey in 3 Steps</h2>
        </div>
        <div className="tw-process">
          {steps.map((s) => {
            const Icon = s.icon;
            const status = step > s.id ? 'done' : step === s.id ? 'active' : 'pending';
            return (
              <div key={s.id} className={`tw-process__step tw-process__step--${status}`}>
                <div className="tw-process__node">
                  {status === 'done' ? <CheckCircle2 size={24} /> : <Icon size={24} />}
                </div>
                <span className="tw-process__label">{s.label}</span>
              </div>
            );
          })}
        </div>
      </div>
    </section>
  );
}

const SAMPLE_DEMO_RESUME = `Aarav Sharma
Email: aarav.sharma@example.com | Phone: +91 9876543210 | Bengaluru, India

PROFESSIONAL SUMMARY
Software Engineer with 3 years of experience building Python FastAPI microservices and React dashboards.

SKILLS
Python, FastAPI, React, JavaScript, TypeScript, PostgreSQL, Redis, Docker, AWS, Git, REST APIs

EXPERIENCE
Software Engineer | Nimbus Tech (2022 - Present)
- Architected FastAPI microservices handling 45k daily requests and reduced latency by 34%.
- Built React analytics dashboards for 12 enterprise clients.
- Automated Docker deployments on AWS, cutting release times by 40%.

EDUCATION
B.Tech in Computer Science | RV College of Engineering (2018 - 2022) | CGPA: 8.7/10

PROJECTS
ATS Intelligence Engine: Built full-stack resume parser and job matcher with Python, FastAPI, and React.`;

function UploadSection({ file, setFile, loading, error, onAnalyze, onAnalyzeSample }) {
  const onDrop = useCallback((accepted) => {
    if (accepted?.[0]) setFile(accepted[0]);
  }, [setFile]);

  const { getRootProps, getInputProps, isDragActive } = useDropzone({
    onDrop,
    accept: { 'application/pdf': ['.pdf'] },
    maxFiles: 1,
    multiple: false,
    disabled: loading,
  });

  return (
    <section className="tw-section tw-section--upload" id="upload">
      <div className="container">
        <div className="row justify-content-center">
          <div className="col-lg-8">
            <div className="tw-section-head text-center mb-4">
              <span className="tw-section-label">Resume Analyzer</span>
              <h2 className="tw-section-title">Upload Your Resume for Analysis</h2>
              <p className="tw-section-sub">PDF format only — get ATS score, skills, gaps, and live job listings</p>
            </div>
            <div
              {...getRootProps()}
              className={`tw-upload-box ${isDragActive ? 'tw-upload-box--active' : ''} ${file ? 'tw-upload-box--ready' : ''} ${loading ? 'tw-upload-box--disabled' : ''}`}
            >
              <input {...getInputProps()} />
              <div className="tw-upload-box__icon">
                <Upload size={32} strokeWidth={1.75} />
              </div>
              {file ? (
                <>
                  <p className="tw-upload-box__title">{file.name}</p>
                  <p className="tw-upload-box__meta">{(file.size / 1024).toFixed(1)} KB · ready for analysis</p>
                </>
              ) : (
                <>
                  <p className="tw-upload-box__title">
                    {isDragActive ? 'Release to upload' : 'Drag & drop your resume PDF here'}
                  </p>
                  <p className="tw-upload-box__meta">or click to browse files</p>
                </>
              )}
            </div>
            <div className="d-flex flex-column flex-sm-row gap-2">
              <button
                type="button"
                className="btn btn-primary tw-btn-primary flex-grow-1"
                onClick={onAnalyze}
                disabled={loading || !file}
              >
                {loading ? (
                  <>
                    <Loader2 className="tw-loading__icon d-inline-block me-2" size={18} style={{ animation: 'tw-spin 0.9s linear infinite' }} />
                    Analyzing Resume…
                  </>
                ) : (
                  'Launch Career Analysis'
                )}
              </button>
              <button
                type="button"
                className="btn btn-outline-secondary fw-semibold"
                style={{ borderRadius: '8px', padding: '0.6rem 1.15rem' }}
                onClick={onAnalyzeSample}
                disabled={loading}
              >
                Try Sample Resume
              </button>
            </div>
            {error && <div className="tw-alert" role="alert">{error}</div>}
          </div>
        </div>
      </div>
    </section>
  );
}

function Footer({ hasResults = false, onOpenInterview }) {
  const scrollTo = (id) => {
    document.getElementById(id)?.scrollIntoView({ behavior: 'smooth' });
  };

  return (
    <footer className="tw-footer">
      <div className="container">
        <div className="row g-4">
          <div className="col-lg-5">
            <BrandName variant="footer" />
            <p className="tw-footer__tag">Professional career intelligence — ATS scoring, skill mapping &amp; live India job listings</p>
          </div>
          <div className="col-6 col-lg-3">
            <h5>Quick Links</h5>
            <ul>
              <li><a href="#home" onClick={(e) => { e.preventDefault(); scrollTo('home'); }}>Home</a></li>
              <li><a href="#services" onClick={(e) => { e.preventDefault(); scrollTo('services'); }}>Services</a></li>
              <li><a href="#upload" onClick={(e) => { e.preventDefault(); scrollTo('upload'); }}>Analyze</a></li>
              <li><a href="#multi-ats" onClick={(e) => { e.preventDefault(); scrollTo('multi-ats'); }}>Multi-ATS Simulator</a></li>
              <li><a href="#ai-interview" onClick={(e) => { e.preventDefault(); onOpenInterview?.(); }}>AI Interview</a></li>
              {hasResults && (
                <li><a href="#listings" onClick={(e) => { e.preventDefault(); scrollTo('listings'); }}>Recommended Jobs</a></li>
              )}
            </ul>
          </div>
          <div className="col-6 col-lg-4">
            <h5>Contact</h5>
            <ul>
              <li>
                <Mail size={14} className="me-1" />
                <a href="mailto:spakash134@gmail.com">spakash134@gmail.com</a>
              </li>
              <li>
                <Phone size={14} className="me-1" />
                <a href="tel:+917483701130">+91 7483701130</a>
              </li>
            </ul>
          </div>
        </div>
        <div className="tw-footer__bottom">
          © {new Date().getFullYear()} Resume Analyzer · Career Intelligence Platform
        </div>
      </div>
    </footer>
  );
}

function AiCareerSuggestionsSection({ structuredSuggestions, careerSuggestions }) {
  const suggestions = useMemo(() => {
    if (Array.isArray(structuredSuggestions) && structuredSuggestions.length > 0) {
      return structuredSuggestions;
    }
    if (!careerSuggestions) return [];

    const lines = String(careerSuggestions).split('\n').map((l) => l.trim()).filter(Boolean);
    const result = [];
    let cur = null;
    lines.forEach((line) => {
      const isHeader = (line.startsWith('•') && line.includes(':') && !line.includes(' - ')) || line.startsWith('###') || line.startsWith('##');
      if (isHeader) {
        const title = line.replace(/^[•#*\s]+/, '').replace(/:$/, '').trim();
        cur = { title, points: [] };
        result.push(cur);
      } else if (cur) {
        const pt = line.replace(/^[•\-*>\s]+/, '').trim();
        if (pt) cur.points.push(pt);
      } else {
        const pt = line.replace(/^[•\-*>\s]+/, '').trim();
        if (pt) {
          cur = { title: 'Executive Career Guidance', points: [pt] };
          result.push(cur);
        }
      }
    });
    return result.length > 0 ? result : [{ title: 'Personalized AI Career Guidance', points: [String(careerSuggestions)] }];
  }, [structuredSuggestions, careerSuggestions]);

  const [activeTab, setActiveTab] = useState(0);

  if (!suggestions.length) return null;

  return (
    <div className="tw-ai-suggestions-card mb-4">
      <div className="tw-ai-suggestions-head">
        <div className="d-flex align-items-center gap-2">
          <div className="tw-ai-badge-icon">
            <Zap size={20} />
          </div>
          <div>
            <h3 className="tw-ai-title mb-0">AI Career Intelligence & Suggestions</h3>
            <p className="tw-ai-subtitle mb-0">Actionable advice calibrated to your resume content & target role</p>
          </div>
        </div>
        <span className="tw-ai-model-tag">
          <Zap size={12} /> AI Advisor
        </span>
      </div>

      <div className="tw-ai-tabs">
        {suggestions.map((item, idx) => (
          <button
            key={idx}
            type="button"
            className={`tw-ai-tab ${activeTab === idx ? 'tw-ai-tab--active' : ''}`}
            onClick={() => setActiveTab(idx)}
          >
            {item.title}
          </button>
        ))}
      </div>

      {suggestions[activeTab] && (
        <div className="tw-ai-tab-content">
          <div className="tw-ai-category-header">
            <h4>{suggestions[activeTab].title}</h4>
          </div>
          <ul className="tw-ai-points-list">
            {(suggestions[activeTab].points || []).map((pt, i) => (
              <li key={i} className="tw-ai-point-item">
                <CheckCircle2 size={16} className="tw-ai-point-icon" />
                <span>{pt}</span>
              </li>
            ))}
          </ul>
        </div>
      )}
    </div>
  );
}

function App() {
  const [file, setFile] = useState(null);
  const [loading, setLoading] = useState(false);
  const [results, setResults] = useState(null);
  const [error, setError] = useState(null);
  const [platformStats, setPlatformStats] = useState(null);
  const [features, setFeatures] = useState([]);
  const [scrolled, setScrolled] = useState(false);
  const [loadingStep, setLoadingStep] = useState(0);
  const [authPage, setAuthPage] = useState(null);
  const [authUser, setAuthUser] = useState(null);
  const [authToken, setAuthToken] = useState(null);
  const [showApplicationsModal, setShowApplicationsModal] = useState(false);
  const [appliedJobsCount, setAppliedJobsCount] = useState(0);
  const [appliedJobsMap, setAppliedJobsMap] = useState({});
  const [dashboardView, setDashboardView] = useState('role-match');
  const [showInterviewPage, setShowInterviewPage] = useState(false);

  const refreshAppliedJobs = useCallback((overrideEmail) => {
    const localMap = getAppliedJobsMapFromStorage();
    const userEmail =
      (typeof overrideEmail === 'string' && overrideEmail) ||
      authUser?.email ||
      results?.candidate_email ||
      results?.candidate_metadata?.candidate_email ||
      '';
    if (!userEmail) {
      setAppliedJobsMap(localMap);
      setAppliedJobsCount(Object.keys(localMap).length);
      return;
    }
    apiService.getAppliedJobs(userEmail)
      .then((res) => {
        const remoteMap = {};
        if (res?.applied_keys && Array.isArray(res.applied_keys)) {
          if (res.applications_map && typeof res.applications_map === 'object') {
            Object.assign(remoteMap, res.applications_map);
          } else {
            res.applied_keys.forEach((k) => { remoteMap[k] = { status: 'Applied', job_key: k }; });
          }
        }
        const merged = { ...localMap, ...remoteMap };
        setAppliedJobsMap(merged);
        setAppliedJobsCount(Object.keys(merged).length);
      })
      .catch(() => {
        setAppliedJobsMap(localMap);
        setAppliedJobsCount(Object.keys(localMap).length);
      });
  }, [authUser?.email, results?.candidate_email, results?.candidate_metadata?.candidate_email]);

  const refreshAppliedCount = refreshAppliedJobs;

  useEffect(() => {
    refreshAppliedJobs(authUser?.email || '');
  }, [authUser?.email, refreshAppliedJobs]);

  const timelineStep = useMemo(() => {
    if (results) return 3;
    if (loading) return 2;
    if (file) return 2;
    return 1;
  }, [file, loading, results]);

  useEffect(() => {
    try {
      const raw = localStorage.getItem(AUTH_STORAGE_KEY);
      if (!raw) return;
      const saved = JSON.parse(raw);
      if (saved?.token && saved?.user) {
        setAuthToken(saved.token);
        setAuthUser(saved.user);
        apiService
          .getMe(saved.token)
          .then((r) => {
            if (r?.user) {
              setAuthUser(r.user);
              localStorage.setItem(
                AUTH_STORAGE_KEY,
                JSON.stringify({ token: saved.token, user: r.user }),
              );
            }
          })
          .catch(() => {
            localStorage.removeItem(AUTH_STORAGE_KEY);
            setAuthToken(null);
            setAuthUser(null);
          });
      }
    } catch {
      localStorage.removeItem(AUTH_STORAGE_KEY);
    }
  }, []);

  useEffect(() => {
    apiService.getPlatformStats().then((data) => setPlatformStats(data)).catch(() => {});
    apiService.getFeatures().then((data) => setFeatures(data?.features || [])).catch(() => {});
    refreshAppliedJobs();
  }, [refreshAppliedJobs]);

  useEffect(() => {
    const onScroll = () => setScrolled(window.scrollY > 40);
    window.addEventListener('scroll', onScroll, { passive: true });
    return () => window.removeEventListener('scroll', onScroll);
  }, []);

  useEffect(() => {
    if (!loading) {
      setLoadingStep(0);
      return undefined;
    }
    const timers = [
      setTimeout(() => setLoadingStep(1), 800),
      setTimeout(() => setLoadingStep(2), 3000),
      setTimeout(() => setLoadingStep(3), 6000),
    ];
    return () => timers.forEach(clearTimeout);
  }, [loading]);

  const handleAuthSuccess = ({ token, user }) => {
    setAuthToken(token);
    setAuthUser(user);
    localStorage.setItem(AUTH_STORAGE_KEY, JSON.stringify({ token, user }));
    setAuthPage(null);

    // Reset previous resume analysis and old user state so the new account starts completely fresh
    setResults(null);
    setFile(null);
    setError(null);
    setAppliedJobsCount(0);
    setAppliedJobsMap({});

    window.scrollTo({ top: 0, behavior: 'smooth' });
    if (user?.email) {
      refreshAppliedJobs(user.email);
    }
  };

  const handleLogout = async () => {
    try {
      if (authToken) {
        await apiService.logout(authToken);
      }
    } catch {
      /* ignore */
    }
    localStorage.removeItem(AUTH_STORAGE_KEY);
    setAuthToken(null);
    setAuthUser(null);
    setAppliedJobsCount(0);
    setAppliedJobsMap({});
    setResults(null);
    setFile(null);
    setError(null);
  };
  const handleAnalyze = async () => {
    if (!file) return;
    setLoading(true);
    setError(null);
    setResults(null);

    try {
      const data = await apiService.analyzeResume(file);

      if (data?.error) {
        setError(data.error);
        return;
      }

      setResults(data);
      setDashboardView('role-match');
      apiService.getPlatformStats().then((stats) => setPlatformStats(stats)).catch(() => {});
      setTimeout(() => {
        document.getElementById('dashboard')?.scrollIntoView({ behavior: 'smooth' });
      }, 300);
    } catch (err) {
      setError(formatApiError(err));
    } finally {
      setLoading(false);
    }
  };

  const handleAnalyzeSample = async () => {
    setLoading(true);
    setError(null);
    setResults(null);

    try {
      const data = await apiService.analyzeCareerIntelligence({ resumeText: SAMPLE_DEMO_RESUME });
      if (data?.error) {
        setError(data.error);
        return;
      }
      setResults(data);
      setDashboardView('role-match');
      setTimeout(() => {
        document.getElementById('dashboard')?.scrollIntoView({ behavior: 'smooth' });
      }, 300);
    } catch (err) {
      setError(formatApiError(err));
    } finally {
      setLoading(false);
    }
  };

  const matched = useMemo(() => results?.matched_skills ?? [], [results?.matched_skills]);
  const missing = results?.missing_skills ?? [];
  const role = results?.predicted_role;
  const roadmap = results?.learning_roadmap ?? [];
  const careerSuggestions = results?.career_suggestions ?? results?.custom_suggestion ?? '';
  const structuredSuggestions = results?.structured_suggestions ?? [];
  const meta = results?.candidate_metadata ?? {};
  const candidateName = meta.candidate_name || results?.candidate_name || 'Not found';
  const candidateEmail = meta.candidate_email || results?.candidate_email || 'Not found';
  const candidatePhone = meta.candidate_phone || results?.candidate_phone || 'Not found';
  const candidateCollege = meta.candidate_college || results?.candidate_college || 'Not found';
  const detectedDomain = results?.detected_domain || 'Not specified';
  const recommendedRoles = results?.recommended_roles ?? [];
  const jobsByRole = results?.jobs_by_role ?? {};
  const jobsMessage = results?.jobs_message ?? null;
  const jobsCount = results?.jobs_count ?? 0;

  const candidateProfile = useMemo(() => {
    return {
      name: authUser?.name || (candidateName !== 'Not found' ? candidateName : ''),
      email: authUser?.email || (candidateEmail !== 'Not found' ? candidateEmail : ''),
      phone: authUser?.phone || (candidatePhone !== 'Not found' ? candidatePhone : ''),
      college: candidateCollege !== 'Not found' ? candidateCollege : '',
      matchedSkills: matched,
      predictedRole: role || 'Software Developer',
      atsScore: results?.ats_score ?? 85,
    };
  }, [candidateName, candidateEmail, candidatePhone, candidateCollege, matched, role, authUser, results]);

  const generatePDFReport = () => {
    if (!results) return;
    generateCareerReportPdf({
      candidateName,
      candidateEmail,
      candidatePhone,
      candidateCollege,
      detectedDomain,
      role,
      recommendedRoles,
      atsScore: results.ats_score ?? 0,
      matched,
      missing,
      careerSuggestions,
      structuredSuggestions,
      roadmap,
      customRoadmap: results?.custom_roadmap ?? [],
      jobsByRole,
    });
  };

  const loadingSteps = ['Parsing PDF', 'Extracting Skills', 'Matching Roles', 'Fetching Listings'];

  return (
    <div className="tw-app">
      <Navbar
        scrolled={scrolled}
        user={authUser}
        hasResults={Boolean(results)}
        onOpenAuth={(mode) => {
          setShowInterviewPage(false);
          setAuthPage(mode);
        }}
        onLogout={handleLogout}
        onGoHome={() => {
          setAuthPage(null);
          setShowInterviewPage(false);
        }}
        onOpenApplications={() => setShowApplicationsModal(true)}
        onGoRecommendedJobs={() => {
          setAuthPage(null);
          setShowInterviewPage(false);
          setDashboardView('role-match');
          setTimeout(() => {
            document.getElementById('listings')?.scrollIntoView({ behavior: 'smooth' });
          }, 80);
        }}
        onOpenInterview={() => {
          setAuthPage(null);
          setShowInterviewPage(true);
        }}
        isInterviewOpen={showInterviewPage && !authPage}
        appliedCount={appliedJobsCount}
      />

      {authPage === 'signin' && (
        <SignInPage
          onAuthSuccess={handleAuthSuccess}
          onGoRegister={() => setAuthPage('register')}
          onGoHome={() => setAuthPage(null)}
        />
      )}

      {authPage === 'register' && (
        <RegisterPage
          onGoSignIn={() => setAuthPage('signin')}
          onGoHome={() => setAuthPage(null)}
        />
      )}

      {!authPage && showInterviewPage && (
        <InterviewDashboard
          user={authUser}
          currentResults={results}
          onOpenAuth={(mode) => {
            setShowInterviewPage(false);
            setAuthPage(mode);
          }}
          onGoHome={() => setShowInterviewPage(false)}
          onGoAnalyze={() => {
            setShowInterviewPage(false);
            setTimeout(() => {
              document.getElementById('upload')?.scrollIntoView({ behavior: 'smooth' });
            }, 80);
          }}
        />
      )}

      {!authPage && !showInterviewPage && (
        <>
      <CareerMatchHero
        results={results}
        onAnalyzeClick={() => document.getElementById('upload')?.scrollIntoView({ behavior: 'smooth' })}
        onSimulatorClick={() => document.getElementById('multi-ats')?.scrollIntoView({ behavior: 'smooth' })}
        onViewDashboard={() => document.getElementById('dashboard')?.scrollIntoView({ behavior: 'smooth' })}
      />

      <div className="container">
        <div className="tw-hero-search">
          <StatsBar stats={platformStats} />
        </div>
      </div>

      <ServicesGrid features={features} />
      <UploadSection
        file={file}
        setFile={setFile}
        loading={loading}
        error={error}
        onAnalyze={handleAnalyze}
        onAnalyzeSample={handleAnalyzeSample}
      />
      <ProcessSteps step={timelineStep} />

      {loading && (
        <div className="container">
          <div className="tw-loading" role="status" aria-live="polite">
            <Loader2 className="tw-loading__icon" size={36} />
            <p>Processing your resume…</p>
            <div className="tw-loading__steps">
              {loadingSteps.map((label, i) => (
                <span key={label} className={`tw-loading__step ${loadingStep >= i ? 'tw-loading__step--active' : ''}`}>
                  {loadingStep > i ? '✓ ' : ''}{label}
                </span>
              ))}
            </div>
          </div>
        </div>
      )}

      {results && (
        <section className="tw-section tw-section--alt" id="dashboard">
          <div className="container">
            <div className="tw-section-head text-center mb-4">
              <span className="tw-section-label">Analysis Report</span>
              <h2 className="tw-section-title">Your Career Profile</h2>
              <p className="tw-section-sub">Insights derived exclusively from your uploaded resume</p>
            </div>

            <div className="cm-workspace">
              <CareerAnalysisSidebar
                activeView={dashboardView}
                onSelectView={(view) => {
                  setDashboardView(view);
                  setTimeout(() => {
                    document.getElementById('dashboard-active-panel')?.scrollIntoView({ behavior: 'smooth', block: 'start' });
                  }, 40);
                }}
              />

              <div id="dashboard-active-panel" className="cm-main-panel" style={{ scrollMarginTop: '90px' }}>
                {dashboardView === 'role-match' && (
                  <>
                    <JobMatchScoreCard
                      score={results.ats_score ?? 0}
                      roleTitle={role || 'Target Role'}
                      subtitle={detectedDomain}
                      matchedKeywords={matched}
                      missingKeywords={missing}
                      actionLabel="Download PDF Report"
                      onAction={generatePDFReport}
                      onViewRecommendations={() => setDashboardView('skill-gaps')}
                    />
                    <BestFitRolesCards
                      recommendedRoles={recommendedRoles}
                      detectedDomain={detectedDomain}
                      onJumpToJobs={() => document.getElementById('listings')?.scrollIntoView({ behavior: 'smooth' })}
                    />
                    <ExplainableAiPanel
                      recommendations={results.career_intelligence?.explainable_recommendations || []}
                    />
                    <div id="listings" className="mt-4">
                      <LiveJobOpenings
                        recommendedRoles={recommendedRoles}
                        jobsByRole={jobsByRole}
                        jobsMessage={jobsMessage}
                        jobsCount={jobsCount}
                        loading={false}
                        title="Personalized Job Matches — For Your Profile"
                        subtitle="Verified India openings matching your evaluated resume skills & recommended roles"
                        candidateProfile={candidateProfile}
                        appliedJobsMap={appliedJobsMap}
                        onApplySuccess={refreshAppliedJobs}
                        onOpenApplications={() => setShowApplicationsModal(true)}
                      />
                    </div>
                  </>
                )}

                {dashboardView === 'recruiter-pov' && (
                  <>
                    <ReadinessAndInterviewPanel
                      readiness={results.career_intelligence?.application_readiness}
                      interviewInsights={results.career_intelligence?.interview_insights}
                    />
                    <div className="tw-dashboard__meta mb-4">
                      {[
                        ['Candidate Name', candidateName],
                        ['Email', candidateEmail],
                        ['Phone', candidatePhone],
                        ['College', candidateCollege],
                        ['Domain', detectedDomain],
                        ['Target Role', role || 'N/A'],
                        ['Recommended Roles', recommendedRoles.length ? recommendedRoles.join(', ') : 'N/A'],
                      ].map(([label, val]) => (
                        <div key={label} className="tw-dashboard__meta-item">
                          <strong>{label}</strong>
                          {val}
                        </div>
                      ))}
                    </div>

                    {Array.isArray(results.evidence_explanations) && results.evidence_explanations.length > 0 && (
                      <div className="tw-card mb-4">
                        <h3>Recruiter &amp; ATS Evaluation Breakdown</h3>
                        <ul className="mb-0 ps-3">
                          {results.evidence_explanations.map((note, idx) => (
                            <li key={idx} className="mb-2 text-muted">{note}</li>
                          ))}
                        </ul>
                      </div>
                    )}

                    <AiCareerSuggestionsSection
                      structuredSuggestions={structuredSuggestions}
                      careerSuggestions={careerSuggestions}
                    />
                  </>
                )}

                {dashboardView === 'skill-gaps' && (
                  <>
                    <SkillGapRadarCard
                      roleTitle={role || 'Target Role'}
                      recommendedRoles={recommendedRoles}
                      matchedSkills={matched}
                      missingSkills={missing}
                      atsScore={results.ats_score ?? 0}
                      candidateName={candidateName}
                      scoringBreakdown={results.scoring_breakdown}
                    />
                    <SkillGapImpactPanel impact={results.career_intelligence?.skill_gap_impact} />
                  </>
                )}

                {dashboardView === 'roadmap' && (
                  <>
                    <div className="tw-card mb-4">
                      <h3>Step-by-Step Career Roadmap</h3>
                      {roadmap.length > 0 ? (
                        <ol className="ps-3 mb-0">
                          {roadmap.map((stepItem, i) => {
                            const label = typeof stepItem === 'string'
                              ? stepItem
                              : stepItem?.title || stepItem?.step || JSON.stringify(stepItem);
                            const desc = typeof stepItem === 'object' ? stepItem?.description || stepItem?.details : '';
                            return (
                              <li key={i} className="mb-3">
                                <strong style={{ color: '#0f172a' }}>{label}</strong>
                                {desc && <div className="small text-muted mt-1">{desc}</div>}
                              </li>
                            );
                          })}
                        </ol>
                      ) : (
                        <p className="text-muted mb-0">Explore the AI Career Suggestions below for your next steps.</p>
                      )}
                    </div>
                    <AiCareerSuggestionsSection
                      structuredSuggestions={structuredSuggestions}
                      careerSuggestions={careerSuggestions}
                    />
                    <div className="text-center mb-4">
                      <button type="button" className="cm-btn-emerald" onClick={generatePDFReport}>
                        Download Full Career Report (PDF)
                      </button>
                    </div>
                  </>
                )}

                {dashboardView === 'projects' && (
                  <>
                    <ProjectImprovementAdvisorPanel
                      projects={results.career_intelligence?.project_advisor || []}
                    />
                    <GapClosingProjectsPanel
                      missingSkills={missing}
                      roleTitle={role || 'Target Role'}
                    />
                  </>
                )}

                {dashboardView === 'progress-check' && (
                  <>
                    <ProgressCheckPanel
                      atsScore={results.ats_score ?? 0}
                      missingSkills={missing}
                      onOpenMultiAts={() => document.getElementById('multi-ats')?.scrollIntoView({ behavior: 'smooth' })}
                    />
                    <ResumeVersionManagerPanel
                      currentResults={results}
                      readinessScore={results.career_intelligence?.application_readiness?.readiness_score ?? 0}
                      userEmail={authUser?.email || ''}
                    />
                  </>
                )}

                {dashboardView === 'career-paths' && (
                  <CareerPathSimulatorPanel
                    simulator={results.career_intelligence?.career_path_simulator}
                  />
                )}

                {dashboardView === 'hiring-trends' && (
                  <HiringTrendForecastPanel
                    forecast={results.career_intelligence?.hiring_trend_forecast}
                  />
                )}
              </div>
            </div>
          </div>
        </section>
      )}

      <MultiAtsSimulator sharedFile={file} onFileChange={setFile} />

      <Footer
        hasResults={Boolean(results)}
        onOpenInterview={() => {
          setAuthPage(null);
          setShowInterviewPage(true);
        }}
      />
        </>
      )}

      <ApplicationsModal
        isOpen={showApplicationsModal}
        onClose={() => setShowApplicationsModal(false)}
        candidateEmail={authUser?.email || (candidateEmail !== 'Not found' ? candidateEmail : '')}
        onApplicationUpdated={refreshAppliedCount}
      />
    </div>
  );
}

export default App;
