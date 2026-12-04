import React, { useEffect, useRef, useState } from 'react';
import {
  AlertTriangle,
  ArrowRight,
  CheckCircle2,
  ChevronDown,
  ChevronUp,
  Clock,
  Flag,
  HelpCircle,
  Send,
  Sparkles,
  XCircle,
} from 'lucide-react';
import interviewApi from './interviewApi';

function formatCountdown(seconds) {
  const safe = Math.max(0, Math.floor(seconds));
  const mins = Math.floor(safe / 60);
  const secs = safe % 60;
  return `${String(mins).padStart(2, '0')}:${String(secs).padStart(2, '0')}`;
}

export default function TextInterview({
  session,
  currentQuestion,
  historyItems = [],
  onAnswerEvaluated,
  onNextQuestionLoaded,
  onSessionCompleted,
}) {
  const [answerText, setAnswerText] = useState('');
  const [latestResult, setLatestResult] = useState(null);
  const [submitting, setSubmitting] = useState(false);
  const [loadingNext, setLoadingNext] = useState(false);
  const [completing, setCompleting] = useState(false);
  const [showHistory, setShowHistory] = useState(false);
  const [error, setError] = useState('');
  const [remainingSec, setRemainingSec] = useState(() => {
    const exp = Number(session?.expires_at || 0);
    if (!exp) return (session?.duration || 30) * 60;
    return Math.max(0, Math.floor(exp - Date.now() / 1000));
  });

  const questionStartRef = useRef(Date.now());

  useEffect(() => {
    questionStartRef.current = Date.now();
    setAnswerText('');
    setLatestResult(null);
    setError('');
  }, [currentQuestion?.question_id]);

  useEffect(() => {
    if (!session?.expires_at) return undefined;
    const tick = () => {
      const left = Math.max(0, Math.floor(Number(session.expires_at) - Date.now() / 1000));
      setRemainingSec(left);
    };
    tick();
    const id = setInterval(tick, 1000);
    return () => clearInterval(id);
  }, [session?.expires_at]);

  if (!session || !currentQuestion) {
    return null;
  }

  const maxQ = Number(session.max_questions || 8);
  const qNum = Number(currentQuestion.question_number || 1);
  const progressPct = Math.min(100, Math.round((qNum / maxQ) * 100));

  const handleSubmitAnswer = async (e) => {
    e.preventDefault();
    setError('');
    if (!answerText.trim()) {
      setError('Please enter your answer before submitting.');
      return;
    }

    const elapsed = Math.max(1, Math.round((Date.now() - questionStartRef.current) / 1000));
    setSubmitting(true);
    try {
      const res = await interviewApi.submitAnswer(session.session_id, {
        question_id: currentQuestion.question_id,
        answer_text: answerText.trim(),
        response_duration_seconds: elapsed,
      });
      setLatestResult(res);
      onAnswerEvaluated?.(res);
    } catch (err) {
      setError(interviewApi.formatError(err));
    } finally {
      setSubmitting(false);
    }
  };

  const handleNextQuestion = async (forceNewTopic = false) => {
    setError('');
    if (!forceNewTopic && latestResult?.next_question) {
      onNextQuestionLoaded?.({
        session: latestResult.session,
        question: latestResult.next_question,
      });
      return;
    }
    if (!forceNewTopic && latestResult?.session_completed) {
      await handleCompleteInterview();
      return;
    }
    setLoadingNext(true);
    try {
      const res = await interviewApi.nextQuestion(session.session_id, forceNewTopic);
      if (res.session_completed && res.report) {
        onSessionCompleted?.(res.report);
      } else {
        onNextQuestionLoaded?.(res);
      }
    } catch (err) {
      setError(interviewApi.formatError(err));
    } finally {
      setLoadingNext(false);
    }
  };

  const handleCompleteInterview = async () => {
    setError('');
    setCompleting(true);
    try {
      const report = await interviewApi.completeSession(session.session_id);
      onSessionCompleted?.(report);
    } catch (err) {
      setError(interviewApi.formatError(err));
    } finally {
      setCompleting(false);
    }
  };

  return (
    <div className="row g-4">
      <div className="col-lg-8">
        {/* Session Status Bar */}
        <div className="iv-card mb-3 py-3">
          <div className="d-flex justify-content-between align-items-center flex-wrap gap-2 mb-2">
            <div>
              <strong style={{ color: '#064e3b' }}>{session.target_role}</strong>
              <span className="text-muted small ms-2">
                {session.interview_type} · {session.difficulty}
              </span>
            </div>
            <div className="d-flex align-items-center gap-2">
              <span className="small fw-semibold" style={{ color: '#047857' }}>
                Question {qNum} of {maxQ}
              </span>
              <span className={`iv-timer ${remainingSec < 180 ? 'iv-timer--low' : ''}`}>
                <Clock size={15} />
                {formatCountdown(remainingSec)}
              </span>
              <button
                type="button"
                className="btn btn-outline-danger btn-sm d-inline-flex align-items-center gap-1"
                onClick={handleCompleteInterview}
                disabled={completing}
              >
                <Flag size={14} />
                {completing ? 'Finishing...' : 'End Interview'}
              </button>
            </div>
          </div>
          <div className="iv-progress-track">
            <div className="iv-progress-fill" style={{ width: `${progressPct}%` }} />
          </div>
        </div>

        {/* Question Panel */}
        <div className="iv-question-box mb-3">
          <div className="d-flex flex-wrap gap-2 align-items-center">
            <span className="iv-chip iv-chip--green">{currentQuestion.topic}</span>
            <span className="iv-chip iv-chip--blue">{currentQuestion.difficulty}</span>
            {currentQuestion.is_followup && (
              <span className="iv-chip iv-chip--amber">Adaptive Follow-Up</span>
            )}
            {currentQuestion.related_resume_evidence && (
              <span className="small text-muted ms-auto">
                Grounded in: {currentQuestion.related_resume_evidence}
              </span>
            )}
          </div>
          <p className="iv-question-text">{currentQuestion.question_text}</p>
        </div>

        {/* Answer Input or Evaluation View */}
        <div className="iv-card">
          {!latestResult?.evaluation ? (
            <form onSubmit={handleSubmitAnswer}>
              <label htmlFor="candidate-answer-input" className="form-label fw-bold" style={{ color: '#064e3b' }}>
                Your Technical Response
              </label>
              <textarea
                id="candidate-answer-input"
                className="form-control mb-3"
                rows={7}
                placeholder="Explain your reasoning clearly, covering core mechanisms, practical project examples, edge cases, and trade-offs..."
                value={answerText}
                onChange={(e) => setAnswerText(e.target.value)}
                disabled={submitting}
              />
              {error && (
                <div className="alert alert-danger py-2 mb-3" role="alert">
                  {error}
                </div>
              )}
              <div className="d-flex justify-content-between align-items-center flex-wrap gap-2">
                <span className="small text-muted">
                  Tip: Mention concrete trade-offs and edge cases for higher Practical Understanding marks.
                </span>
                <button
                  type="submit"
                  className="btn btn-success px-4 d-inline-flex align-items-center gap-2"
                  disabled={submitting}
                >
                  <Send size={16} />
                  {submitting ? 'Evaluating Answer...' : 'Submit Answer'}
                </button>
              </div>
            </form>
          ) : (
            <div>
              <div className="d-flex align-items-center gap-3 flex-wrap mb-4 pb-3 border-bottom border-success-subtle">
                <div className="iv-score-circle">
                  <span className="iv-score-circle__val">{latestResult.evaluation.overall_score}</span>
                  <span className="iv-score-circle__lbl">Score</span>
                </div>
                <div className="flex-grow-1">
                  <h5 className="fw-bold mb-1" style={{ color: '#064e3b' }}>
                    AI Rubric Evaluation
                  </h5>
                  <p className="mb-1 small" style={{ color: '#065f46' }}>
                    {latestResult.evaluation.feedback}
                  </p>
                  <span className="small text-muted">
                    Evaluated by: {latestResult.evaluation.evaluation_source === 'gemini' ? 'Gemini Adaptive Evaluator' : 'Structured Technical Rubric'}
                  </span>
                </div>
              </div>

              {/* 4 Dimension Bars */}
              <div className="row g-3 mb-4">
                {[
                  ['Technical Correctness (40%)', latestResult.evaluation.technical_correctness],
                  ['Concept Coverage (25%)', latestResult.evaluation.concept_coverage],
                  ['Practical Understanding (20%)', latestResult.evaluation.practical_understanding],
                  ['Explanation Clarity (15%)', latestResult.evaluation.clarity],
                ].map(([label, score]) => (
                  <div key={label} className="col-md-6">
                    <div className="iv-dim-row">
                      <div className="iv-dim-label">
                        <span>{label}</span>
                        <span>{score}%</span>
                      </div>
                      <div className="iv-progress-track">
                        <div className="iv-progress-fill" style={{ width: `${score}%` }} />
                      </div>
                    </div>
                  </div>
                ))}
              </div>

              {/* Concepts & Misconceptions */}
              <div className="row g-3 mb-4">
                <div className="col-md-6">
                  <div className="p-3 rounded-3 h-100" style={{ background: '#f0fdf4', border: '1px solid #bbf7d0' }}>
                    <div className="fw-bold small mb-2 d-flex align-items-center gap-1 text-success">
                      <CheckCircle2 size={15} /> Correct Concepts Demonstrated
                    </div>
                    {(latestResult.evaluation.correct_concepts || []).length > 0 ? (
                      <div className="d-flex flex-wrap gap-1">
                        {latestResult.evaluation.correct_concepts.map((c) => (
                          <span key={c} className="iv-chip iv-chip--green">{c}</span>
                        ))}
                      </div>
                    ) : (
                      <span className="small text-muted">None explicitly matched yet.</span>
                    )}
                  </div>
                </div>
                <div className="col-md-6">
                  <div className="p-3 rounded-3 h-100" style={{ background: '#fffbeb', border: '1px solid #fde68a' }}>
                    <div className="fw-bold small mb-2 d-flex align-items-center gap-1 text-warning-emphasis">
                      <AlertTriangle size={15} /> Missing Concepts
                    </div>
                    {(latestResult.evaluation.missing_concepts || []).length > 0 ? (
                      <div className="d-flex flex-wrap gap-1">
                        {latestResult.evaluation.missing_concepts.map((c) => (
                          <span key={c} className="iv-chip iv-chip--amber">{c}</span>
                        ))}
                      </div>
                    ) : (
                      <span className="small text-muted">All key concepts covered!</span>
                    )}
                  </div>
                </div>
              </div>

              {(latestResult.evaluation.incorrect_statements || []).length > 0 && (
                <div className="p-3 rounded-3 mb-3" style={{ background: '#fef2f2', border: '1px solid #fecaca' }}>
                  <div className="fw-bold small mb-1 d-flex align-items-center gap-1 text-danger">
                    <XCircle size={15} /> Technical Misconceptions Caught
                  </div>
                  <ul className="small mb-0 ps-3 text-danger-emphasis">
                    {latestResult.evaluation.incorrect_statements.map((inc) => (
                      <li key={inc}>{inc}</li>
                    ))}
                  </ul>
                </div>
              )}

              {latestResult.evaluation.improved_answer && (
                <div className="p-3 rounded-3 mb-4" style={{ background: '#ecfdf5', border: '1px solid #a7f3d0' }}>
                  <div className="fw-bold small mb-1 d-flex align-items-center gap-1" style={{ color: '#064e3b' }}>
                    <Sparkles size={15} className="text-success" /> Reference High-Scoring Answer Guide
                  </div>
                  <p className="small mb-0" style={{ color: '#065f46' }}>
                    {latestResult.evaluation.improved_answer}
                  </p>
                </div>
              )}

              {error && (
                <div className="alert alert-danger py-2 mb-3" role="alert">
                  {error}
                </div>
              )}

              <div className="d-flex justify-content-between align-items-center flex-wrap gap-2">
                <button
                  type="button"
                  className="btn btn-outline-success"
                  onClick={() => handleNextQuestion(true)}
                  disabled={loadingNext || completing}
                >
                  Switch Topic
                </button>
                <div className="d-flex gap-2">
                  <button
                    type="button"
                    className="btn btn-outline-secondary"
                    onClick={handleCompleteInterview}
                    disabled={loadingNext || completing}
                  >
                    Finish &amp; View Report
                  </button>
                  <button
                    type="button"
                    className="btn btn-success px-4 d-inline-flex align-items-center gap-2"
                    onClick={() => handleNextQuestion(false)}
                    disabled={loadingNext || completing}
                  >
                    {loadingNext ? 'Preparing Next Question...' : 'Next Adaptive Question'}
                    <ArrowRight size={16} />
                  </button>
                </div>
              </div>
            </div>
          )}
        </div>
      </div>

      {/* Right Column: Previous Questions & Topics */}
      <div className="col-lg-4">
        <div className="iv-card iv-card--mint">
          <div className="d-flex justify-content-between align-items-center mb-2">
            <div className="iv-section-title mb-0">
              <HelpCircle size={18} className="text-success" />
              Session Context
            </div>
            <button
              type="button"
              className="btn btn-sm btn-link text-success p-0 text-decoration-none d-inline-flex align-items-center gap-1"
              onClick={() => setShowHistory((v) => !v)}
            >
              History ({historyItems.length})
              {showHistory ? <ChevronUp size={14} /> : <ChevronDown size={14} />}
            </button>
          </div>

          <div className="small mb-3">
            <strong>Current Difficulty:</strong> {session.current_difficulty || currentQuestion.difficulty}
          </div>

          <div className="mb-3">
            <div className="small fw-bold mb-1" style={{ color: '#064e3b' }}>
              Topics Covered
            </div>
            <div className="d-flex flex-wrap gap-1">
              {(session.topics_covered || [currentQuestion.topic]).map((t) => (
                <span key={t} className="iv-chip iv-chip--green">{t}</span>
              ))}
            </div>
          </div>

          {(showHistory || historyItems.length > 0) && (
            <div className="mt-3 pt-3 border-top border-success-subtle">
              <div className="small fw-bold mb-2" style={{ color: '#064e3b' }}>
                Previous Questions ({historyItems.length})
              </div>
              {historyItems.length === 0 ? (
                <p className="small text-muted mb-0">
                  Answered questions and scores will appear here as you progress.
                </p>
              ) : (
                <div style={{ maxHeight: 340, overflowY: 'auto' }}>
                  {historyItems.map((item) => (
                    <div key={item.question.question_id} className="iv-history-item">
                      <div className="d-flex justify-content-between align-items-center mb-1">
                        <span className="iv-chip iv-chip--green">{item.question.topic}</span>
                        {item.evaluation && (
                          <span className="fw-bold small" style={{ color: '#047857' }}>
                            {item.evaluation.overall_score}%
                          </span>
                        )}
                      </div>
                      <div className="small fw-semibold" style={{ color: '#064e3b' }}>
                        Q{item.question.question_number}: {item.question.question_text}
                      </div>
                    </div>
                  ))}
                </div>
              )}
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
