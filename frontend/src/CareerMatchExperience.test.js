import { render, screen, fireEvent } from '@testing-library/react';
import {
  CareerAnalysisSidebar,
  CareerMatchHero,
  JobMatchScoreCard,
  SkillGapRadarCard,
} from './CareerMatchExperience';

describe('CareerMatch UX Components', () => {
  test('renders dark emerald hero and job match score preview', () => {
    render(
      <CareerMatchHero
        results={null}
        onAnalyzeClick={jest.fn()}
        onSimulatorClick={jest.fn()}
        onViewDashboard={jest.fn()}
      />,
    );

    expect(screen.getByText(/See how well you match/i)).toBeInTheDocument();
    expect(screen.getByText(/Land interviews\./i)).toBeInTheDocument();
    expect(screen.getByText(/Job Match Score/i)).toBeInTheDocument();
    expect(screen.getByText('78%')).toBeInTheDocument();
    expect(screen.getByText('Matched Keywords')).toBeInTheDocument();
    expect(screen.getByText('Missing Keywords')).toBeInTheDocument();
  });

  test('renders left sidebar with ANALYSIS and TRACK GROWTH items and handles selection', () => {
    const onSelectView = jest.fn();
    render(<CareerAnalysisSidebar activeView="role-match" onSelectView={onSelectView} />);

    expect(screen.getByText('Role Match')).toBeInTheDocument();
    expect(screen.getByText('Recruiter POV')).toBeInTheDocument();
    expect(screen.getByText('Skill Gaps')).toBeInTheDocument();
    expect(screen.getByText('Roadmap')).toBeInTheDocument();
    expect(screen.getByText('Projects')).toBeInTheDocument();
    expect(screen.getByText('Progress Check')).toBeInTheDocument();

    fireEvent.click(screen.getByText('Skill Gaps'));
    expect(onSelectView).toHaveBeenCalledWith('skill-gaps');
  });

  test('renders SkillGapRadarCard and dynamically updates skills & gaps when role changes', () => {
    render(
      <SkillGapRadarCard
        roleTitle="Data Analyst"
        recommendedRoles={['Data Analyst', 'Java Backend Developer', 'Full Stack Developer']}
        matchedSkills={['Python', 'Java']}
        missingSkills={['Tableau', 'Looker']}
        atsScore={74}
        candidateName="Riya Sen"
      />,
    );

    expect(screen.getByRole('heading', { name: 'Data Analyst' })).toBeInTheDocument();
    expect(screen.getByRole('img', { name: /Skill gap radar chart/i })).toBeInTheDocument();
    expect(screen.getByText('Tableau')).toBeInTheDocument();
    expect(screen.getAllByText('Proficiency Gap').length).toBeGreaterThan(0);
    expect(screen.getAllByText('No Gap').length).toBeGreaterThan(0);

    // Switch role to Java Backend Developer -> role skills and proficiency match must update
    const select = screen.getByLabelText(/Select target role for skill radar/i);
    fireEvent.change(select, { target: { value: 'Java Backend Developer' } });

    expect(screen.getByRole('heading', { name: 'Java Backend Developer' })).toBeInTheDocument();
    expect(screen.getByText('Spring Boot')).toBeInTheDocument();
    expect(screen.queryByText('Tableau')).not.toBeInTheDocument();
    expect(screen.getByText('Java')).toBeInTheDocument();

    // Switch role to Full Stack Developer -> React/Node/TypeScript appear instead of Spring Boot
    fireEvent.change(select, { target: { value: 'Full Stack Developer' } });
    expect(screen.getByRole('heading', { name: 'Full Stack Developer' })).toBeInTheDocument();
    expect(screen.getByText('React')).toBeInTheDocument();
    expect(screen.queryByText('Spring Boot')).not.toBeInTheDocument();
  });

  test('JobMatchScoreCard displays dynamic score and missing keywords', () => {
    render(
      <JobMatchScoreCard
        score={88}
        roleTitle="Backend Engineer"
        matchedKeywords={['Python', 'FastAPI']}
        missingKeywords={['Kubernetes']}
      />,
    );

    expect(screen.getByText('88%')).toBeInTheDocument();
    expect(screen.getByText('Strong Match')).toBeInTheDocument();
    expect(screen.getByText('Kubernetes')).toBeInTheDocument();
  });
});
