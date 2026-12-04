import React, { useEffect, useState } from 'react';
import {
  ArrowLeft,
  Award,
  BarChart3,
  Database,
  History,
  MessageSquare,
  Mic,
  PlusCircle,
  Sparkles,
} from 'lucide-react';
import './interview.css';
import interviewApi from './interviewApi';
import InterviewSetup from './InterviewSetup';
import TextInterview from './TextInterview';
import VoiceInterview from './VoiceInterview';
import InterviewReport from './InterviewReport';
import InterviewHistory from './InterviewHistory';
import InterviewProgress from './InterviewProgress';

export default function InterviewDashboard({
  user,
  currentResults,
  onOpenAuth,
  onGoHome,
  onGoAnalyze,
}) {
  const [activeTab, setActiveTab] = useState('setup'); // setup | active | report | history | progress
  const [session, setSession] = useState(null);
  const [currentQuestion, setCurrentQuestion] = useState(null);
  const [qaHistory, setQaHistory] = useState([]);
  const [report, setReport] = useState(null);
  const [bannerError, setBannerError] = useState('');
  const [fbStatus, setFbStatus] = useState(null);
  const [syncMessage, setSyncMessage] = useState('');

  useEffect(() => {
    let mounted = true;
    interviewApi.getFirebaseStatus?.()
      .then((st) => {
        if (mounted) setFbStatus(st);
      })
      .catch(() => {});
    return () => {
      mounted = false;
    };
  }, []);

  const handleSyncFirebase = async () => {
    setSyncMessage('');
    try {
      const res = await interviewApi.syncFirebaseData();
      setSyncMessage(
        res.synced
          ? `Synced to Firebase (${res.project_id})`
          : res.message || 'Firebase credentials missing.'
      );
    } catch (err) {
      setSyncMessage(interviewApi.formatError(err));
    }
  };

  const handleSessionStarted = (data) => {
    setBannerError('');
    setSession(data.session);
    setCurrentQuestion(data.current_question);
    setQaHistory([]);
    setReport(null);
    setActiveTab('active');
  };

  const handleAnswerEvaluated = (res) => {
    setSession(res.session);
    if (currentQuestion && res.evaluation) {
      setQaHistory((prev) => {
        if (prev.some((x) => x.question.question_id === currentQuestion.question_id)) {
          return prev;
        }
        return [...prev, { question: currentQuestion, evaluation: res.evaluation }];
      });
    }
  };

  const handleNextQuestionLoaded = (res) => {
    if (res.session) setSession(res.session);
    if (res.question) setCurrentQuestion(res.question);
  };

  const handleSessionCompleted = (completedReport) => {
    setReport(completedReport);
    setSession(completedReport.session || session);
    setCurrentQuestion(null);
    setActiveTab('report');
  };

  const handleResumeSession = async (sessionId) => {
    setBannerError('');
    try {
      const detail = await interviewApi.getSession(sessionId);
      setSession(detail.session);
      const answeredIds = new Set((detail.answers || []).map((a) => a.question_id));
      const evalByQ = {};
      (detail.evaluations || []).forEach((ev) => {
        evalByQ[ev.question_id] = ev;
      });
      const doneItems = (detail.questions || [])
        .filter((q) => answeredIds.has(q.question_id))
        .map((q) => ({ question: q, evaluation: evalByQ[q.question_id] || null }));
      setQaHistory(doneItems);

      if (detail.pending_question) {
        setCurrentQuestion(detail.pending_question);
        setActiveTab('active');
      } else if (detail.session?.status === 'active') {
        const nxt = await interviewApi.nextQuestion(sessionId, false);
        if (nxt.session_completed && nxt.report) {
          handleSessionCompleted(nxt.report);
        } else {
          setSession(nxt.session);
          setCurrentQuestion(nxt.question);
          setActiveTab('active');
        }
      } else {
        const rep = await interviewApi.getReport(sessionId);
        handleSessionCompleted(rep);
      }
    } catch (err) {
      setBannerError(interviewApi.formatError(err));
    }
  };

  const handleViewReport = async (sessionId) => {
    setBannerError('');
    try {
      const rep = await interviewApi.getReport(sessionId);
      setReport(rep);
      setActiveTab('report');
    } catch (err) {
      setBannerError(interviewApi.formatError(err));
    }
  };

  return (
    <section className="iv-page">
      <div className="container">
        <div className="iv-header">
          <div className="d-flex justify-content-between align-items-start flex-wrap gap-2">
            <div>
              <div className="iv-header__eyebrow">
                <Sparkles size={13} /> Adaptive AI Technical Interviewer
              </div>
              <h1 className="iv-header__title">AI Interview Preparation &amp; Assessment</h1>
              <p className="iv-header__sub">
                Personalized text &amp; live voice interviews powered by your analyzed resume and adaptive difficulty evaluation.
              </p>
              {fbStatus && (
                <div className="d-flex align-items-center flex-wrap gap-2 mt-2">
                  <span className={`iv-chip ${fbStatus.firestore_connected ? 'iv-chip--green' : 'iv-chip--amber'}`}>
                    <Database size={12} />
                    {fbStatus.firestore_connected
                      ? `Firebase Connected (${fbStatus.project_id})`
                      : `Local JSON Storage (${fbStatus.project_id || 'resume-scanner-ed200'} awaiting serviceAccountKey.json)`}
                  </span>
                  {user && fbStatus.firestore_connected && (
                    <button
                      type="button"
                      className="btn btn-sm btn-outline-success py-0 px-2"
                      onClick={handleSyncFirebase}
                    >
                      Sync Data
                    </button>
                  )}
                  {syncMessage && <span className="small text-muted">{syncMessage}</span>}
                </div>
              )}
            </div>
            {onGoHome && (
              <button
                type="button"
                className="btn btn-sm btn-outline-success d-inline-flex align-items-center gap-1 bg-white"
                onClick={onGoHome}
              >
                <ArrowLeft size={14} /> Back to Resume Analyzer
              </button>
            )}
          </div>

          <div className="iv-tabs" role="tablist" aria-label="AI Interview navigation">
            <button
              type="button"
              role="tab"
              aria-selected={activeTab === 'setup'}
              className={`iv-tab ${activeTab === 'setup' ? 'iv-tab--active' : ''}`}
              onClick={() => setActiveTab('setup')}
            >
              <PlusCircle size={15} /> Setup Interview
            </button>
            <button
              type="button"
              role="tab"
              aria-selected={activeTab === 'active'}
              className={`iv-tab ${activeTab === 'active' ? 'iv-tab--active' : ''}`}
              disabled={!currentQuestion}
              onClick={() => setActiveTab('active')}
            >
              {session?.mode === 'voice' ? <Mic size={15} /> : <MessageSquare size={15} />}
              {session?.mode === 'voice' ? 'Active Voice Interview' : 'Active Text Interview'}
            </button>
            <button
              type="button"
              role="tab"
              aria-selected={activeTab === 'report'}
              className={`iv-tab ${activeTab === 'report' ? 'iv-tab--active' : ''}`}
              disabled={!report}
              onClick={() => setActiveTab('report')}
            >
              <Award size={15} /> Session Report
            </button>
            <button
              type="button"
              role="tab"
              aria-selected={activeTab === 'history'}
              className={`iv-tab ${activeTab === 'history' ? 'iv-tab--active' : ''}`}
              onClick={() => setActiveTab('history')}
            >
              <History size={15} /> Interview History
            </button>
            <button
              type="button"
              role="tab"
              aria-selected={activeTab === 'progress'}
              className={`iv-tab ${activeTab === 'progress' ? 'iv-tab--active' : ''}`}
              onClick={() => setActiveTab('progress')}
            >
              <BarChart3 size={15} /> Performance Analytics
            </button>
          </div>
        </div>

        {bannerError && (
          <div className="alert alert-danger mb-3" role="alert">
            {bannerError}
          </div>
        )}

        {activeTab === 'setup' && (
          <InterviewSetup
            user={user}
            currentResults={currentResults}
            onOpenAuth={onOpenAuth}
            onGoAnalyze={onGoAnalyze}
            onSessionStarted={handleSessionStarted}
          />
        )}

        {activeTab === 'active' && session?.mode === 'voice' && (
          <VoiceInterview
            session={session}
            currentQuestion={currentQuestion}
            historyItems={qaHistory}
            onAnswerEvaluated={handleAnswerEvaluated}
            onNextQuestionLoaded={handleNextQuestionLoaded}
            onSessionCompleted={handleSessionCompleted}
          />
        )}

        {activeTab === 'active' && session?.mode !== 'voice' && (
          <TextInterview
            session={session}
            currentQuestion={currentQuestion}
            historyItems={qaHistory}
            onAnswerEvaluated={handleAnswerEvaluated}
            onNextQuestionLoaded={handleNextQuestionLoaded}
            onSessionCompleted={handleSessionCompleted}
          />
        )}

        {activeTab === 'report' && (
          <InterviewReport
            report={report}
            onStartNew={() => setActiveTab('setup')}
            onViewProgress={() => setActiveTab('progress')}
          />
        )}

        {activeTab === 'history' && (
          <InterviewHistory
            user={user}
            onResumeSession={handleResumeSession}
            onViewReport={handleViewReport}
          />
        )}

        {activeTab === 'progress' && (
          <InterviewProgress
            user={user}
            onStartNew={() => setActiveTab('setup')}
          />
        )}
      </div>
    </section>
  );
}
