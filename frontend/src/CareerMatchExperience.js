import React, { useMemo, useState } from 'react';
import {
  ArrowRight,
  BarChart3,
  Briefcase,
  Check,
  CheckCircle2,
  Compass,
  Download,
  FileText,
  Gauge,
  Lightbulb,
  Map as MapIcon,
  Search,
  Sparkles,
  Star,
  Target,
  TrendingUp,
  UserCheck,
  Wrench,
  Zap,
} from 'lucide-react';
import './CareerMatchExperience.css';

const PREVIEW_MATCHED = [
  'Python', 'FastAPI', 'React', 'SQL', 'PostgreSQL', 'Docker', 'REST APIs', 'Git', 'TypeScript', 'AWS',
];
const PREVIEW_MISSING = [
  'Kubernetes', 'Terraform', 'GraphQL', 'CI/CD Pipelines', 'System Design',
];

function getMatchStatusLabel(score) {
  if (score >= 82) return 'Strong Match';
  if (score >= 65) return 'Good Match';
  if (score >= 48) return 'Moderate Fit';
  return 'Needs Tuning';
}

/**
 * Dark Emerald "Job Match Score" Card (Image 2 UX).
 */
export function JobMatchScoreCard({
  score = 78,
  roleTitle = 'Data Analyst',
  subtitle = 'Tailored ATS & Keyword Evaluation',
  matchedKeywords = PREVIEW_MATCHED,
  missingKeywords = PREVIEW_MISSING,
  onAction = null,
  actionLabel = 'Share Report',
  onViewRecommendations = null,
  isPreview = false,
}) {
  const safeScore = Math.max(0, Math.min(100, Math.round(Number(score) || 0)));
  const radius = 60;
  const circumference = 2 * Math.PI * radius;
  const dashOffset = circumference - (safeScore / 100) * circumference;
  const potentialGain = Math.min(25, Math.max(6, Math.round((100 - safeScore) * 0.48)));

  return (
    <div className="cm-match-card">
      <div className="cm-match-card__head">
        <div className="cm-match-card__title-wrap">
          <span className="cm-match-card__badge">
            <Gauge size={18} />
          </span>
          <div>
            <h3 className="cm-match-card__title">Job Match Score</h3>
            <p className="cm-match-card__sub">
              {roleTitle} · {subtitle}{isPreview ? ' (Live Preview)' : ''}
            </p>
          </div>
        </div>
        {onAction && (
          <button type="button" className="cm-match-btn-outline" onClick={onAction}>
            <Download size={14} /> {actionLabel}
          </button>
        )}
      </div>

      <div className="cm-match-card__body">
        <div className="cm-match-ring-col">
          <div className="cm-ring-wrap">
            <svg viewBox="0 0 140 140" role="img" aria-label={`Job match score ${safeScore}%`}>
              <circle cx="70" cy="70" r={radius} fill="none" stroke="#dcfce7" strokeWidth="10" />
              <circle
                cx="70"
                cy="70"
                r={radius}
                fill="none"
                stroke={safeScore >= 70 ? '#10b981' : safeScore >= 50 ? '#f59e0b' : '#ef4444'}
                strokeWidth="10"
                strokeLinecap="round"
                strokeDasharray={circumference}
                strokeDashoffset={dashOffset}
                style={{ transition: 'stroke-dashoffset 0.55s ease' }}
              />
            </svg>
            <div className="cm-ring-center">
              <span className="cm-ring-pct">{safeScore}%</span>
              <span className="cm-ring-status">{getMatchStatusLabel(safeScore)}</span>
            </div>
          </div>

          <p className="cm-match-note">
            {safeScore >= 70
              ? 'You have a strong match for this role. Focus on the missing keywords to push past 90%.'
              : 'Add missing role keywords and quantified impact bullets to boost ATS ranking.'}
          </p>

          <div className="cm-potential-box">
            <TrendingUp size={18} style={{ color: '#059669', flexShrink: 0 }} />
            <div>
              <div className="cm-potential-box__val">+{potentialGain}%</div>
              <div className="cm-potential-box__txt">Score increase potential with missing keywords</div>
            </div>
          </div>
        </div>

        <div>
          <div className="cm-kw-panel">
            <div className="cm-kw-panel__head">
              <span style={{ color: '#064e3b' }}>
                <CheckCircle2 size={14} className="me-1" style={{ color: '#059669' }} />
                Matched Keywords
              </span>
              <span style={{ color: '#059669', fontSize: '0.75rem' }}>
                {matchedKeywords.length} found
              </span>
            </div>
            <div className="cm-kw-chips">
              {matchedKeywords.length > 0 ? (
                matchedKeywords.slice(0, 14).map((kw, i) => (
                  <span key={`${kw}-${i}`} className="cm-kw-chip">
                    {kw} <Check size={12} />
                  </span>
                ))
              ) : (
                <span className="text-muted small">Upload your resume to detect matched skills.</span>
              )}
            </div>
          </div>

          <div className="cm-kw-panel mb-0">
            <div className="cm-kw-panel__head">
              <span style={{ color: '#064e3b' }}>
                <Zap size={14} className="me-1" style={{ color: '#d97706' }} />
                Missing Keywords
              </span>
              <span style={{ color: '#b45309', fontSize: '0.75rem' }}>
                {missingKeywords.length} missing
              </span>
            </div>
            <div className="cm-kw-chips">
              {missingKeywords.length > 0 ? (
                missingKeywords.slice(0, 10).map((kw, i) => (
                  <span key={`${kw}-${i}`} className="cm-kw-chip cm-kw-chip--miss">
                    {kw}
                  </span>
                ))
              ) : (
                <span className="small fw-semibold" style={{ color: '#059669' }}>No critical missing keywords!</span>
              )}
            </div>
          </div>
        </div>
      </div>

      <div className="cm-match-tip">
        <div className="cm-match-tip__text">
          <Lightbulb size={16} style={{ color: '#059669', flexShrink: 0 }} />
          <span>
            Tip: Incorporate missing keywords into your experience bullets and skills section where genuinely evidenced.
          </span>
        </div>
        {onViewRecommendations && (
          <button type="button" className="cm-match-btn-outline" onClick={onViewRecommendations}>
            View Recommendations
          </button>
        )}
      </div>
    </div>
  );
}

