import { render, screen, fireEvent } from '@testing-library/react';
import LiveJobOpenings from './LiveJobOpenings';
import ApplicationsModal from './ApplicationsModal';

describe('LiveJobOpenings & Applied Jobs flow', () => {
  beforeEach(() => {
    localStorage.clear();
  });

  test('renders job basic details with direct external apply link and saves to Applied Jobs on click', () => {
    const onApplySuccess = jest.fn();
    const onOpenApplications = jest.fn();

    render(
      <LiveJobOpenings
        recommendedRoles={['Full Stack Developer']}
        jobsByRole={{
          'Full Stack Developer': [
            {
              role_category: 'Full Stack Developer',
              company_name: 'Razorpay',
              job_title: 'Software Engineer — Full Stack',
              location: 'Bengaluru, Karnataka',
              salary_range: '₹18 - ₹30 LPA',
              job_employment_type: 'Full-time',
              redirect_url: 'https://razorpay.com/jobs/fullstack-123',
            },
          ],
        }}
        jobsCount={1}
        onApplySuccess={onApplySuccess}
        onOpenApplications={onOpenApplications}
      />,
    );

    expect(screen.getByText('Software Engineer — Full Stack')).toBeInTheDocument();
    expect(screen.getByText('Razorpay')).toBeInTheDocument();
    expect(screen.getByText('Bengaluru, Karnataka')).toBeInTheDocument();
    expect(screen.getByText('₹18 - ₹30 LPA')).toBeInTheDocument();

    const applyLink = screen.getByRole('link', { name: /Apply Now/i });
    expect(applyLink).toHaveAttribute('href', 'https://razorpay.com/jobs/fullstack-123');
    expect(applyLink).toHaveAttribute('target', '_blank');

    fireEvent.click(applyLink);

    expect(onApplySuccess).toHaveBeenCalledTimes(1);
    expect(screen.getByText('Applied')).toBeInTheDocument();

    // Verify Applied Jobs modal displays the recorded job name, location, and basic details
    render(<ApplicationsModal isOpen={true} onClose={jest.fn()} />);
    expect(screen.getByText(/Applied Jobs \(1\)/i)).toBeInTheDocument();
    expect(screen.getAllByText('Software Engineer — Full Stack').length).toBeGreaterThanOrEqual(2);
    expect(screen.getAllByText('Bengaluru, Karnataka').length).toBeGreaterThanOrEqual(2);
    expect(screen.getAllByText('₹18 - ₹30 LPA').length).toBeGreaterThanOrEqual(2);
  });
});
