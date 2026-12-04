import React from 'react';
import {
  AlertTriangle,
  Award,
  BookOpen,
  CheckCircle2,
  PlusCircle,
  TrendingUp,
} from 'lucide-react';

export default function InterviewReport({ report, onStartNew, onViewProgress }) {
  if (!report || !report.session) {
    return null;
  }

  const {
    session,
    overall_score: overallScore = 0,
    dimension_averages: dims = {},
    strong_topics: strongTopics = [],
    weak_topics: weakTopics = [],
    missed_concepts: missedConcepts = [],
    practice_recommendations: recs = [],
    transcript = [],
  } = report;

  const answeredCount = transcript.filter((item) => Boolean(item.answer_text)).length;

  return (
    <div className="d-flex flex-column gap-4">
      {/* Top Score Summary Card */}
      <div className="iv-card">
        <div className="d-flex justify-content-between align-items-center flex-wrap gap-3">
          <div className="d-flex align-items-center gap-3">
            <div className="iv-score-circle">
              <span className="iv-score-circle__val">{overallScore}</span>
              <span className="iv-score-circle__lbl">Overall</span>
            </div>
            <div>
              <div className="iv-chip iv-chip--green mb-1">
                <Award size={13} /> Interview Complete
              </div>
              <h3 className="fw-bold mb-1" style={{ color: '#064e3b' }}>
                {session.target_role} — {session.interview_type}
              </h3>
              <p className="small text-muted mb-0">
                Difficulty: {session.difficulty} · Answered {answeredCount} of {transcript.length} question(s)
              </p>
            </div>
          </div>

          <div className="d-flex gap-2 flex-wrap">
            {onViewProgress && (
              <button type="button" className="btn btn-outline-success d-inline-flex align-items-center gap-1" onClick={onViewProgress}>
                <TrendingUp size={16} /> View Progress Analytics
              </button>
            )}
            {onStartNew && (
              <button type="button" className="btn btn-success d-inline-flex align-items-center gap-1" onClick={onStartNew}>
                <PlusCircle size={16} /> New Interview
              </button>
            )}
          </div>
        </div>

        {/* 4 Rubric Averages */}
        <div className="row g-3 mt-3 pt-3 border-top border-success-subtle">
          {[
            ['Technical Correctness (40%)', dims.technical_correctness || 0],
            ['Concept Coverage (25%)', dims.concept_coverage || 0],
            ['Practical Understanding (20%)', dims.practical_understanding || 0],
            ['Explanation Clarity (15%)', dims.clarity || 0],
          ].map(([label, score]) => (
            <div key={label} className="col-md-3 col-sm-6">
              <div className="iv-stat-tile">
                <div className="iv-stat-tile__val">{score}%</div>
                <div className="iv-stat-tile__lbl">{label}</div>
              </div>
            </div>
          ))}
        </div>
      </div>

      {/* Strengths, Gaps, Practice Plan */}
      <div className="row g-4">
        <div className="col-md-4">
          <div className="iv-card h-100">
            <div className="iv-section-title text-success">
              <CheckCircle2 size={18} /> Strong Topics
            </div>
            {strongTopics.length > 0 ? (
              <div className="d-flex flex-wrap gap-2">
                {strongTopics.map((t) => (
                  <span key={t} className="iv-chip iv-chip--green">{t}</span>
                ))}
              </div>
            ) : (
              <p className="small text-muted mb-0">Score 75%+ in a topic to lock it in as a strong area.</p>
            )}
          </div>
        </div>

        <div className="col-md-4">
          <div className="iv-card h-100">
            <div className="iv-section-title text-warning-emphasis">
              <AlertTriangle size={18} /> Focus Areas &amp; Missed Concepts
            </div>
            {weakTopics.length > 0 && (
              <div className="d-flex flex-wrap gap-1 mb-2">
                {weakTopics.map((t) => (
                  <span key={t} className="iv-chip iv-chip--red">{t}</span>
                ))}
              </div>
            )}
            {missedConcepts.length > 0 ? (
              <div className="d-flex flex-wrap gap-1">
                {missedConcepts.map((c) => (
                  <span key={c} className="iv-chip iv-chip--amber">{c}</span>
                ))}
              </div>
            ) : (
              <p className="small text-muted mb-0">No critical missed concepts flagged.</p>
            )}
          </div>
        </div>

        <div className="col-md-4">
          <div className="iv-card iv-card--mint h-100">
            <div className="iv-section-title">
              <BookOpen size={18} className="text-success" /> Practice Recommendations
            </div>
            <ul className="small mb-0 ps-3">
              {recs.map((r) => (
                <li key={r} className="mb-1" style={{ color: '#065f46' }}>{r}</li>
              ))}
            </ul>
          </div>
        </div>
      </div>

      {/* Transcript Breakdown */}
      <div className="iv-card">
        <div className="iv-section-title">Question &amp; Evaluation Transcript</div>
        {transcript.map((item) => (
          <div key={item.question_id} className="iv-history-item">
            <div className="d-flex justify-content-between align-items-center flex-wrap gap-2 mb-2">
              <div className="d-flex gap-2 align-items-center">
                <span className="iv-chip iv-chip--green">Q{item.question_number}: {item.topic}</span>
                <span className="iv-chip iv-chip--blue">{item.difficulty}</span>
                {item.is_followup && <span className="iv-chip iv-chip--amber">Follow-up</span>}
              </div>
              {item.evaluation ? (
                <strong style={{ color: '#047857' }}>Score: {item.evaluation.overall_score}%</strong>
              ) : (
                <span className="small text-muted">Not answered</span>
              )}
            </div>
            <p className="fw-bold mb-2" style={{ color: '#064e3b' }}>{item.question_text}</p>
            {item.answer_text && (
              <p className="small p-2 rounded bg-white border mb-2">
                <strong>Your Answer:</strong> {item.answer_text}
              </p>
            )}
            {item.evaluation && (
              <div className="small text-muted">
                <strong>Feedback:</strong> {item.evaluation.feedback}
              </div>
            )}
          </div>
        ))}
      </div>
    </div>
  );
}