/**
 * Dark Emerald Hero Showcase (Image 2 UX).
 */
export function CareerMatchHero({ results = null, onAnalyzeClick, onSimulatorClick, onViewDashboard }) {
  const hasResults = Boolean(results);
  return (
    <section className="cm-hero" id="home">
      <div className="container">
        <div className="cm-hero-grid">
          <div>
            <div className="cm-brand-pill">
              <span className="cm-brand-pill__mark">
                <Compass size={16} />
              </span>
              <span className="cm-brand-pill__text">
                Resume <span>Analyzer</span>
              </span>
            </div>

            <h1 className="cm-hero__title">
              See how well you match.
              <span>Land interviews.</span>
            </h1>

            <p className="cm-hero__sub">
              Our AI analyzes your resume against target roles and multiple ATS engines to calculate your match score, uncover skill gaps, and build your step-by-step career roadmap.
            </p>

            <div className="cm-hero-features">
              <div className="cm-hero-feature">
                <span className="cm-hero-feature__icon">
                  <Target size={18} />
                </span>
                <div>
                  <h3 className="cm-hero-feature__title">Accurate match scoring</h3>
                  <p className="cm-hero-feature__desc">AI-powered analysis of keywords, sections, readability &amp; formatting.</p>
                </div>
              </div>

              <div className="cm-hero-feature">
                <span className="cm-hero-feature__icon">
                  <TrendingUp size={18} />
                </span>
                <div>
                  <h3 className="cm-hero-feature__title">Actionable insights</h3>
                  <p className="cm-hero-feature__desc">See what&apos;s missing with proficiency radar charts and recruiter POV.</p>
                </div>
              </div>

              <div className="cm-hero-feature">
                <span className="cm-hero-feature__icon">
                  <FileText size={18} />
                </span>
                <div>
                  <h3 className="cm-hero-feature__title">Multi-ATS Score Simulator</h3>
                  <p className="cm-hero-feature__desc">Test your resume against multiple job descriptions at once.</p>
                </div>
              </div>
            </div>

            <div className="tw-hero__actions">
              <button type="button" className="cm-btn-emerald" onClick={onAnalyzeClick}>
                Analyze My Resume <ArrowRight size={16} />
              </button>
              <button type="button" className="cm-btn-ghost-dark" onClick={onSimulatorClick}>
                <BarChart3 size={16} /> Multi-ATS Simulator
              </button>
            </div>
          </div>

          <div>
            <JobMatchScoreCard
              score={hasResults ? results.ats_score ?? 0 : 78}
              roleTitle={hasResults ? results.predicted_role || 'Target Role' : 'Full Stack / Data Analyst'}
              subtitle={hasResults ? results.detected_domain || 'Evaluated Resume' : 'Sample ATS Analysis'}
              matchedKeywords={hasResults ? results.matched_skills || [] : PREVIEW_MATCHED}
              missingKeywords={hasResults ? results.missing_skills || [] : PREVIEW_MISSING}
              isPreview={!hasResults}
              actionLabel={hasResults ? 'View Dashboard' : 'Upload Resume'}
              onAction={hasResults ? onViewDashboard : onAnalyzeClick}
              onViewRecommendations={hasResults ? onViewDashboard : onSimulatorClick}
            />
          </div>
        </div>
      </div>
    </section>
  );
}

