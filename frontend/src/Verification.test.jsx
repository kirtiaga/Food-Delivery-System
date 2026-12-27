import { configure, fireEvent, render, screen, waitFor, within } from '@testing-library/react';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import App from './App.jsx';

configure({ asyncUtilTimeout: 5000 });
vi.setConfig({ testTimeout: 20000 });

function jsonResponse(body, status = 200) {
  return new Response(JSON.stringify(body), {
    status,
    headers: { 'Content-Type': 'application/json' },
  });
}

beforeEach(() => {
  sessionStorage.clear();
  document.cookie = 'csrf_access_token=csrf-value; path=/';
  Object.defineProperty(navigator, 'locks', { configurable: true, value: undefined });
  window.history.pushState({}, '', '/');
  URL.createObjectURL = vi.fn(() => 'blob:document');
  URL.revokeObjectURL = vi.fn();
});

function application(id, role, status, name) {
  return {
    user: { id, role, fullName: name, email: `${id}@example.com`, phone: '9876543210' },
    status,
    createdAt: '2026-12-27T06:00:00Z',
    ...(role === 'RIDER'
      ? {
          vehicleType: 'MOTORCYCLE',
          verification: {
            aadhaarName: 'Different Name',
            nameMatches: false,
            submittedAt: '2026-12-27T06:00:00Z',
            revision: 2,
            complete: true,
            requiredDocuments: ['AADHAAR', 'BIKE_REGISTRATION', 'DRIVING_LICENSE', 'PHOTO'],
            documents: ['AADHAAR', 'BIKE_REGISTRATION', 'DRIVING_LICENSE', 'PHOTO'].map((type) => ({
              type,
              contentType: 'image/png',
            })),
          },
        }
      : {
          restaurant: {
            name: `${name} Kitchen`,
            address: '12 Main Road',
            city: 'Jaipur',
            stateProvince: 'Rajasthan',
          },
        }),
    reviews:
      status === 'APPROVED'
        ? [
            {
              id: 1,
              decision: 'APPROVED',
              reviewedAt: '2026-12-27T07:00:00Z',
              reviewedBy: 'Admin User',
            },
          ]
        : [],
  };
}

describe('administrator application details', () => {
  let items;
  let decisions;

  beforeEach(() => {
    decisions = [];
    items = [
      application(2, 'RIDER', 'PENDING', 'Asha Rider'),
      application(3, 'RIDER', 'APPROVED', 'Previous Rider'),
      application(4, 'RESTAURANT', 'PENDING', 'New Owner'),
      application(5, 'RESTAURANT', 'APPROVED', 'Previous Owner'),
    ];
    globalThis.fetch = vi.fn(async (url, options = {}) => {
      if (url === '/api/auth/me') {
        return jsonResponse({ user: { id: 1, fullName: 'Admin User', role: 'ADMIN' } });
      }
      if (url === '/api/notifications') {
        return jsonResponse({ notifications: [], unreadCount: 0 });
      }
      if (url.startsWith('/api/auth/applications?')) {
        const params = new URL(url, window.location.origin).searchParams;
        return jsonResponse({
          applications: items.filter(
            (item) => item.user.role === params.get('role') && item.status === params.get('status'),
          ),
          hasMore: false,
        });
      }
      const detail = url.match(/^\/api\/auth\/applications\/(\d+)$/);
      if (detail) {
        return jsonResponse({
          application: items.find((item) => item.user.id === Number(detail[1])),
        });
      }
      const decision = url.match(/^\/api\/auth\/applications\/(\d+)\/decision$/);
      if (decision) {
        const body = JSON.parse(options.body);
        decisions.push(body);
        const item = items.find((entry) => entry.user.id === Number(decision[1]));
        item.status = body.decision === 'APPROVE' ? 'APPROVED' : 'REJECTED';
        item.reviews = [
          {
            id: 2,
            decision: item.status,
            reason: body.reason,
            reviewedAt: '2026-12-27T08:00:00Z',
            reviewedBy: 'Admin User',
          },
        ];
        return jsonResponse({ approvalStatus: item.status });
      }
      if (url.startsWith('/api/verification/')) {
        return new Response('image', { status: 200, headers: { 'Content-Type': 'image/png' } });
      }
      return jsonResponse({}, 404);
    });
  });

  it('separates roles and statuses and opens full details from a summary card', async () => {
    render(<App />);
    expect(await screen.findByText('Asha Rider')).toBeVisible();
    expect(screen.queryByText('9876543210')).not.toBeInTheDocument();
    expect(screen.queryByText('Identity verification')).not.toBeInTheDocument();

    fireEvent.click(screen.getByRole('tab', { name: 'Approved' }));
    expect(await screen.findByText('Previous Rider')).toBeVisible();
    expect(screen.queryByText('Previous Owner Kitchen')).not.toBeInTheDocument();

    fireEvent.click(screen.getByRole('tab', { name: 'Restaurants' }));
    expect(await screen.findByText('Previous Owner Kitchen')).toBeVisible();
    fireEvent.click(screen.getByRole('button', { name: 'View details for Previous Owner' }));
    const detail = await screen.findByRole('region', { name: 'Application details' });
    expect(await within(detail).findByText('12 Main Road')).toBeVisible();
    expect(within(detail).getByText(/by Admin User/)).toBeVisible();
    expect(within(detail).queryByRole('button', { name: 'Approve' })).not.toBeInTheDocument();

    fireEvent.click(screen.getByRole('button', { name: /Back to applications/ }));
    expect(screen.getByText('Previous Owner Kitchen')).toBeVisible();
    fireEvent.click(screen.getByRole('tab', { name: 'Pending' }));
    fireEvent.click(await screen.findByRole('button', { name: 'View details for New Owner' }));
    fireEvent.click(await screen.findByRole('button', { name: 'Approve' }));
    expect(await screen.findByText('New Owner approved.')).toBeVisible();
    expect(decisions).toEqual([{ decision: 'APPROVE' }]);
  });

  it('shows identity differences and records a rejection reason', async () => {
    render(<App />);
    fireEvent.click(await screen.findByRole('button', { name: 'View details for Asha Rider' }));
    expect(await screen.findByText(/registered name and Aadhaar name are different/)).toBeVisible();
    fireEvent.click(screen.getByRole('button', { name: 'View aadhaar card' }));
    expect(await screen.findByAltText('Aadhaar card')).toBeVisible();
    expect(screen.getByRole('button', { name: 'Approve' })).toBeDisabled();

    fireEvent.click(screen.getByRole('button', { name: 'Reject' }));
    fireEvent.change(screen.getByLabelText('Reason for rejection (optional)'), {
      target: { value: 'Please check your name.' },
    });
    fireEvent.click(screen.getByRole('button', { name: 'Confirm rejection' }));
    expect(await screen.findByText('Asha Rider rejected.')).toBeVisible();
    expect(decisions[0]).toEqual({
      decision: 'REJECT',
      revision: 2,
      reason: 'Please check your name.',
    });

    fireEvent.click(screen.getByRole('tab', { name: 'Rejected' }));
    fireEvent.click(await screen.findByRole('button', { name: 'View details for Asha Rider' }));
    expect(await screen.findByText('Reason: Please check your name.')).toBeVisible();
  });
});

