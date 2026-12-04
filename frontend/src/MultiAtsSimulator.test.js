import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import MultiAtsSimulator from './MultiAtsSimulator';
import { apiService } from './api/client';

jest.mock('./api/client', () => {
  const actual = jest.requireActual('./api/client');
  return {
    ...actual,
    apiService: {
      ...actual.apiService,
      simulateMultiAts: jest.fn(),
    },
  };
});

const MOCK_SIMULATION = {
  resume_domain: 'Information Technology',
  base_ats_score: 82,
  resume_skills: ['Python', 'FastAPI', 'React', 'PostgreSQL', 'Docker'],
  summary: {
    overall_score: 79,
    best_score: 86,
    best_job_title: 'Backend Python Engineer',
    lowest_score: 72,
    lowest_job_title: 'Cloud & DevOps Engineer',
    avg_keyword_match: 77,
    section_coverage_score: 100,
    readability_score: 85,
    formatting_score: 92,
    avg_job_fit: 78,
    total_jobs_simulated: 2,
    missing_sections_count: 0,
    formatting_issues_count: 1,
    readability_issues_count: 0,
  },
  sections_analysis: {
    present_sections: [
      { key: 'contact_info', label: 'Contact Information', importance: 'Critical' },
      { key: 'skills', label: 'Technical / Core Skills', importance: 'Critical' },
    ],
    missing_sections: [],
    section_coverage_score: 100,
  },
  readability: {
    readability_score: 85,
    readability_grade: 'Crisp & Scannable',
    word_count: 240,
    sentence_count: 16,
    avg_words_per_sentence: 15,
    bullet_count: 4,
    action_verbs_count: 5,
    metrics_count: 3,
    long_paragraphs_count: 0,
    issues: [],
  },
  formatting: {
    formatting_score: 92,
    page_count: 1,
    issues_count: 1,
    issues: [
      {
        id: 'heading-clarity',
        severity: 'medium',
        category: 'Structure',
        title: 'Weak standalone section headings',
        detail: 'Use plain-text headings.',
        fix: 'Put SKILLS and EXPERIENCE on standalone lines.',
      },
    ],
  },
  job_results: [
    {
      id: 'preset-backend',
      title: 'Backend Python Engineer',
      company: 'FinStack Labs',
      detected_domain: 'Information Technology',
      overall_ats_score: 86,
      keyword_match_score: 84,
      section_coverage_score: 100,
      readability_score: 85,
      formatting_score: 92,
      job_fit_score: 85,
      verdict: 'Strong Match',
      matched_keywords: ['Python', 'FastAPI', 'PostgreSQL', 'Docker'],
      related_keywords: [],
      missing_keywords: ['Kubernetes'],
      total_keywords_checked: 5,
      ats_engines: [
        { engine: 'Workday ATS', score: 88, status: 'Pass', note: 'Clean layout' },
        { engine: 'Greenhouse ATS', score: 86, status: 'Pass', note: 'Balanced fit' },
        { engine: 'Lever ATS', score: 85, status: 'Pass', note: 'Strong keywords' },
        { engine: 'Taleo Legacy ATS', score: 87, status: 'Pass', note: 'Sections found' },
      ],
      top_fixes: ['Add Kubernetes if experienced.'],
      experience_note: '2+ years',
    },
    {
      id: 'preset-devops',
      title: 'Cloud & DevOps Engineer',
      company: 'CloudScale Systems',
      detected_domain: 'Cloud & DevOps',
      overall_ats_score: 72,
      keyword_match_score: 68,
      section_coverage_score: 100,
      readability_score: 85,
      formatting_score: 92,
      job_fit_score: 70,
      verdict: 'Moderate Fit',
      matched_keywords: ['Docker', 'AWS'],
      related_keywords: [],
      missing_keywords: ['Terraform', 'Prometheus'],
      total_keywords_checked: 4,
      ats_engines: [
        { engine: 'Workday ATS', score: 74, status: 'Borderline', note: 'Good layout' },
        { engine: 'Greenhouse ATS', score: 72, status: 'Borderline', note: 'Moderate fit' },
        { engine: 'Lever ATS', score: 70, status: 'Borderline', note: 'Missing IaC keywords' },
        { engine: 'Taleo Legacy ATS', score: 75, status: 'Pass', note: 'Clean sections' },
      ],
      top_fixes: ['Add Terraform and Prometheus keywords.'],
      experience_note: 'Not specified',
    },
  ],
  charts: {
    score_trends: [
      { label: 'Backend Python…', full_title: 'Backend Python Engineer', overall_score: 86, keyword_score: 84 },
      { label: 'Cloud & DevOps…', full_title: 'Cloud & DevOps Engineer', overall_score: 72, keyword_score: 68 },
    ],
    top_required_skills: [
      { skill: 'Docker', demand_count: 2, matched_count: 2, coverage_pct: 100 },
      { skill: 'Python', demand_count: 1, matched_count: 1, coverage_pct: 100 },
    ],
    missing_keywords: [
      { keyword: 'Terraform', missing_in_jobs: 1, impact_pct: 50 },
      { keyword: 'Kubernetes', missing_in_jobs: 1, impact_pct: 50 },
    ],
  },
  recent_diagnostics: [
    {
      type: 'formatting',
      severity: 'medium',
      title: 'Weak standalone section headings',
      subtitle: 'Put SKILLS and EXPERIENCE on standalone lines.',
    },
  ],
};

describe('MultiAtsSimulator', () => {
  beforeEach(() => {
    jest.clearAllMocks();
  });

  test('renders simulator workspace and runs demo simulation', async () => {
    apiService.simulateMultiAts.mockResolvedValueOnce(MOCK_SIMULATION);

    render(<MultiAtsSimulator />);

    expect(screen.getByText(/Multi-ATS Score Simulator/i)).toBeInTheDocument();
    expect(screen.getByRole('button', { name: /Demo with Sample Resume/i })).toBeInTheDocument();

    fireEvent.click(screen.getByRole('button', { name: /Demo with Sample Resume/i }));

    await waitFor(() => {
      expect(apiService.simulateMultiAts).toHaveBeenCalledTimes(1);
    });

    expect(await screen.findByText('Backend Python Engineer')).toBeInTheDocument();
    expect(screen.getByText('Cloud & DevOps Engineer')).toBeInTheDocument();
    expect(screen.getByText('ATS Score Trends')).toBeInTheDocument();
    expect(screen.getByText('Top Required Skills')).toBeInTheDocument();
    expect(screen.getByText('Missing Keywords')).toBeInTheDocument();
    expect(screen.getByText('ATS Diagnostics')).toBeInTheDocument();
    expect(screen.getByText('Weak standalone section headings')).toBeInTheDocument();
  });
});