/**
 * Left Sidebar Navigation (Image 3 UX).
 */
export function CareerAnalysisSidebar({ activeView, onSelectView }) {
  const analysisItems = [
    {
      id: 'role-match',
      title: 'Role Match',
      subtitle: 'Top 3 best-fit roles',
      icon: Target,
    },
    {
      id: 'recruiter-pov',
      title: 'Recruiter POV',
      subtitle: 'How they see you',
      icon: UserCheck,
    },
    {
      id: 'skill-gaps',
      title: 'Skill Gaps',
      subtitle: "What's missing",
      icon: Search,
    },
    {
      id: 'jobs',
      title: 'Recommended Jobs',
      subtitle: 'Live openings to apply',
      icon: Briefcase,
    },
    {
      id: 'roadmap',
      title: 'Roadmap',
      subtitle: 'Step-by-step plan',
      icon: MapIcon,
    },
    {
      id: 'projects',
      title: 'Projects',
      subtitle: 'Build to close gaps',
      icon: Wrench,
    },
  ];

  return (
    <aside className="cm-sidebar" aria-label="Analysis navigation">
      <div className="cm-sidebar__section-label">Analysis</div>
      <div className="cm-sidebar__nav">
        {analysisItems.map((item) => {
          const Icon = item.icon;
          const isActive = activeView === item.id;
          return (
            <button
              key={item.id}
              type="button"
              className={`cm-sidebar__item ${isActive ? 'cm-sidebar__item--active' : ''}`}
              onClick={() => onSelectView(item.id)}
            >
              <span className="cm-sidebar__icon">
                <Icon size={18} />
              </span>
              <div>
                <div className="cm-sidebar__title">{item.title}</div>
                <div className="cm-sidebar__sub">{item.subtitle}</div>
              </div>
            </button>
          );
        })}
      </div>

      <div className="cm-sidebar__divider" />

      <div className="cm-sidebar__section-label">Track Growth</div>
      <div className="cm-sidebar__nav">
        {[
          { id: 'progress-check', title: 'Progress Check', subtitle: 'Before & after + Versions', icon: Zap },
          { id: 'career-paths', title: 'Career Paths', subtitle: 'Backend vs Full Stack vs AI', icon: Compass },
          { id: 'hiring-trends', title: 'Hiring Trends', subtitle: 'Emerging skills forecast', icon: TrendingUp },
        ].map((item) => {
          const Icon = item.icon;
          const isActive = activeView === item.id;
          return (
            <button
              key={item.id}
              type="button"
              className={`cm-sidebar__item ${isActive ? 'cm-sidebar__item--active-purple' : ''}`}
              onClick={() => onSelectView(item.id)}
            >
              <span
                className="cm-sidebar__icon"
                style={!isActive ? { color: '#6d28d9', background: '#f3f0ff' } : undefined}
              >
                <Icon size={18} />
              </span>
              <div>
                <div className="cm-sidebar__title" style={!isActive ? { color: '#5b21b6' } : undefined}>
                  {item.title}
                </div>
                <div className="cm-sidebar__sub" style={!isActive ? { color: '#8b5cf6' } : undefined}>
                  {item.subtitle}
                </div>
              </div>
            </button>
          );
        })}
      </div>
    </aside>
  );
}

