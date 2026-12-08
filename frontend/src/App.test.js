import { render, screen, fireEvent, waitFor, within } from '@testing-library/react';
import App from './App';
import { apiService } from './api/client';

jest.mock('./api/client', () => {
  const actual = jest.requireActual('./api/client');
  return {
    ...actual,
    apiService: {
      ...actual.apiService,
      getPlatformStats: jest.fn(),
      getFeatures: jest.fn(),
      getAppliedJobs: jest.fn(),
      getCurrentUser: jest.fn(),
      logout: jest.fn(),
      listResumeVersions: jest.fn(),
      analyzeCareerIntelligence: jest.fn(),
    },
  };
});

beforeEach(() => {
  localStorage.clear();
  jest.clearAllMocks();
  apiService.getPlatformStats.mockResolvedValue({ total_analyses: 12 });
  apiService.getFeatures.mockResolvedValue({ features: [] });
  apiService.getAppliedJobs.mockResolvedValue({ applied_keys: [] });
  apiService.getCurrentUser.mockResolvedValue({ user: { name: 'Alice', email: 'alice@example.com' } });
  apiService.logout.mockResolvedValue({ ok: true });
  apiService.listResumeVersions.mockResolvedValue({ versions: [] });
});

test('renders Resume Analyzer branding', () => {
  render(<App />);
  expect(screen.getAllByText(/Resume/i).length).toBeGreaterThan(0);
  expect(screen.getAllByText(/Analyzer/i).length).toBeGreaterThan(0);
});

test('clicking a sidebar option shows only that section', async () => {
  window.HTMLElement.prototype.scrollIntoView = jest.fn();
  apiService.analyzeCareerIntelligence.mockResolvedValueOnce({
    ats_score: 82,
    predicted_role: 'Backend Developer',
    recommended_roles: ['Backend Developer', 'Full Stack Developer'],
    matched_skills: ['Python', 'FastAPI', 'PostgreSQL'],
    missing_skills: ['Kubernetes', 'Terraform'],
    detected_domain: 'Information Technology',
    learning_roadmap: ['Learn Kubernetes basics'],
    career_suggestions: 'Focus on container orchestration.',
    jobs_by_role: {},
    jobs_count: 0,
    candidate_metadata: { candidate_name: 'Aarav Sharma', candidate_email: 'aarav@example.com' },
    career_intelligence: {
      explainable_recommendations: [
        {
          role: 'Backend Developer',
          confidence_score: 85,
          why_recommended: ['Matches Python and FastAPI.'],
        },
      ],
      application_readiness: {
        readiness_score: 84,
        status: 'Ready to Apply',
        next_action: 'Start applying.',
        checklist: [],
      },
      interview_insights: {
        competitiveness_score: 80,
        tier: 'Highly Competitive',
        factors: [],
        disclaimer: 'Not a guaranteed selection probability.',
      },
      skill_gap_impact: { total_unlockable_roles: 2, max_projected_score: 90, items: [] },
      project_advisor: [
        {
          title: 'Backend Capstone: Kubernetes Production System',
          target_role: 'Backend Developer',
          target_skills: ['Kubernetes'],
          real_job_alignment: 'Backend Engineer',
          why_it_helps: 'Covers orchestration.',
          deliverables: ['Deploy Helm chart'],
          estimated_ats_boost: 7,
        },
      ],
      career_path_simulator: { best_fit_path: 'Backend Engineering', paths: [] },
      hiring_trend_forecast: { domain: 'Information Technology', emerging_skills: [] },
    },
  });

  render(<App />);

  fireEvent.click(screen.getByRole('button', { name: /Try Sample Resume/i }));

  await waitFor(() => {
    expect(screen.getByText('Explainable AI Recommendations')).toBeInTheDocument();
  });

  // Switch to Projects: only Projects content should show, not Job Matches or Explainable AI
  fireEvent.click(screen.getByRole('button', { name: /Projects/i }));
  expect(screen.getByText('Project Improvement Advisor')).toBeInTheDocument();
  expect(screen.queryByText('Explainable AI Recommendations')).not.toBeInTheDocument();
  expect(screen.queryByText(/Personalized Job Matches/i)).not.toBeInTheDocument();

  // Switch to Skill Gaps: only Skill Gaps content should show
  fireEvent.click(screen.getByRole('button', { name: /Skill Gaps/i }));
  expect(screen.getByRole('img', { name: /Skill gap radar chart/i })).toBeInTheDocument();
  expect(screen.queryByText('Project Improvement Advisor')).not.toBeInTheDocument();

  // Switch to Recommended Jobs via sidebar: only Job Matches should show
  fireEvent.click(screen.getByRole('button', { name: /Recommended Jobs/i }));
  expect(screen.getByText(/Personalized Job Matches — For Your Profile/i)).toBeInTheDocument();
  expect(screen.queryByRole('img', { name: /Skill gap radar chart/i })).not.toBeInTheDocument();

  // Switch to Services from navbar: only Services should show
  fireEvent.click(screen.getAllByRole('link', { name: /Services/i })[0]);
  expect(screen.getByText(/Professional Career Solutions/i)).toBeInTheDocument();
  expect(screen.queryByText(/Personalized Job Matches/i)).not.toBeInTheDocument();

  // Switch to AI Interview from navbar: only AI Interview should show
  fireEvent.click(screen.getAllByRole('link', { name: /AI Interview/i })[0]);
  expect(screen.getByText(/AI Interview Preparation/i)).toBeInTheDocument();
  expect(screen.queryByText(/Professional Career Solutions/i)).not.toBeInTheDocument();
});

