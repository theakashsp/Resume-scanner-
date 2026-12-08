import React, { useMemo, useState } from 'react';
import {
  CheckCircle2,
  Circle,
  ChevronDown,
  ChevronRight,
  AlertTriangle,
  Briefcase,
  Target,
  Wrench,
  MessageSquare,
  Sparkles,
  Clock,
} from 'lucide-react';

const GENERIC_STEP_RE = /^(?:step|phase|milestone)\s*\d+$/i;

function stripStepPrefix(text = '') {
  return String(text || '')
    .replace(/^(?:step|phase|milestone)\s*\d+\s*[:.\-–—]\s*/i, '')
    .trim();
}

function getWeakResumeAreas(scoringBreakdown, evidenceExplanations, missingSkills, roleTitle) {
  const gaps = [];
  if (Array.isArray(missingSkills) && missingSkills.length > 0) {
    gaps.push(`Missing technical skills for ${roleTitle}: ${missingSkills.slice(0, 4).join(', ')}`);
  }

  const breakdown = scoringBreakdown && typeof scoringBreakdown === 'object' ? scoringBreakdown : {};
  const dimChecks = [
    { key: 'practical_evidence_score', label: 'Practical Proof (GitHub / deployments / live metrics)', threshold: 70 },
    { key: 'skill_coverage_score', label: 'Role Skill Keyword Coverage', threshold: 75 },
    { key: 'general_quality_score', label: 'ATS Resume Structure & Formatting', threshold: 75 },
  ];
  dimChecks.forEach(({ key, label, threshold }) => {
    const val = breakdown[key];
    if (typeof val === 'number' && val < threshold) {
      gaps.push(`${label} scored ${Math.round(val)}% — tighten bullets & evidence.`);
    }
  });

  if (Array.isArray(evidenceExplanations)) {
    evidenceExplanations.forEach((item) => {
      const msg = typeof item === 'string' ? item : item?.message || item?.summary || '';
      if (msg && /missing|weak|low|add|lacks|improve/i.test(msg)) {
        gaps.push(msg);
      }
    });
  }

  if (gaps.length === 0) {
    gaps.push(
      `Quantified outcome metrics (latency, accuracy, users impacted) for ${roleTitle}`,
      '2-line role-aligned headline summary at the top of your resume'
    );
  }
  return Array.from(new Set(gaps)).slice(0, 4);
}