const ROLE_SKILL_BENCHMARKS = [
  {
    match: ['data analyst', 'business intelligence', 'analytics'],
    skills: [
      { name: 'SQL', desired: 5 },
      { name: 'Python', desired: 4 },
      { name: 'Excel', desired: 4 },
      { name: 'Tableau', desired: 4 },
      { name: 'Power BI', desired: 4 },
      { name: 'Statistics', desired: 4 },
    ],
    desiredAxes: { tech: 84, tools: 88, domain: 86, soft: 82, proof: 80, ats: 84 },
  },
  {
    match: ['java', 'spring'],
    skills: [
      { name: 'Java', desired: 5 },
      { name: 'Spring Boot', desired: 5 },
      { name: 'SQL', desired: 4 },
      { name: 'REST APIs', desired: 4 },
      { name: 'Docker', desired: 4 },
      { name: 'Microservices', desired: 4 },
    ],
    desiredAxes: { tech: 90, tools: 86, domain: 88, soft: 78, proof: 86, ats: 85 },
  },
  {
    match: ['mern'],
    skills: [
      { name: 'MongoDB', desired: 4 },
      { name: 'Express.js', desired: 4 },
      { name: 'React', desired: 5 },
      { name: 'Node.js', desired: 5 },
      { name: 'JavaScript', desired: 5 },
      { name: 'REST APIs', desired: 4 },
    ],
    desiredAxes: { tech: 88, tools: 90, domain: 84, soft: 80, proof: 86, ats: 84 },
  },
  {
    match: ['full stack', 'fullstack'],
    skills: [
      { name: 'React', desired: 5 },
      { name: 'JavaScript', desired: 5 },
      { name: 'Node.js', desired: 4 },
      { name: 'TypeScript', desired: 4 },
      { name: 'SQL', desired: 4 },
      { name: 'Docker', desired: 4 },
    ],
    desiredAxes: { tech: 88, tools: 89, domain: 85, soft: 82, proof: 86, ats: 85 },
  },
  {
    match: ['python'],
    skills: [
      { name: 'Python', desired: 5 },
      { name: 'FastAPI', desired: 4 },
      { name: 'Django', desired: 4 },
      { name: 'PostgreSQL', desired: 4 },
      { name: 'Docker', desired: 4 },
      { name: 'Pytest', desired: 4 },
    ],
    desiredAxes: { tech: 90, tools: 85, domain: 86, soft: 78, proof: 85, ats: 84 },
  },
  {
    match: ['backend', 'api engineer'],
    skills: [
      { name: 'Node.js', desired: 4 },
      { name: 'Python', desired: 4 },
      { name: 'SQL', desired: 5 },
      { name: 'REST APIs', desired: 5 },
      { name: 'Redis', desired: 4 },
      { name: 'Docker', desired: 4 },
    ],
    desiredAxes: { tech: 90, tools: 86, domain: 88, soft: 78, proof: 87, ats: 85 },
  },
  {
    match: ['frontend', 'ui developer', 'react developer'],
    skills: [
      { name: 'React', desired: 5 },
      { name: 'JavaScript', desired: 5 },
      { name: 'TypeScript', desired: 4 },
      { name: 'CSS', desired: 4 },
      { name: 'HTML', desired: 4 },
      { name: 'Testing', desired: 4 },
    ],
    desiredAxes: { tech: 86, tools: 90, domain: 84, soft: 82, proof: 85, ats: 84 },
  },
  {
    match: ['devops', 'cloud', 'sre', 'platform'],
    skills: [
      { name: 'Docker', desired: 5 },
      { name: 'Kubernetes', desired: 5 },
      { name: 'AWS', desired: 5 },
      { name: 'Terraform', desired: 4 },
      { name: 'CI/CD', desired: 4 },
      { name: 'Linux', desired: 4 },
    ],
    desiredAxes: { tech: 89, tools: 92, domain: 88, soft: 76, proof: 88, ats: 84 },
  },
  {
    match: ['ai', 'machine learning', 'ml', 'data scientist', 'nlp'],
    skills: [
      { name: 'Python', desired: 5 },
      { name: 'Machine Learning', desired: 5 },
      { name: 'TensorFlow', desired: 4 },
      { name: 'PyTorch', desired: 4 },
      { name: 'SQL', desired: 4 },
      { name: 'LLMs', desired: 4 },
    ],
    desiredAxes: { tech: 92, tools: 87, domain: 91, soft: 79, proof: 87, ats: 84 },
  },
  {
    match: ['vlsi', 'rtl', 'asic', 'fpga', 'semiconductor'],
    skills: [
      { name: 'Verilog', desired: 5 },
      { name: 'SystemVerilog', desired: 5 },
      { name: 'UVM', desired: 4 },
      { name: 'Static Timing Analysis', desired: 4 },
      { name: 'RTL Design', desired: 5 },
      { name: 'Synthesis', desired: 4 },
    ],
    desiredAxes: { tech: 92, tools: 88, domain: 93, soft: 76, proof: 86, ats: 84 },
  },
  {
    match: ['embedded', 'firmware', 'iot'],
    skills: [
      { name: 'C', desired: 5 },
      { name: 'C++', desired: 4 },
      { name: 'RTOS', desired: 4 },
      { name: 'Microcontrollers', desired: 5 },
      { name: 'I2C/SPI/UART', desired: 4 },
      { name: 'Embedded Linux', desired: 4 },
    ],
    desiredAxes: { tech: 90, tools: 87, domain: 90, soft: 76, proof: 86, ats: 83 },
  },
];

