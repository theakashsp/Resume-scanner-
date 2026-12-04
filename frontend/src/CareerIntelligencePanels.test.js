import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import {
  CareerPathSimulatorPanel,
  ExplainableAiPanel,
  HiringTrendForecastPanel,
  ProjectImprovementAdvisorPanel,
  ReadinessAndInterviewPanel,
  ResumeVersionManagerPanel,
  SkillGapImpactPanel,
} from './CareerIntelligencePanels';
import { apiService } from './api/client';

jest.mock('./api/client', () => {
  const actual = jest.requireActual('./api/client');
  return {
    ...actual,
    apiService: {
      ...actual.apiService,
      listResumeVersions: jest.fn(),
      saveResumeVersion: jest.fn(),
      deleteResumeVersion: jest.fn(),
    },
  };
});

describe('Career Intelligence 8-Feature Panels', () => {
  beforeEach(() => {
    jest.clearAllMocks();
    localStorage.clear();
  });

  test('renders ExplainableAiPanel, ReadinessAndInterviewPanel, and SkillGapImpactPanel', () => {
    render(
      <>
        <ExplainableAiPanel
          recommendations={[
            {
              role: 'Backend Developer',
              confidence_score: 86,
              why_recommended: ['Matches Python and FastAPI skills.'],
              score_drivers: {
                skill_overlap_weight: '45%',
                domain_alignment_weight: '30%',
                experience_and_structure_weight: '25%',
              },
            },
          ]}
        />
        <ReadinessAndInterviewPanel
          readiness={{
            readiness_score: 84,
            status: 'Ready to Apply',
            next_action: 'Start applying to targeted openings.',
            checklist: [{ label: 'Core ATS Sections', passed: true, detail: '6/6 sections detected.' }],
          }}
          interviewInsights={{
            competitiveness_score: 80,
            tier: 'Highly Competitive',
            factors: [{ factor: 'ATS Screening Alignment', impact: 'Positive', detail: '82/100' }],
            disclaimer: 'Not a guaranteed interview or selection probability.',
          }}
        />
        <SkillGapImpactPanel
          impact={{
            total_unlockable_roles: 3,
            max_projected_score: 91,
            items: [
              {
                skill: 'Kubernetes',
                estimated_score_boost: 7,
                impact_tier: 'High Impact',
                unlocked_roles: ['Site Reliability Engineer'],
                reason: 'Unlocks cloud infra roles.',
              },
            ],
          }}
        />
      </>,
    );

    expect(screen.getByText('Explainable AI Recommendations')).toBeInTheDocument();
    expect(screen.getByText('Application Readiness Score')).toBeInTheDocument();
    expect(screen.getByText('Interview Probability Insights')).toBeInTheDocument();
    expect(screen.getByText(/Not a guaranteed interview/i)).toBeInTheDocument();
    expect(screen.getByText('Skill Gap Impact Predictor')).toBeInTheDocument();
    expect(screen.getByText('Site Reliability Engineer')).toBeInTheDocument();
  });

  test('renders CareerPathSimulatorPanel, ProjectImprovementAdvisorPanel, and HiringTrendForecastPanel', () => {
    render(
      <>
        <CareerPathSimulatorPanel
          simulator={{
            best_fit_path: 'Backend Engineering',
            paths: [
              {
                path_id: 'backend',
                path_name: 'Backend Engineering',
                fit_score: 88,
                readiness_level: 'Ready Now',
                estimated_upskill_weeks: 2,
                salary_band_india: '₹8 – ₹26 LPA',
                focus: 'APIs and databases.',
                matched_skills: ['Python', 'FastAPI'],
                missing_skills: ['Kubernetes'],
              },
            ],
          }}
        />
        <ProjectImprovementAdvisorPanel
          projects={[
            {
              title: 'Backend Capstone: Kubernetes Production System',
              target_role: 'Backend Developer',
              target_skills: ['Kubernetes'],
              real_job_alignment: 'Backend Engineer (Razorpay)',
              why_it_helps: 'Covers container orchestration.',
              deliverables: ['Deploy service with Helm'],
              estimated_ats_boost: 7,
            },
          ]}
        />
        <HiringTrendForecastPanel
          forecast={{
            domain: 'Information Technology',
            forecast_summary: 'Cloud-native and AI skills are surging.',
            emerging_skills: [
              {
                skill: 'GenAI / LLM Integration',
                momentum_pct: 94,
                demand_level: 'Surging',
                candidate_has: false,
                note: 'Rapid adoption.',
              },
            ],
          }}
        />
      </>,
    );

    expect(screen.getByText('Career Path Simulator')).toBeInTheDocument();
    expect(screen.getByText('Backend Engineering')).toBeInTheDocument();
    expect(screen.getByText('Project Improvement Advisor')).toBeInTheDocument();
    expect(screen.getByText('Hiring Trend Forecast')).toBeInTheDocument();
    expect(screen.getByText('GenAI / LLM Integration')).toBeInTheDocument();
  });

  test('ResumeVersionManagerPanel saves and displays a role-specific version', async () => {
    apiService.listResumeVersions.mockResolvedValueOnce({ versions: [] });
    apiService.saveResumeVersion.mockResolvedValueOnce({
      version: {
        id: 'ver-1',
        version_name: 'Backend Python v1',
        target_role: 'Backend Developer',
        ats_score: 85,
        readiness_score: 88,
        matched_skills: ['Python', 'FastAPI'],
        notes: 'API focused',
      },
    });

    render(
      <ResumeVersionManagerPanel
        currentResults={{
          predicted_role: 'Backend Developer',
          detected_domain: 'Information Technology',
          ats_score: 85,
          matched_skills: ['Python', 'FastAPI'],
          missing_skills: ['Kubernetes'],
        }}
        readinessScore={88}
      />,
    );

    fireEvent.change(screen.getByPlaceholderText(/Version label/i), {
      target: { value: 'Backend Python v1' },
    });
    fireEvent.click(screen.getByRole('button', { name: /Save Snapshot/i }));

    await waitFor(() => {
      expect(apiService.saveResumeVersion).toHaveBeenCalledTimes(1);
    });
    expect(await screen.findByText('Backend Python v1')).toBeInTheDocument();
  });
});
