import React from 'react';
import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import InterviewDashboard from './InterviewDashboard';
import interviewApi from './interviewApi';

jest.mock('./interviewApi', () => ({
  __esModule: true,
  default: {
    getVoiceWebSocketUrl: jest.fn(() => 'ws://127.0.0.1:8000/api/interview/ws/voice/sess_1'),
    getFirebaseStatus: jest.fn(),
    syncFirebaseData: jest.fn(),
    listResumes: jest.fn(),
    createSession: jest.fn(),
    submitAnswer: jest.fn(),
    nextQuestion: jest.fn(),
    completeSession: jest.fn(),
    getReport: jest.fn(),
    listHistory: jest.fn(),
    getProgress: jest.fn(),
    getSession: jest.fn(),
    formatError: jest.fn((err) => err?.message || 'Error'),
  },
}));

describe('AI InterviewDashboard flow', () => {
  const sampleUser = { name: 'Aarav', email: 'aarav@example.com' };
  const sampleResults = {
    resume_id: 'res_123',
    candidate_name: 'Aarav',
    predicted_role: 'Backend Developer',
    ats_score: 84,
    matched_skills: ['Node.js', 'Express', 'JWT', 'MongoDB'],
    resume_context: {
      resume_id: 'res_123',
      candidate_name: 'Aarav',
      predicted_role: 'Backend Developer',
      ats_score: 84,
      matched_skills: ['Node.js', 'Express', 'JWT', 'MongoDB'],
      projects: ['FinLedger API: REST API with JWT'],
    },
  };

  beforeEach(() => {
    interviewApi.getFirebaseStatus.mockResolvedValue({
      configured: true,
      project_id: 'resume-scanner-ed200',
      firestore_connected: true,
    });
    interviewApi.syncFirebaseData.mockResolvedValue({ synced: true, project_id: 'resume-scanner-ed200' });
    interviewApi.listResumes.mockResolvedValue([sampleResults.resume_context]);
    interviewApi.createSession.mockResolvedValue({
      session: {
        session_id: 'sess_1',
        target_role: 'Backend Developer',
        interview_type: 'Technical Interview',
        difficulty: 'Adaptive',
        current_difficulty: 'Intermediate',
        duration: 30,
        max_questions: 8,
        topics_covered: ['JWT'],
        expires_at: Math.floor(Date.now() / 1000) + 1800,
      },
      current_question: {
        question_id: 'q_1',
        question_number: 1,
        question_text: 'Explain how JWT authentication works in FinLedger API.',
        topic: 'JWT',
        difficulty: 'Intermediate',
        is_followup: false,
        related_resume_evidence: 'FinLedger API + JWT skill',
      },
    });
    interviewApi.submitAnswer.mockResolvedValue({
      session: {
        session_id: 'sess_1',
        target_role: 'Backend Developer',
        interview_type: 'Technical Interview',
        difficulty: 'Adaptive',
        current_difficulty: 'Advanced',
        max_questions: 8,
        topics_covered: ['JWT'],
        expires_at: Math.floor(Date.now() / 1000) + 1800,
      },
      evaluation: {
        overall_score: 88,
        technical_correctness: 90,
        concept_coverage: 85,
        practical_understanding: 88,
        clarity: 85,
        correct_concepts: ['signature verification', 'stateless verification'],
        missing_concepts: ['refresh token rotation'],
        incorrect_statements: [],
        feedback: 'Clear explanation of JWT verification flow.',
        improved_answer: 'Also rotate refresh tokens cleanly.',
        evaluation_source: 'gemini',
      },
      session_completed: false,
      next_question: {
        question_id: 'q_2',
        question_number: 2,
        question_text: 'How would you implement refresh-token rotation securely?',
        topic: 'JWT',
        difficulty: 'Advanced',
        is_followup: true,
        related_resume_evidence: 'Follow-up on JWT',
      },
    });
    interviewApi.completeSession.mockResolvedValue({
      session: {
        session_id: 'sess_1',
        target_role: 'Backend Developer',
        interview_type: 'Technical Interview',
        difficulty: 'Adaptive',
        status: 'completed',
      },
      overall_score: 88,
      dimension_averages: {
        technical_correctness: 90,
        concept_coverage: 85,
        practical_understanding: 88,
        clarity: 85,
      },
      strong_topics: ['JWT'],
      weak_topics: [],
      missed_concepts: ['refresh token rotation'],
      practice_recommendations: ['Review refresh token rotation patterns.'],
      transcript: [
        {
          question_id: 'q_1',
          question_number: 1,
          question_text: 'Explain how JWT authentication works in FinLedger API.',
          topic: 'JWT',
          difficulty: 'Intermediate',
          answer_text: 'Signed header, payload, and signature checked per request.',
          evaluation: { overall_score: 88, feedback: 'Clear explanation of JWT verification flow.' },
        },
      ],
    });
    interviewApi.getProgress.mockResolvedValue({
      total_sessions: 1,
      completed_sessions: 1,
      overall_average_score: 88,
      topic_performance: [{ topic: 'JWT', average_score: 88, attempts: 1 }],
      strengths: ['JWT'],
      recurring_weaknesses: [],
      frequently_missed_concepts: ['refresh token rotation'],
      repeated_mistakes: [],
      practice_recommendations: ['Review refresh token rotation patterns.'],
      improvement_history: [
        { session_id: 'sess_1', target_role: 'Backend Developer', interview_type: 'Technical Interview', score: 88 },
      ],
    });
  });

  test('renders sign-in gate when user is not authenticated', () => {
    const onOpenAuth = jest.fn();
    render(<InterviewDashboard user={null} currentResults={null} onOpenAuth={onOpenAuth} />);
    expect(screen.getByText(/Sign in to Start Your Adaptive AI Interview/i)).toBeInTheDocument();
    fireEvent.click(screen.getByRole('button', { name: /Sign In/i }));
    expect(onOpenAuth).toHaveBeenCalledWith('signin');
  });

  test('runs complete setup -> text interview -> answer evaluation -> adaptive follow-up -> report -> analytics flow', async () => {
    render(<InterviewDashboard user={sampleUser} currentResults={sampleResults} />);

    // Resume reuse banner rendered
    expect(screen.getByText(/Analyzed Resume Ready for Personalized Interview/i)).toBeInTheDocument();

    // Start text interview
    fireEvent.click(screen.getByRole('button', { name: /Start Text Interview/i }));
    expect(await screen.findByText(/Explain how JWT authentication works in FinLedger API/i)).toBeInTheDocument();

    // Submit answer
    const textarea = screen.getByLabelText(/Your Technical Response/i);
    fireEvent.change(textarea, {
      target: { value: 'Signed header, payload, and signature verified statelessly.' },
    });
    fireEvent.click(screen.getByRole('button', { name: /Submit Answer/i }));

    // Rubric evaluation shown
    expect(await screen.findByText(/AI Rubric Evaluation/i)).toBeInTheDocument();
    expect(screen.getByText(/Clear explanation of JWT verification flow/i)).toBeInTheDocument();

    // Advance to adaptive follow-up
    fireEvent.click(screen.getByRole('button', { name: /Next Adaptive Question/i }));
    expect(await screen.findByText(/How would you implement refresh-token rotation securely/i)).toBeInTheDocument();

    // Finish & view report
    fireEvent.click(screen.getByRole('button', { name: /End Interview/i }));
    expect(await screen.findByText(/Interview Complete/i)).toBeInTheDocument();
    expect(screen.getByText(/Question & Evaluation Transcript/i)).toBeInTheDocument();

    // Navigate to Progress Analytics
    fireEvent.click(screen.getByRole('button', { name: /View Progress Analytics/i }));
    expect(await screen.findByText(/Cross-Session Performance Dashboard/i)).toBeInTheDocument();
    await waitFor(() => {
      expect(screen.getByText(/Overall Interview Average/i)).toBeInTheDocument();
    });
  });

  test('allows switching to Voice Q&A Interview mode and starting a voice interview', async () => {
    interviewApi.createSession.mockResolvedValue({
      session: {
        session_id: 'sess_voice_1',
        target_role: 'Backend Developer',
        interview_type: 'Technical Interview',
        difficulty: 'Adaptive',
        current_difficulty: 'Intermediate',
        duration: 30,
        mode: 'voice',
        max_questions: 8,
        topics_covered: ['JWT'],
        expires_at: Math.floor(Date.now() / 1000) + 1800,
      },
      current_question: {
        question_id: 'q_v1',
        question_number: 1,
        question_text: 'Walk me through JWT authentication in your FinLedger API.',
        topic: 'JWT',
        difficulty: 'Intermediate',
        is_followup: false,
      },
    });

    // Stub WebSocket safely in JSDOM
    const origWs = global.WebSocket;
    global.WebSocket = class MockWS {
      constructor() {
        this.readyState = 1;
        setTimeout(() => this.onopen?.(), 0);
      }
      send() {}
      close() {}
    };

    try {
      render(<InterviewDashboard user={sampleUser} currentResults={sampleResults} />);
      fireEvent.click(screen.getByRole('button', { name: /Voice Q&A Interview/i }));
      fireEvent.click(screen.getByRole('button', { name: /Start Voice Interview/i }));

      expect(await screen.findByText(/Walk me through JWT authentication in your FinLedger API/i)).toBeInTheDocument();
      expect(screen.getByRole('button', { name: /Start Microphone/i })).toBeInTheDocument();
      expect(screen.getByText(/Firebase Connected \(resume-scanner-ed200\)/i)).toBeInTheDocument();
    } finally {
      global.WebSocket = origWs;
    }
  });
});