function getRoleBenchmark(roleName) {
  const low = String(roleName || '').toLowerCase();
  const found = ROLE_SKILL_BENCHMARKS.find((entry) => entry.match.some((kw) => low.includes(kw)));
  if (found) return found;
  return {
    skills: [
      { name: 'Python', desired: 4 },
      { name: 'JavaScript', desired: 4 },
      { name: 'SQL', desired: 4 },
      { name: 'Git', desired: 4 },
      { name: 'REST APIs', desired: 4 },
      { name: 'System Design', desired: 4 },
    ],
    desiredAxes: { tech: 88, tools: 84, domain: 85, soft: 80, proof: 82, ats: 86 },
  };
}

function skillMatchesList(targetSkill, candidateSkills) {
  const t = String(targetSkill || '').toLowerCase().trim();
  if (!t) return false;
  return (candidateSkills || []).some((cs) => {
    const c = String(cs || '').toLowerCase().trim();
    if (!c) return false;
    if (c === t) return true;
    if (t === 'express.js' && c.includes('express')) return true;
    if (t === 'node.js' && c.includes('node')) return true;
    if (t === 'ci/cd' && (c.includes('ci/cd') || c.includes('cicd') || c.includes('github actions'))) return true;
    if (t === 'llms' && (c.includes('llm') || c.includes('gemini') || c.includes('genai'))) return true;
    return c.length >= 3 && t.length >= 3 && (c.includes(t) || t.includes(c));
  });
}

/**
 * Skill Gap Radar Chart + Star Proficiency Table (Image 1 UX).
 */