test('opens mobile navigation drawer and navigates cleanly', () => {
  render(<App />);

  const toggleBtn = screen.getByRole('button', { name: /Toggle navigation menu/i });
  expect(toggleBtn).toHaveAttribute('aria-expanded', 'false');

  fireEvent.click(toggleBtn);
  expect(toggleBtn).toHaveAttribute('aria-expanded', 'true');

  const mobileDrawer = screen.getByRole('region', { name: /Mobile navigation/i });
  fireEvent.click(within(mobileDrawer).getByRole('link', { name: /Multi-ATS Simulator/i }));

  expect(toggleBtn).toHaveAttribute('aria-expanded', 'false');
  expect(screen.queryByRole('region', { name: /Mobile navigation/i })).not.toBeInTheDocument();
});

test('roadmap step 1, 2, 3 buttons expand with missing areas, jobs roadmap, and progress tracking', async () => {
  window.HTMLElement.prototype.scrollIntoView = jest.fn();
  apiService.analyzeCareerIntelligence.mockResolvedValueOnce({
    ats_score: 76,
    predicted_role: 'Data Analyst',
    recommended_roles: ['Data Analyst', 'Business Intelligence Analyst', 'Python Developer'],
    matched_skills: ['Python', 'SQL'],
    missing_skills: ['Docker', 'TypeScript', 'C++'],
    detected_domain: 'Information Technology',
    learning_roadmap: [
      { step: 1, title: 'Step 1', focus: 'Step 1', project_idea: 'Step 1' },
      { step: 2, title: 'Step 2', focus: 'Step 2', project_idea: 'Step 2' },
      { step: 3, title: 'Step 3', focus: 'Step 3', project_idea: 'Step 3' },
    ],
    scoring_breakdown: {
      overall_ats_score: 76,
      general_quality_score: 68,
      skill_coverage_score: 64,
      practical_evidence_score: 60,
    },
    jobs_by_role: {
      'Data Analyst': [{ title: 'Junior Data Analyst', company: 'Acme Corp' }],
    },
    jobs_count: 1,
    candidate_metadata: { candidate_name: 'Aarav Sharma', candidate_email: 'aarav@example.com' },
    career_intelligence: {
      explainable_recommendations: [],
      application_readiness: { readiness_score: 72, status: 'Almost Ready', next_action: 'Close gaps', checklist: [] },
      interview_insights: { competitiveness_score: 70, tier: 'Moderate', factors: [], disclaimer: 'Info' },
      skill_gap_impact: { total_unlockable_roles: 2, max_projected_score: 88, items: [] },
      project_advisor: [],
      career_path_simulator: { best_fit_path: 'Data Analytics', paths: [] },
      hiring_trend_forecast: { domain: 'Information Technology', emerging_skills: [] },
    },
  });

  render(<App />);
  fireEvent.click(screen.getByRole('button', { name: /Try Sample Resume/i }));

  await waitFor(() => {
    expect(screen.getByRole('button', { name: /Roadmap/i })).toBeInTheDocument();
  });

  fireEvent.click(screen.getByRole('button', { name: /Roadmap/i }));

  // Step 1 should be expanded with real missing areas & job roadmap (not bare "Step 1")
  expect(screen.getByText('Step-by-Step Career Roadmap')).toBeInTheDocument();
  expect(screen.getByText('Resume Gaps Fixed in Step 1')).toBeInTheDocument();
  expect(screen.getByText(/Missing Areas in Your Resume/i)).toBeInTheDocument();

  // Clicking Step 2 switches expanded content to Step 2
  fireEvent.click(screen.getByRole('button', { name: /Build Portfolio Proof/i }));
  expect(screen.getByText('Resume Gaps Fixed in Step 2')).toBeInTheDocument();
  expect(screen.queryByText('Resume Gaps Fixed in Step 1')).not.toBeInTheDocument();

  // Clicking Step 3 switches expanded content to Step 3 and marks completion
  fireEvent.click(screen.getByRole('button', { name: /Target Jobs, Apply/i }));
  expect(screen.getByText('Resume Gaps Fixed in Step 3')).toBeInTheDocument();

  fireEvent.click(screen.getByRole('button', { name: /Mark Step 1 complete/i }));
  expect(screen.getByText('1/3 Steps')).toBeInTheDocument();

  // Quick-jump action button navigates to Recommended Jobs view
  fireEvent.click(screen.getByRole('button', { name: /View Recommended Jobs/i }));
  expect(screen.getByText(/Personalized Job Matches — For Your Profile/i)).toBeInTheDocument();
});

