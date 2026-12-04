import React, { useEffect, useState } from 'react';
import { Calendar, Eye, Play, RefreshCw } from 'lucide-react';
import interviewApi from './interviewApi';

function formatDate(ts) {
  if (!ts) return '—';
  return new Date(Number(ts) * 1000).toLocaleDateString(undefined, {
    month: 'short',
    day: 'numeric',
    year: 'numeric',
  });
}

export default function InterviewHistory({ user, onResumeSession, onViewReport }) {
  const [sessions, setSessions] = useState([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');

  const loadHistory = async () => {
    if (!user) return;
    setLoading(true);
    setError('');
    try {
      const list = await interviewApi.listHistory();
      setSessions(list);
    } catch (err) {
      setError(interviewApi.formatError(err));
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadHistory();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [user]);

  if (!user) {
    return (
      <div className="iv-card text-center py-4">
        <p className="text-muted mb-0">Sign in to view your past AI interview sessions.</p>
      </div>
    );
  }

  return (
    <div className="iv-card">
      <div className="d-flex justify-content-between align-items-center mb-3 flex-wrap gap-2">
        <div className="iv-section-title mb-0">Past &amp; Active Interview Sessions</div>
        <button
          type="button"
          className="btn btn-sm btn-outline-success d-inline-flex align-items-center gap-1"
          onClick={loadHistory}
          disabled={loading}
        >
          <RefreshCw size={14} /> Refresh
        </button>
      </div>

      {error && <div className="alert alert-danger py-2">{error}</div>}

      {loading && sessions.length === 0 ? (
        <p className="text-muted small mb-0">Loading interview history...</p>
      ) : sessions.length === 0 ? (
        <p className="text-muted small mb-0">
          You have not started any mock interviews yet. Launch your first text interview in the Setup tab.
        </p>
      ) : (
        <div className="table-responsive">
          <table className="table align-middle mb-0">
            <thead>
              <tr className="small text-muted">
                <th>Role &amp; Round</th>
                <th>Difficulty</th>
                <th>Questions</th>
                <th>Avg Score</th>
                <th>Status</th>
                <th>Date</th>
                <th className="text-end">Action</th>
              </tr>
            </thead>
            <tbody>
              {sessions.map((s) => (
                <tr key={s.session_id}>
                  <td>
                    <div className="fw-bold" style={{ color: '#064e3b' }}>{s.target_role}</div>
                    <div className="small text-muted">{s.interview_type} · {s.duration} min</div>
                  </td>
                  <td><span className="iv-chip iv-chip--blue">{s.difficulty}</span></td>
                  <td className="small">{s.answers_submitted_count}/{s.questions_asked_count} answered</td>
                  <td>
                    <strong style={{ color: s.average_score >= 70 ? '#047857' : '#92400e' }}>
                      {s.average_score}%
                    </strong>
                  </td>
                  <td>
                    <span className={`iv-chip ${s.status === 'completed' ? 'iv-chip--green' : 'iv-chip--amber'}`}>
                      {s.status}
                    </span>
                  </td>
                  <td className="small text-muted">
                    <Calendar size={13} className="me-1" />
                    {formatDate(s.created_at)}
                  </td>
                  <td className="text-end">
                    {s.status === 'active' ? (
                      <button
                        type="button"
                        className="btn btn-sm btn-success d-inline-flex align-items-center gap-1"
                        onClick={() => onResumeSession?.(s.session_id)}
                      >
                        <Play size={13} /> Resume
                      </button>
                    ) : (
                      <button
                        type="button"
                        className="btn btn-sm btn-outline-success d-inline-flex align-items-center gap-1"
                        onClick={() => onViewReport?.(s.session_id)}
                      >
                        <Eye size={13} /> View Report
                      </button>
                    )}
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
