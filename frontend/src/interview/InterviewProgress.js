import React, { useEffect, useState } from 'react';
import {
  AlertTriangle,
  Award,
  BarChart3,
  BookOpen,
  CheckCircle2,
  RefreshCw,
  TrendingUp,
} from 'lucide-react';
import interviewApi from './interviewApi';

export default function InterviewProgress({ user, onStartNew }) {
  const [progress, setProgress] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');

  const loadProgress = async () => {
    if (!user) return;
    setLoading(true);
    setError('');
    try {
      const data = await interviewApi.getProgress();
      setProgress(data);
    } catch (err) {
      setError(interviewApi.formatError(err));
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadProgress();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [user]);

  if (!user) {
    return (
      <div className="iv-card text-center py-4">
        <p className="text-muted mb-0">Sign in to view your interview readiness progress.</p>
      </div>
    );
  }

  if (loading && !progress) {
    return <div className="iv-card">Loading performance analytics...</div>;
  }

  if (error) {
    return <div className="alert alert-danger">{error}</div>;
  }

  const totalSessions = progress?.total_sessions || 0;
  const completedSessions = progress?.completed_sessions || 0;
  const avgScore = progress?.overall_average_score || 0;
  const topics = progress?.topic_performance || [];
  const strengths = progress?.strengths || [];
  const weaknesses = progress?.recurring_weaknesses || [];
  const missed = progress?.frequently_missed_concepts || [];
  const mistakes = progress?.repeated_mistakes || [];
  const recs = progress?.practice_recommendations || [];
  const history = progress?.improvement_history || [];

  return (
    <div className="d-flex flex-column gap-4">
      <div className="iv-card">
        <div className="d-flex justify-content-between align-items-center mb-3 flex-wrap gap-2">
          <div className="iv-section-title mb-0">
            <TrendingUp size={18} className="text-success" />
            Cross-Session Performance Dashboard
          </div>
          <button
            type="button"
            className="btn btn-sm btn-outline-success d-inline-flex align-items-center gap-1"
            onClick={loadProgress}
            disabled={loading}
          >
            <RefreshCw size={14} /> Refresh
          </button>
        </div>

        <div className="row g-3">
          <div className="col-md-4">
            <div className="iv-stat-tile">
              <div className="iv-stat-tile__val">{avgScore}%</div>
              <div className="iv-stat-tile__lbl">Overall Interview Average</div>
            </div>
          </div>
          <div className="col-md-4">
            <div className="iv-stat-tile">
              <div className="iv-stat-tile__val">{completedSessions}</div>
              <div className="iv-stat-tile__lbl">Completed Sessions ({totalSessions} total)</div>
            </div>
          </div>
          <div className="col-md-4">
            <div className="iv-stat-tile">
              <div className="iv-stat-tile__val">{topics.length}</div>
              <div className="iv-stat-tile__lbl">Technical Categories Evaluated</div>
            </div>
          </div>
        </div>
      </div>

      {totalSessions === 0 ? (
        <div className="iv-card iv-card--mint text-center py-4">
          <Award size={28} className="text-success mb-2" />
          <h5 className="fw-bold" style={{ color: '#064e3b' }}>No Interview Evaluations Yet</h5>
          <p className="small text-muted mb-3">
            Complete at least one text interview question to unlock topic mastery tracking and adaptive practice recommendations.
          </p>
          {onStartNew && (
            <button type="button" className="btn btn-success" onClick={onStartNew}>
              Start First Interview
            </button>
          )}
        </div>
      ) : (
        <>
          <div className="row g-4">
            {/* Topic Performance Bars */}
            <div className="col-lg-7">
              <div className="iv-card h-100">
                <div className="iv-section-title">
                  <BarChart3 size={18} className="text-success" />
                  Topic Performance Breakdown
                </div>
                {topics.length === 0 ? (
                  <p className="small text-muted mb-0">Answer questions in a session to populate topic scores.</p>
                ) : (
                  topics.map((tp) => (
                    <div key={tp.topic} className="iv-dim-row">
                      <div className="iv-dim-label">
                        <span>{tp.topic} <span className="text-muted fw-normal">({tp.attempts} Qs)</span></span>
                        <span>{tp.average_score}%</span>
                      </div>
                      <div className="iv-progress-track">
                        <div className="iv-progress-fill" style={{ width: `${tp.average_score}%` }} />
                      </div>
                    </div>
                  ))
                )}
              </div>
            </div>

            {/* Strengths, Weaknesses & Missed Concepts */}
            <div className="col-lg-5">
              <div className="iv-card h-100 d-flex flex-column gap-3">
                <div>
                  <div className="fw-bold small mb-2 d-flex align-items-center gap-1 text-success">
                    <CheckCircle2 size={15} /> Demonstrated Strengths
                  </div>
                  {strengths.length > 0 ? (
                    <div className="d-flex flex-wrap gap-1">
                      {strengths.map((s) => (
                        <span key={s} className="iv-chip iv-chip--green">{s}</span>
                      ))}
                    </div>
                  ) : (
                    <span className="small text-muted">Keep practicing to reach 75%+ mastery.</span>
                  )}
                </div>

                <div>
                  <div className="fw-bold small mb-2 d-flex align-items-center gap-1 text-warning-emphasis">
                    <AlertTriangle size={15} /> Recurring Weaknesses &amp; Missed Concepts
                  </div>
                  <div className="d-flex flex-wrap gap-1">
                    {weaknesses.map((w) => (
                      <span key={w} className="iv-chip iv-chip--red">{w}</span>
                    ))}
                    {missed.map((m) => (
                      <span key={m} className="iv-chip iv-chip--amber">{m}</span>
                    ))}
                    {weaknesses.length === 0 && missed.length === 0 && (
                      <span className="small text-muted">No recurring weak areas detected.</span>
                    )}
                  </div>
                </div>

                {mistakes.length > 0 && (
                  <div>
                    <div className="fw-bold small mb-1 text-danger">Repeated Technical Misconceptions</div>
                    <ul className="small mb-0 ps-3 text-danger-emphasis">
                      {mistakes.map((errItem) => (
                        <li key={errItem}>{errItem}</li>
                      ))}
                    </ul>
                  </div>
                )}
              </div>
            </div>
          </div>

          {/* Score Progression & Practice Plan */}
          <div className="row g-4">
            <div className="col-lg-6">
              <div className="iv-card h-100">
                <div className="iv-section-title">Session Score Progression</div>
                {history.length === 0 ? (
                  <p className="small text-muted mb-0">No evaluated sessions yet.</p>
                ) : (
                  history.map((h, idx) => (
                    <div key={h.session_id} className="iv-dim-row">
                      <div className="iv-dim-label">
                        <span>#{idx + 1} · {h.target_role} ({h.interview_type})</span>
                        <span>{h.score}%</span>
                      </div>
                      <div className="iv-progress-track">
                        <div className="iv-progress-fill" style={{ width: `${h.score}%` }} />
                      </div>
                    </div>
                  ))
                )}
              </div>
            </div>
            <div className="col-lg-6">
              <div className="iv-card iv-card--mint h-100">
                <div className="iv-section-title">
                  <BookOpen size={18} className="text-success" />
                  Targeted Practice Recommendations
                </div>
                {recs.length > 0 ? (
                  <ul className="small mb-0 ps-3">
                    {recs.map((rec) => (
                      <li key={rec} className="mb-2" style={{ color: '#065f46' }}>{rec}</li>
                    ))}
                  </ul>
                ) : (
                  <p className="small text-muted mb-0">Recommendations update automatically after each evaluated answer.</p>
                )}
              </div>
            </div>
          </div>
        </>
      )}
    </div>
  );
}
