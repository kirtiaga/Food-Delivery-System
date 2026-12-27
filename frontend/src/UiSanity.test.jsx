import { fireEvent, render, screen, waitFor, within } from '@testing-library/react';
import { describe, expect, it } from 'vitest';
import { ActionPopups } from './pages/ActionPopups.jsx';
import { trackRequest } from './feedback.js';
import {
  deliveryTypeLabel,
  orderStatusLabel,
  paymentLabel,
  tripStatusLabel,
} from './orderStatus.js';

describe('readable order information', () => {
  it('shows friendly order, delivery, trip, and payment labels', () => {
    expect(orderStatusLabel('OUT_FOR_DELIVERY')).toBe('On the way');
    expect(orderStatusLabel('PLACED')).toBe('Placed');
    expect(deliveryTypeLabel('SAVER')).toBe('Saver');
    expect(deliveryTypeLabel('EXPRESS')).toBe('Express');
    expect(tripStatusLabel('OPEN')).toBe('Open for more orders');
    expect(tripStatusLabel('ASSIGNED')).toBe('Rider assigned');
    expect(paymentLabel('COD', 'PENDING')).toBe('Cash on delivery · Pay when delivered');
    expect(paymentLabel('COD', 'PAID')).toBe('Cash on delivery · Paid');
    expect(paymentLabel('ONLINE', 'REFUNDED')).toBe('Online payment · Refunded');
  });

  it('handles unknown and missing status values', () => {
    expect(orderStatusLabel('NEW_STATUS')).toBe('New status');
    expect(tripStatusLabel(undefined)).toBe('');
    expect(deliveryTypeLabel(null)).toBe('');
    expect(paymentLabel('ONLINE', 'REVIEW_NEEDED')).toBe('Online payment · Review needed');
  });
});

describe('repeated and session messages', () => {
  it('shows one popup for repeated updates and clears old messages after signing out', async () => {
    render(<ActionPopups />);
    const region = screen.getByRole('region', { name: 'Action messages' });
    const update = () =>
      trackRequest('/api/customer/cart/items/1', { method: 'PATCH' }).success({});
    update();
    update();
    await waitFor(() => expect(within(region).getAllByText('Cart updated')).toHaveLength(1));

    trackRequest('/api/auth/login', { method: 'POST' }).success({ user: { role: 'CUSTOMER' } });
    expect(await within(region).findByText('Signed in successfully')).toBeVisible();

    trackRequest('/api/auth/logout', { method: 'POST' }).success({});
    expect(await within(region).findByText('Signed out')).toBeVisible();
    expect(within(region).queryByText('Signed in successfully')).not.toBeInTheDocument();
    expect(within(region).queryByText('Cart updated')).not.toBeInTheDocument();

    fireEvent.click(within(region).getByRole('button', { name: 'Dismiss signed out message' }));
    expect(region).toBeEmptyDOMElement();
  });
});