function enrichRoadmapSteps({
  rawRoadmap = [],
  role = 'Target Role',
  recommendedRoles = [],
  matchedSkills = [],
  missingSkills = [],
  atsScore = 0,
  scoringBreakdown = null,
  evidenceExplanations = [],
  jobsByRole = {},
}) {
  const cleanRole = role || recommendedRoles[0] || 'Target Role';
  const topRoles = (recommendedRoles && recommendedRoles.length > 0 ? recommendedRoles : [cleanRole]).slice(0, 4);
  const weakAreas = getWeakResumeAreas(scoringBreakdown, evidenceExplanations, missingSkills, cleanRole);
  const totalJobs = Object.values(jobsByRole || {}).reduce(
    (sum, list) => sum + (Array.isArray(list) ? list.length : 0),
    0
  );

  const fallbackTemplates = [
    {
      title: `Close Priority Skill & Resume Gaps (${missingSkills.slice(0, 2).join(', ') || cleanRole})`,
      description:
        missingSkills.length > 0
          ? `Address missing core requirements (${missingSkills.slice(0, 3).join(', ')}) and fix weak ATS evidence areas so screening filters match your profile for ${cleanRole}.`
          : `Strengthen your ATS structure and quantify impact metrics across existing experience for ${cleanRole} roles.`,
      timeline: 'Week 1–2',
      missingAreas: weakAreas,
      actionItems: [
        missingSkills[0]
          ? `Build hands-on familiarity with ${missingSkills[0]} and document it in a practical repository module.`
          : `Add a concise 2-line ${cleanRole} summary naming ${matchedSkills.slice(0, 3).join(', ') || 'your core stack'}.`,
        missingSkills[1]
          ? `Practice ${missingSkills[1]} fundamentals and add verified coursework or mini-project evidence.`
          : 'Rewrite 3 experience/project bullets using "Action Verb + Implementation + Measured Outcome (%)".',
        'Ensure core role keywords appear cleanly in Skills, Summary, and top Projects sections.',
      ],
      jobFocus: `Raises ATS screening eligibility toward ${cleanRole} baseline (current ATS: ${atsScore}%).`,
      recommendedTab: 'skill-gaps',
    },
    {
      title: `Build Portfolio Proof & Optimize ATS Impact for ${cleanRole}`,
      description: `Turn theoretical or missing skills (${missingSkills.slice(0, 2).join(' & ') || cleanRole}) into concrete project deliverables recruiters can verify at a glance.`,
      timeline: 'Week 3–4',
      missingAreas: [
        missingSkills.length > 0
          ? `Unproven practical depth in ${missingSkills.slice(0, 3).join(', ')}`
          : `System architecture & production readiness proof for ${cleanRole}`,
        'Bullet-point quantification (latency, scale, test coverage, or business KPI)',
      ],
      actionItems: [
        `Build 1 capstone project combining ${matchedSkills.slice(0, 2).join(' + ') || 'your stack'} with ${missingSkills[0] || 'automated testing & deployment'}.`,
        'Write a crisp GitHub README with architecture diagram, setup steps, and benchmark metrics.',
        'Validate your updated resume against Workday, Greenhouse, and Lever parsers in Multi-ATS Simulator.',
      ],
      jobFocus: `Differentiates your profile for ${topRoles.slice(0, 3).join(', ')}.`,
      recommendedTab: 'projects',
    },
    {
      title: `Target Jobs, Apply & Prepare Interviews (${topRoles.slice(0, 2).join(' / ')})`,
      description: `Transition from preparation into targeted applications across ${topRoles.slice(0, 3).join(', ')} openings while practicing technical & behavioral rounds.`,
      timeline: 'Week 5–6',
      missingAreas: [
        'Role-specific job tailoring & ATS keyword alignment per application',
        `Interview storytelling & problem-solving readiness for ${cleanRole}`,
      ],
      actionItems: [
        totalJobs > 0
          ? `Prioritize ${totalJobs} live matched openings across ${topRoles.slice(0, 2).join(', ')} in Recommended Jobs.`
          : `Search and shortlist ${topRoles.slice(0, 2).join(' & ')} roles matching 70%+ of your verified skills.`,
        `Complete timed MCQ, domain drill, and AI mock interview practice tailored to ${cleanRole}.`,
        'Track every application, company confirmation receipt, and PDF report under Application Reports.',
      ],
      jobFocus: `Converts improved ATS profile into shortlist callbacks and interview offers across ${topRoles.join(', ')}.`,
      recommendedTab: 'jobs',
    },
  ];

  const normalizedInputs = (Array.isArray(rawRoadmap) ? rawRoadmap : []).map((item) => {
    if (typeof item === 'string') {
      const cleaned = stripStepPrefix(item);
      return GENERIC_STEP_RE.test(item.trim()) || !cleaned ? null : { description: cleaned };
    }
    if (item && typeof item === 'object') {
      const rawTitle = String(item.title || '').trim();
      const rawDesc = String(item.description || item.details || item.focus || item.project_idea || '').trim();
      const cleanedDesc = stripStepPrefix(rawDesc);
      const hasUsefulTitle = rawTitle && !GENERIC_STEP_RE.test(rawTitle);
      const hasUsefulDesc = cleanedDesc && !GENERIC_STEP_RE.test(cleanedDesc);
      return {
        title: hasUsefulTitle ? stripStepPrefix(rawTitle) : '',
        description: hasUsefulDesc ? cleanedDesc : '',
        timeline: item.timeline || '',
        missingAreas: Array.isArray(item.missing_areas) && item.missing_areas.length > 0 ? item.missing_areas : null,
        actionItems: Array.isArray(item.action_items) && item.action_items.length > 0 ? item.action_items : null,
        jobFocus: item.job_focus || '',
        recommendedTab: item.recommended_tab || '',
      };
    }
    return null;
  });

  const stepCount = Math.max(3, normalizedInputs.length);
  const steps = [];
  for (let i = 0; i < stepCount; i += 1) {
    const template = fallbackTemplates[Math.min(i, fallbackTemplates.length - 1)];
    const source = normalizedInputs[i] || {};
    const stepNum = i + 1;
    const resolvedDesc = source.description || template.description;
    let resolvedTitle = source.title;
    if (!resolvedTitle) {
      if (source.description && source.description.length > 10) {
        const firstClause = source.description.split('.')[0].trim();
        resolvedTitle = firstClause.length > 88 ? `${firstClause.slice(0, 85).trim()}...` : firstClause;
      } else {
        resolvedTitle = template.title;
      }
    }

    steps.push({
      step: stepNum,
      title: resolvedTitle,
      description: resolvedDesc,
      timeline: source.timeline || template.timeline || `Week ${stepNum * 2 - 1}–${stepNum * 2}`,
      missingAreas: source.missingAreas || template.missingAreas,
      actionItems: source.actionItems || template.actionItems,
      jobFocus: source.jobFocus || template.jobFocus,
      recommendedTab: source.recommendedTab || template.recommendedTab,
    });
  }
  return { steps, weakAreas, topRoles, totalJobs };
}

