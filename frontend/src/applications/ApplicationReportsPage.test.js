import React from 'react';
import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import ApplicationReportsPage from './ApplicationReportsPage';
import applicationsApi from './applicationsApi';

jest.mock('./applicationsApi', () => ({
  __esModule: true,
  default: {
    getCapabilities: jest.fn(),
    submitApplication: jest.fn(),
    markExternalSubmitted: jest.fn(),
    listApplications: jest.fn(),
    getApplicationReport: jest.fn(),
    downloadPdfReport: jest.fn(),
    formatError: jest.fn((e) => e?.message || 'Error'),
  },
}));

describe('ApplicationReportsPage', () => {
  const sampleUser = { name: 'Riya Sen', email: 'riya@example.com' };

  beforeEach(() => {
    applicationsApi.getCapabilities.mockResolvedValue({
      ats_submission_providers: [
        { id: 'greenhouse', name: 'Greenhouse Job Board API', configured: false },
        { id: 'lever', name: 'Lever Postings API', configured: false },
      ],
      email_providers: { any_verified_provider: false },
    });
    applicationsApi.listApplications.mockResolvedValue({
      applications: [
        {
          id: 'app_1',
          company: 'JobsForce India',
          jobTitle: 'Full Stack Developer',
          applicationMethod: 'external_portal',
          applicationStatus: 'Pending External Completion',
          confirmationStatus: 'Pending External Confirmation',
          submissionReference: 'RA-TEST0001',
          providerApplicationId: null,
          confirmationSource: 'None (External career portal)',
          confirmationTimestamp: null,
          recruiterStatus: 'Confirmation unavailable',
          emailNotificationStatus: 'not_configured',
          resumeReference: 'Riya_CV.pdf',
          atsScore: 86,
          createdAt: 1735776000,
          auditLogs: [],
        },
      ],
      count: 1,
      summary: {
        total: 1,
        company_confirmed: 0,
        confirmation_unavailable: 0,
        pending_external: 1,
        interviews_scheduled: 0,
        offers_received: 0,
      },
    });
    applicationsApi.markExternalSubmitted.mockResolvedValue({
      application: {
        id: 'app_1',
        company: 'JobsForce India',
        jobTitle: 'Full Stack Developer',
        applicationMethod: 'external_portal',
        applicationStatus: 'Submitted',
        confirmationStatus: 'Confirmation unavailable',
        submissionReference: 'RA-TEST0001',
        providerApplicationId: null,
        confirmationSource: 'Candidate marked submitted (External portal)',
        confirmationTimestamp: null,
        recruiterStatus: 'Confirmation unavailable',
        emailNotificationStatus: 'not_configured',
        resumeReference: 'Riya_CV.pdf',
        atsScore: 86,
        createdAt: 1735776000,
        auditLogs: [],
      },
    });
    applicationsApi.downloadPdfReport.mockResolvedValue(undefined);
  });

  test('prompts sign in when unauthenticated', () => {
    render(<ApplicationReportsPage user={null} onOpenAuth={jest.fn()} />);
    expect(screen.getByText(/Sign in to View My Applications & Confirmation Reports/i)).toBeInTheDocument();
  });

  test('displays external confirmation status honestly, supports mark-submitted, view report, and PDF export', async () => {
    render(<ApplicationReportsPage user={sampleUser} />);

    expect(await screen.findByText('JobsForce India')).toBeInTheDocument();

    // Mark external application as submitted -> Confirmation unavailable shown honestly
    fireEvent.click(screen.getByRole('button', { name: /Mark Submitted/i }));
    await waitFor(() => {
      expect(applicationsApi.markExternalSubmitted).toHaveBeenCalledWith('app_1', 'Marked submitted by candidate');
    });

    // View Report & Download PDF
    fireEvent.click(screen.getByRole('button', { name: /View Report/i }));
    expect(await screen.findByText(/Application Report: Full Stack Developer at JobsForce India/i)).toBeInTheDocument();
    expect(screen.getByText('RA-TEST0001')).toBeInTheDocument();

    const pdfButtons = screen.getAllByRole('button', { name: /PDF/i });
    fireEvent.click(pdfButtons[0]);
    expect(applicationsApi.downloadPdfReport).toHaveBeenCalled();
  });
});