describe('rider verification', () => {
  it('lets a pending rider upload documents, submit them, and enter after approval', async () => {
    let approved = false;
    const details = {
      status: 'PENDING',
      vehicleType: 'MOTORCYCLE',
      aadhaarName: null,
      submittedAt: null,
      revision: 0,
      documents: [],
      requiredDocuments: ['AADHAAR', 'BIKE_REGISTRATION', 'DRIVING_LICENSE', 'PHOTO'],
      complete: false,
    };
    globalThis.fetch = vi.fn(async (url, options = {}) => {
      if (url === '/api/auth/me') {
        return jsonResponse({
          user: {
            id: 2,
            fullName: 'Asha Rider',
            role: 'RIDER',
            ...(approved ? {} : { approvalStatus: 'PENDING' }),
          },
        });
      }
      if (url === '/api/verification') return jsonResponse(details);
      if (url.startsWith('/api/verification/documents/')) {
        details.documents.push({
          type: url.split('/').pop(),
          contentType: 'image/png',
          uploadedAt: '2026-12-27T06:00:00Z',
        });
        return jsonResponse(details);
      }
      if (url === '/api/verification/submit') {
        const body = JSON.parse(options.body);
        details.aadhaarName = body.aadhaarName;
        details.submittedAt = '2026-12-27T06:01:00Z';
        details.complete = true;
        return jsonResponse(details);
      }
      if (url === '/api/rider/availability') return jsonResponse({ available: false });
      if (url === '/api/trips/available') return jsonResponse({ trips: [] });
      if (url === '/api/trips/current') return jsonResponse({ trip: null });
      if (url === '/api/notifications') {
        return jsonResponse({ notifications: [], unreadCount: 0 });
      }
      return jsonResponse({}, 404);
    });

    window.history.pushState({}, '', '/orders');
    const firstView = render(<App />);
    expect(await screen.findByRole('heading', { name: 'This page is unavailable' })).toBeVisible();
    expect(window.location.pathname).toBe('/login');
    expect(globalThis.fetch.mock.calls.some(([url]) => url === '/api/notifications')).toBe(false);
    firstView.unmount();

    window.history.pushState({}, '', '/');
    render(<App />);
    expect(await screen.findByRole('heading', { name: 'Verify your identity' })).toBeVisible();
    const submit = await screen.findByRole('button', { name: 'Submit for approval' });
    expect(submit).toBeDisabled();
    expect(globalThis.fetch.mock.calls.some(([url]) => url === '/api/notifications')).toBe(false);

    fireEvent.change(screen.getByLabelText('Upload photo'), {
      target: { files: [new File(['text'], 'photo.txt', { type: 'text/plain' })] },
    });
    expect(screen.getByRole('alert')).toHaveTextContent('Choose a JPG or PNG image');

    for (const label of ['aadhaar card', 'bike registration', 'driving license', 'photo']) {
      fireEvent.change(screen.getByLabelText(`Upload ${label}`), {
        target: { files: [new File(['image'], 'document.png', { type: 'image/png' })] },
      });
      expect(await screen.findByLabelText(`Replace ${label}`)).toBeEnabled();
    }

    fireEvent.click(screen.getByRole('checkbox'));
    expect(submit).toBeEnabled();
    fireEvent.click(submit);
    expect(
      await screen.findByRole('heading', { name: 'Waiting for admin approval' }),
    ).toBeVisible();
    expect(screen.getByLabelText('Name as shown on Aadhaar')).toBeDisabled();

    approved = true;
    details.status = 'APPROVED';
    fireEvent.click(screen.getByRole('button', { name: 'Refresh status' }));
    await waitFor(() =>
      expect(
        screen.queryByRole('heading', { name: 'Verify your identity' }),
      ).not.toBeInTheDocument(),
    );
  });
});