export default function CareerRoadmapSection({
  roadmap = [],
  role = 'Target Role',
  recommendedRoles = [],
  matchedSkills = [],
  missingSkills = [],
  atsScore = 0,
  scoringBreakdown = null,
  evidenceExplanations = [],
  jobsByRole = {},
  onOpenSection,
  onOpenInterview,
  onOpenMultiAts,
}) {
  const { steps, weakAreas, topRoles, totalJobs } = useMemo(
    () =>
      enrichRoadmapSteps({
        rawRoadmap: roadmap,
        role,
        recommendedRoles,
        matchedSkills,
        missingSkills,
        atsScore,
        scoringBreakdown,
        evidenceExplanations,
        jobsByRole,
      }),
    [roadmap, role, recommendedRoles, matchedSkills, missingSkills, atsScore, scoringBreakdown, evidenceExplanations, jobsByRole]
  );

  const [selectedStepIdx, setSelectedStepIdx] = useState(0);
  const [completedSteps, setCompletedSteps] = useState({});
  const [completedTasks, setCompletedTasks] = useState({});

  const completedCount = steps.filter((s) => completedSteps[s.step]).length;
  const progressPct = Math.round((completedCount / Math.max(1, steps.length)) * 100);

  const toggleStepComplete = (stepNum, e) => {
    e?.stopPropagation();
    setCompletedSteps((prev) => ({ ...prev, [stepNum]: !prev[stepNum] }));
  };

  const toggleActionTask = (stepNum, taskIdx) => {
    const key = `${stepNum}-${taskIdx}`;
    setCompletedTasks((prev) => ({ ...prev, [key]: !prev[key] }));
  };

  return (
    <div className="tw-roadmap-shell mb-4">
      {/* Header & Progress */}
      <div className="tw-roadmap-head">
        <div>
          <span className="tw-roadmap-eyebrow">
            <Sparkles size={13} /> Actionable Career & Resume Plan
          </span>
          <h3 className="tw-roadmap-title mb-1">Step-by-Step Career Roadmap</h3>
          <p className="tw-roadmap-sub mb-0">
            Click any step below to inspect targeted <strong>missing resume areas</strong>, project upgrades, and your{' '}
            <strong>job application roadmap</strong> for {role || topRoles[0]}.
          </p>
        </div>
        <div className="tw-roadmap-progress-box">
          <div className="d-flex justify-content-between align-items-center gap-2 mb-1">
            <span className="small fw-bold text-success">Progress</span>
            <span className="small fw-bold" style={{ color: '#064e3b' }}>
              {completedCount}/{steps.length} Steps
            </span>
          </div>
          <div className="progress" style={{ height: '7px', backgroundColor: '#dcfce7' }}>
            <div
              className="progress-bar bg-success"
              role="progressbar"
              style={{ width: `${progressPct}%` }}
              aria-valuenow={progressPct}
              aria-valuemin={0}
              aria-valuemax={100}
            />
          </div>
        </div>
      </div>

      {/* Snapshot Summary Strip: Missing Resume Areas + Target Jobs */}
      <div className="tw-roadmap-summary-grid">
        <div className="tw-roadmap-summary-card tw-roadmap-summary-card--warn">
          <div className="tw-roadmap-summary-card__title">
            <AlertTriangle size={15} /> Missing Areas in Your Resume
          </div>
          <ul className="tw-roadmap-mini-list">
            {weakAreas.slice(0, 3).map((gap, i) => (
              <li key={i}>{gap}</li>
            ))}
          </ul>
        </div>
        <div className="tw-roadmap-summary-card tw-roadmap-summary-card--jobs">
          <div className="tw-roadmap-summary-card__title">
            <Briefcase size={15} /> Target Job Roadmap ({totalJobs > 0 ? `${totalJobs} Live Openings` : topRoles[0]})
          </div>
          <div className="d-flex flex-wrap gap-1 mt-1">
            {topRoles.map((r) => (
              <span key={r} className="tw-roadmap-role-chip">
                {r}
              </span>
            ))}
          </div>
          <p className="small text-muted mt-2 mb-0">
            Follow Steps 1–{steps.length} to raise ATS readiness ({atsScore}%) and apply with verified skills.
          </p>
        </div>
      </div>

      {/* Interactive Clickable Step Buttons */}
      <div className="tw-roadmap-steps-list" aria-label="Career roadmap steps">
        {steps.map((stepItem, idx) => {
          const isSelected = selectedStepIdx === idx;
          const isDone = Boolean(completedSteps[stepItem.step]);
          return (
            <div
              key={stepItem.step}
              className={`tw-roadmap-step-card ${isSelected ? 'tw-roadmap-step-card--active' : ''} ${
                isDone ? 'tw-roadmap-step-card--done' : ''
              }`}
            >
              <div className="tw-roadmap-step-header">
                <button
                  type="button"
                  aria-label={isDone ? `Mark Step ${stepItem.step} incomplete` : `Mark Step ${stepItem.step} complete`}
                  className="tw-roadmap-check-btn"
                  onClick={(e) => toggleStepComplete(stepItem.step, e)}
                  title={isDone ? 'Completed (click to undo)' : 'Mark step complete'}
                >
                  {isDone ? <CheckCircle2 size={20} className="text-success" /> : <Circle size={20} />}
                </button>
                <button
                  type="button"
                  aria-expanded={isSelected}
                  className="tw-roadmap-step-trigger"
                  onClick={() => setSelectedStepIdx(idx)}
                >
                  <div className="tw-roadmap-step-trigger__main">
                    <div className="d-flex flex-wrap align-items-center gap-2 mb-1">
                      <span className="tw-roadmap-step-pill">Step {stepItem.step}</span>
                      <span className="tw-roadmap-time-pill">
                        <Clock size={12} /> {stepItem.timeline}
                      </span>
                      {isDone && <span className="badge bg-success-subtle text-success">Completed</span>}
                    </div>
                    <div className="tw-roadmap-step-headline">{stepItem.title}</div>
                  </div>
                  <span className="tw-roadmap-chevron" aria-hidden="true">
                    {isSelected ? <ChevronDown size={18} /> : <ChevronRight size={18} />}
                  </span>
                </button>
              </div>

              {isSelected && (
                <div className="tw-roadmap-step-detail" aria-label={`Step ${stepItem.step} details`}>
                  <p className="tw-roadmap-step-desc">{stepItem.description}</p>

                  <div className="tw-roadmap-detail-grid">
                    {/* Missing Areas */}
                    <div className="tw-roadmap-detail-box">
                      <div className="tw-roadmap-detail-box__head">
                        <AlertTriangle size={14} className="text-warning" /> Resume Gaps Fixed in Step {stepItem.step}
                      </div>
                      <ul className="tw-roadmap-detail-list">
                        {stepItem.missingAreas.map((gap, gIdx) => (
                          <li key={gIdx}>{gap}</li>
                        ))}
                      </ul>
                    </div>

                    {/* Jobs & Action Plan */}
                    <div className="tw-roadmap-detail-box">
                      <div className="tw-roadmap-detail-box__head">
                        <Target size={14} className="text-success" /> Job Alignment & Action Checklist
                      </div>
                      <div className="small fw-semibold mb-2" style={{ color: '#065f46' }}>
                        {stepItem.jobFocus}
                      </div>
                      <div className="tw-roadmap-checklist">
                        {stepItem.actionItems.map((task, tIdx) => {
                          const checked = Boolean(completedTasks[`${stepItem.step}-${tIdx}`]);
                          return (
                            <label key={tIdx} className={`tw-roadmap-task ${checked ? 'tw-roadmap-task--checked' : ''}`}>
                              <input
                                type="checkbox"
                                checked={checked}
                                onChange={() => toggleActionTask(stepItem.step, tIdx)}
                              />
                              <span>{task}</span>
                            </label>
                          );
                        })}
                      </div>
                    </div>
                  </div>

                  {/* Quick Jump Actions */}
                  <div className="tw-roadmap-step-actions">
                    {onOpenSection && (
                      <button
                        type="button"
                        className="btn btn-sm btn-outline-success d-inline-flex align-items-center gap-1"
                        onClick={() => onOpenSection('skill-gaps')}
                      >
                        <Target size={14} /> Open Skill Gaps
                      </button>
                    )}
                    {onOpenSection && (
                      <button
                        type="button"
                        className="btn btn-sm btn-outline-success d-inline-flex align-items-center gap-1"
                        onClick={() => onOpenSection('projects')}
                      >
                        <Wrench size={14} /> Build Gap Projects
                      </button>
                    )}
                    {onOpenSection && (
                      <button
                        type="button"
                        className="btn btn-sm btn-success d-inline-flex align-items-center gap-1"
                        onClick={() => onOpenSection('jobs')}
                      >
                        <Briefcase size={14} /> View Recommended Jobs
                      </button>
                    )}
                    {onOpenInterview && (
                      <button
                        type="button"
                        className="btn btn-sm btn-outline-secondary d-inline-flex align-items-center gap-1"
                        onClick={onOpenInterview}
                      >
                        <MessageSquare size={14} /> Practice AI Interview
                      </button>
                    )}
                    {onOpenMultiAts && (
                      <button
                        type="button"
                        className="btn btn-sm btn-outline-secondary"
                        onClick={onOpenMultiAts}
                      >
                        Test in Multi-ATS
                      </button>
                    )}
                  </div>
                </div>
              )}
            </div>
          );
        })}
      </div>
    </div>
  );
}