export function SkillGapRadarCard({
  roleTitle = 'Target Role',
  recommendedRoles = [],
  matchedSkills = [],
  missingSkills = [],
  atsScore = 75,
  candidateName = 'Candidate',
  scoringBreakdown = null,
  selectedRole: controlledRole = null,
  onSelectRole = null,
}) {
  const roleChoices = useMemo(() => {
    const list = [roleTitle, ...(recommendedRoles || [])].filter(Boolean);
    return Array.from(new Set(list));
  }, [roleTitle, recommendedRoles]);

  const [internalRole, setInternalRole] = useState(roleChoices[0] || roleTitle);
  const selectedRole = controlledRole || internalRole || roleChoices[0] || roleTitle;

  const handleRoleChange = (nextRole) => {
    setInternalRole(nextRole);
    onSelectRole?.(nextRole);
  };

  const initials = useMemo(() => {
    const clean = String(candidateName || '').trim();
    if (!clean || clean === 'Not found') return 'ME';
    return clean
      .split(/\s+/)
      .slice(0, 2)
      .map((w) => w.charAt(0).toUpperCase())
      .join('');
  }, [candidateName]);

  // Role-specific skill proficiency evaluation comparing candidate's matchedSkills against the selected role
  const proficiencyRows = useMemo(() => {
    const benchmark = getRoleBenchmark(selectedRole);
    const isPrimaryRole =
      String(selectedRole || '').trim().toLowerCase() === String(roleTitle || '').trim().toLowerCase();

    const orderedCandidates = [];
    const seen = new Set();
    const pushSkill = (name, desired, forceGap = null) => {
      const clean = String(name || '').trim();
      const key = clean.toLowerCase();
      if (!clean || seen.has(key)) return;
      seen.add(key);
      const isMatched =
        forceGap === false ? true : forceGap === true ? false : skillMatchesList(clean, matchedSkills);
      orderedCandidates.push({
        skill: clean,
        myLevel: isMatched ? (desired >= 5 ? 5 : 4) : orderedCandidates.length % 2 === 0 ? 1 : 2,
        desired,
        hasGap: !isMatched,
      });
    };

    if (isPrimaryRole && (missingSkills.length > 0 || matchedSkills.length > 0)) {
      missingSkills.slice(0, 4).forEach((s, idx) => pushSkill(s, idx === 2 ? 5 : 4, true));
      benchmark.skills.forEach((b) => pushSkill(b.name, b.desired));
      matchedSkills.slice(0, 4).forEach((s) => pushSkill(s, 4, false));
    } else {
      benchmark.skills.forEach((b) => pushSkill(b.name, b.desired));
    }

    // Sort gaps first or keep crisp 6-row balance
    const gaps = orderedCandidates.filter((r) => r.hasGap);
    const matches = orderedCandidates.filter((r) => !r.hasGap);
    return [...gaps.slice(0, 4), ...matches.slice(0, Math.max(2, 6 - Math.min(4, gaps.length)))].slice(0, 6);
  }, [selectedRole, roleTitle, matchedSkills, missingSkills]);

  // 6 Radar Axes comparing My Skills (blue) vs Selected Job Role Desired (emerald)
  const radarAxes = useMemo(() => {
    const benchmark = getRoleBenchmark(selectedRole);
    const dAxes = benchmark.desiredAxes;
    const totalRows = Math.max(1, proficiencyRows.length);
    const roleMatchedCount = proficiencyRows.filter((r) => !r.hasGap).length;
    const roleRatio = roleMatchedCount / totalRows;

    const baseSkillScore = Math.round(28 + roleRatio * 68);
    const toolsScore = Math.min(
      100,
      Math.max(25, Math.round(baseSkillScore * 0.65 + (scoringBreakdown?.skill_coverage_score ?? atsScore) * 0.35)),
    );
    const domainScore = Math.min(100, Math.max(25, Math.round(32 + roleRatio * 62)));
    const evidenceScore = Math.min(
      100,
      Math.max(30, Math.round((scoringBreakdown?.practical_evidence_score ?? atsScore * 0.9) * (0.75 + roleRatio * 0.25))),
    );
    const qualityScore = Math.min(100, Math.max(35, Math.round(scoringBreakdown?.general_quality_score ?? atsScore)));
    const softScore = Math.min(100, Math.max(40, Math.round((qualityScore + evidenceScore) / 2)));

    return [
      { label: 'Technical Skills', my: baseSkillScore, desired: dAxes.tech },
      { label: 'Tools & Stack', my: toolsScore, desired: dAxes.tools },
      { label: 'Domain Depth', my: domainScore, desired: dAxes.domain },
      { label: 'Soft Skills', my: softScore, desired: dAxes.soft },
      { label: 'Practical Proof', my: evidenceScore, desired: dAxes.proof },
      { label: 'ATS Structure', my: qualityScore, desired: dAxes.ats },
    ];
  }, [selectedRole, proficiencyRows, atsScore, scoringBreakdown]);

  // Build SVG radar polygon points
  const cx = 135;
  const cy = 128;
  const maxR = 82;
  const n = radarAxes.length;

  const getPoint = (idx, pct) => {
    const angle = (Math.PI * 2 * idx) / n - Math.PI / 2;
    const r = (Math.max(10, Math.min(100, pct)) / 100) * maxR;
    return [cx + r * Math.cos(angle), cy + r * Math.sin(angle)];
  };

  const myPoints = radarAxes.map((a, i) => getPoint(i, a.my));
  const desiredPoints = radarAxes.map((a, i) => getPoint(i, a.desired));
  const toPolyStr = (pts) => pts.map(([x, y]) => `${x.toFixed(1)},${y.toFixed(1)}`).join(' ');

  return (
    <div className="cm-radar-shell">
      <div className="cm-radar-topbar">
        <h3 className="cm-radar-role-title">{selectedRole}</h3>
        <div className="cm-radar-controls">
          <select
            className="cm-role-select"
            value={selectedRole}
            onChange={(e) => handleRoleChange(e.target.value)}
            aria-label="Select target role for skill radar"
          >
            {roleChoices.map((r) => (
              <option key={r} value={r}>{r}</option>
            ))}
          </select>
          <span className="cm-avatar-badge" title={candidateName}>
            {initials}
          </span>
        </div>
      </div>

      <div className="cm-radar-legend">
        <span>
          <span className="cm-legend-dot" style={{ background: '#2563eb' }} />
          My Skills
        </span>
        <span className="text-muted fw-normal">vs</span>
        <span>
          <span className="cm-legend-dot" style={{ background: '#10b981' }} />
          Job Role
        </span>
      </div>

      <div className="cm-radar-grid">
        <div className="cm-radar-box">
          <svg viewBox="0 0 270 256" style={{ width: '100%', maxWidth: '280px' }} role="img" aria-label="Skill gap radar chart">
            {[25, 50, 75, 100].map((ring) => (
              <circle
                key={ring}
                cx={cx}
                cy={cy}
                r={(ring / 100) * maxR}
                fill="none"
                stroke="#cbd5e1"
                strokeWidth="0.9"
              />
            ))}
            {radarAxes.map((axis, i) => {
              const [x, y] = getPoint(i, 100);
              const [lx, ly] = getPoint(i, 122);
              return (
                <g key={axis.label}>
                  <line x1={cx} y1={cy} x2={x} y2={y} stroke="#cbd5e1" strokeWidth="0.9" />
                  <text
                    x={lx}
                    y={ly}
                    textAnchor="middle"
                    dominantBaseline="middle"
                    fontSize="9.2"
                    fontWeight="600"
                    fill="#334155"
                  >
                    {axis.label}
                  </text>
                </g>
              );
            })}

            {/* Desired Job Role Polygon (Green) */}
            <polygon
              points={toPolyStr(desiredPoints)}
              fill="rgba(16, 185, 129, 0.24)"
              stroke="#10b981"
              strokeWidth="1.5"
            />
            {desiredPoints.map(([x, y], i) => (
              <circle key={`d-${i}`} cx={x} cy={y} r="3" fill="#059669" />
            ))}

            {/* Candidate Skills Polygon (Blue) */}
            <polygon
              points={toPolyStr(myPoints)}
              fill="rgba(37, 99, 235, 0.28)"
              stroke="#2563eb"
              strokeWidth="1.6"
            />
            {myPoints.map(([x, y], i) => (
              <circle key={`m-${i}`} cx={x} cy={y} r="3" fill="#1d4ed8" />
            ))}
          </svg>
        </div>

        <div style={{ overflowX: 'auto' }}>
          <table className="cm-prof-table">
            <thead>
              <tr>
                <th>Skills</th>
                <th>My Proficiency</th>
                <th>Desired</th>
                <th>Skills Match Status</th>
              </tr>
            </thead>
            <tbody>
              {proficiencyRows.map((row) => (
                <tr key={row.skill}>
                  <td>
                    <span className="cm-skill-pill-name">{row.skill}</span>
                  </td>
                  <td>
                    <span className="cm-star-cell">
                      <Star size={16} fill="#2563eb" stroke="#1e40af" />
                      {row.myLevel}
                    </span>
                  </td>
                  <td>
                    <span className="cm-star-cell">
                      <Star size={16} fill="#10b981" stroke="#047857" />
                      {row.desired}
                    </span>
                  </td>
                  <td>
                    <span className={row.hasGap ? 'cm-gap-status--gap' : 'cm-gap-status--ok'}>
                      {row.hasGap ? 'Proficiency Gap' : 'No Gap'}
                    </span>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}

/**
 * Build-to-Close-Gaps Project Cards + Before/After Progress Check.
 */
export function GapClosingProjectsPanel({ missingSkills = [], roleTitle = 'Target Role' }) {
  const projects = useMemo(() => {
    const gaps = missingSkills.length > 0 ? missingSkills.slice(0, 3) : ['System Design', 'Automated Testing', 'Cloud Deployment'];
    return gaps.map((skill, i) => ({
      title: `${skill} Production Capstone #${i + 1}`,
      targetSkill: skill,
      summary: `Build a deployable ${roleTitle} mini-project demonstrating ${skill} with clear README benchmarks, unit tests, and measurable performance metrics for your resume.`,
    }));
  }, [missingSkills, roleTitle]);

  return (
    <div className="tw-card mb-4">
      <div className="d-flex justify-content-between align-items-center mb-3 flex-wrap gap-2">
        <div>
          <h3 className="mb-0">Projects to Close Skill Gaps</h3>
          <p className="text-muted small mb-0">High-impact portfolio builds tailored to {roleTitle}</p>
        </div>
        <span className="badge rounded-pill" style={{ background: '#e6f4ea', color: '#166534' }}>
          <Sparkles size={12} className="me-1" /> Portfolio Booster
        </span>
      </div>
      <div className="row g-3">
        {projects.map((p) => (
          <div key={p.title} className="col-md-4">
            <div className="p-3 rounded-4 h-100" style={{ background: '#f8fafc', border: '1px solid #e2e8f0' }}>
              <span className="cm-skill-pill-name mb-2">{p.targetSkill}</span>
              <h5 className="fw-bold mt-2" style={{ fontSize: '0.95rem', color: '#0f172a' }}>{p.title}</h5>
              <p className="text-muted small mb-0">{p.summary}</p>
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}

export function ProgressCheckPanel({ atsScore = 75, missingSkills = [], onOpenMultiAts }) {
  const projected = Math.min(96, atsScore + Math.min(22, Math.max(8, missingSkills.length * 3)));
  return (
    <div className="cm-radar-shell mb-4">
      <div className="d-flex justify-content-between align-items-center flex-wrap gap-2 mb-3">
        <div>
          <h3 className="mb-0 fw-bold" style={{ color: '#0f172a' }}>Progress Check — Before &amp; After</h3>
          <p className="text-muted small mb-0">
            Estimated ATS uplift after adding missing keywords and resolving formatting gaps
          </p>
        </div>
        <button type="button" className="cm-btn-emerald" onClick={onOpenMultiAts}>
          <BarChart3 size={15} /> Open Multi-ATS Score Simulator
        </button>
      </div>

      <div className="row g-3">
        <div className="col-md-6">
          <div className="p-4 rounded-4 h-100" style={{ background: '#f8fafc', border: '1px solid #e2e8f0' }}>
            <div className="text-uppercase small fw-bold text-muted">Before Optimization (Current)</div>
            <div className="display-5 fw-bold mt-1" style={{ color: '#475569' }}>{atsScore}%</div>
            <p className="small text-muted mb-0">
              Current baseline ATS score with {missingSkills.length} missing keyword(s).
            </p>
          </div>
        </div>
        <div className="col-md-6">
          <div className="p-4 rounded-4 h-100" style={{ background: '#ecfdf5', border: '1px solid #a7f3d0' }}>
            <div className="text-uppercase small fw-bold" style={{ color: '#047857' }}>After Closing Skill Gaps</div>
            <div className="display-5 fw-bold mt-1" style={{ color: '#059669' }}>
              {projected}% <span className="fs-5">(+{projected - atsScore}%)</span>
            </div>
            <p className="small mb-0" style={{ color: '#065f46' }}>
              Projected score once top missing keywords and role-specific projects are added.
            </p>
          </div>
        </div>
      </div>
    </div>
  );
}

export function BestFitRolesCards({
  recommendedRoles = [],
  detectedDomain = '',
  selectedRole = '',
  onSelectRole = null,
  onJumpToJobs,
}) {
  const topThree = (recommendedRoles || []).slice(0, 3);
  if (!topThree.length) return null;

  return (
    <div className="tw-card mt-4">
      <div className="d-flex justify-content-between align-items-center mb-3 flex-wrap gap-2">
        <div>
          <h3 className="mb-0">Top 3 Best-Fit Roles</h3>
          <p className="text-muted small mb-0">
            Click any role below to inspect its role-specific Skill Gap chart &amp; required skills
          </p>
        </div>
        {onJumpToJobs && (
          <button type="button" className="btn btn-outline-success btn-sm rounded-pill px-3 fw-semibold" onClick={onJumpToJobs}>
            <Briefcase size={14} className="me-1" /> View Live Openings
          </button>
        )}
      </div>
      <div className="row g-3">
        {topThree.map((r, idx) => {
          const isSelected = selectedRole ? selectedRole === r : idx === 0;
          return (
            <div key={r} className="col-md-4">
              <div
                role={onSelectRole ? 'button' : undefined}
                tabIndex={onSelectRole ? 0 : undefined}
                onClick={() => onSelectRole?.(r)}
                onKeyDown={(e) => e.key === 'Enter' && onSelectRole?.(r)}
                className="p-3 rounded-4 h-100"
                style={{
                  cursor: onSelectRole ? 'pointer' : 'default',
                  background: isSelected ? '#ecfdf5' : '#f8fafc',
                  border: isSelected ? '1.5px solid #10b981' : '1px solid #e2e8f0',
                  transition: 'all 0.15s ease',
                }}
              >
                <span className="badge rounded-pill mb-2" style={{ background: idx === 0 || isSelected ? '#059669' : '#475569' }}>
                  #{idx + 1} Best Fit
                </span>
                <h5 className="fw-bold mb-1" style={{ color: '#0f172a', fontSize: '1rem' }}>{r}</h5>
                <p className="text-muted small mb-0">
                  {onSelectRole ? 'Click to view skill gaps & readiness for this role.' : 'Strong overlap with your extracted skills and domain experience.'}
                </p>
              </div>
            </div>
          );
        })}
      </div>
    </div>
  );
}