test('applied jobs count stays hidden when signed out and shows only signed-in account count', async () => {
  // Seed legacy unscoped localStorage from previous visitor/session
  localStorage.setItem(
    'ra_applied_jobs',
    JSON.stringify([
      { job_key: 'acme::dev1', company_name: 'Acme', job_title: 'Dev 1' },
      { job_key: 'acme::dev2', company_name: 'Acme', job_title: 'Dev 2' },
      { job_key: 'acme::dev3', company_name: 'Acme', job_title: 'Dev 3' },
      { job_key: 'acme::dev4', company_name: 'Acme', job_title: 'Dev 4' },
    ]),
  );

  // 1. Not signed in: count badge must NOT render and backend shouldn't be queried for an anonymous user
  const { unmount } = render(<App />);
  const guestAppliedBtn = screen.getByRole('button', { name: /Applied Jobs/i });
  expect(guestAppliedBtn).not.toHaveTextContent('4');
  expect(apiService.getAppliedJobs).not.toHaveBeenCalled();
  unmount();

  // 2. Signed in as Alice: displays ONLY Alice's count (2), ignoring legacy unscoped localStorage (4)
  localStorage.setItem(
    'ra_auth',
    JSON.stringify({ token: 'tok-alice', user: { name: 'Alice', email: 'alice@example.com' } }),
  );
  apiService.getAppliedJobs.mockResolvedValue({
    applied_keys: ['stripe::backend', 'razorpay::sde'],
  });

  render(<App />);
  await waitFor(() => {
    expect(screen.getByRole('button', { name: /Applied Jobs/i })).toHaveTextContent('2');
  });
  expect(apiService.getAppliedJobs).toHaveBeenCalledWith('alice@example.com');

  // 3. Signing out clears the count immediately
  fireEvent.click(screen.getByRole('button', { name: /Sign out/i }));
  await waitFor(() => {
    expect(screen.getByRole('button', { name: /Applied Jobs/i })).not.toHaveTextContent('2');
  });
});
