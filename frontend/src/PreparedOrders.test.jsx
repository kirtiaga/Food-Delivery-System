import { fireEvent, render, screen, waitFor, within } from '@testing-library/react';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import { RestaurantOrdersWorkspace } from './pages/RestaurantOrdersWorkspace.jsx';
import { RestaurantBatches } from './pages/RestaurantBatches.jsx';
import { RiderWorkspace } from './pages/RiderWorkspace.jsx';
import { OrderProgress } from './pages/OrderProgress.jsx';
import * as api from './api.js';

vi.mock('./api.js', () => ({
  getRestaurantOrders: vi.fn(),
  updateRestaurantOrderStatus: vi.fn(),
  updateRestaurantTripStatus: vi.fn(),
  getRiderAvailability: vi.fn(),
  getAvailableTrips: vi.fn(),
  getCurrentRiderTrip: vi.fn(),
  acceptRiderTrip: vi.fn(),
  pickupRiderTrip: vi.fn(),
  deliverRiderOrder: vi.fn(),
  setRiderAvailability: vi.fn(),
  getRiderTripHistory: vi.fn(),
  getRestaurantOrderHistory: vi.fn(),
}));

const order = {
  id: 7,
  orderNumber: 'FD-7',
  restaurant: 'Curry Corner',
  deliveryType: 'EXPRESS',
  deliveryCity: 'Jaipur',
  deliveryAddress: '12 Main Road',
  placedAt: '2026-12-27T06:00:00Z',
  status: 'ACCEPTED',
  items: [],
  grandTotal: '130.00',
};

beforeEach(() => {
  vi.clearAllMocks();
});

describe('prepared order workflow', () => {
  it('lets the restaurant prepare an order and retry after a failed update', async () => {
    let status = 'ACCEPTED';
    let fail = false;
    api.getRestaurantOrders.mockImplementation(async () => ({ orders: [{ ...order, status }] }));
    api.updateRestaurantOrderStatus.mockImplementation(async (_, next) => {
      if (fail) {
        fail = false;
        throw new Error('Could not update the order.');
      }
      status = next;
      return {};
    });

    render(<RestaurantOrdersWorkspace />);
    fireEvent.click(await screen.findByRole('button', { name: 'Start preparing' }));
    const prepared = await screen.findByRole('button', { name: 'Mark as prepared' });
    await waitFor(() => expect(prepared).toBeEnabled());

    fail = true;
    fireEvent.click(prepared);
    expect(await screen.findByRole('alert')).toHaveTextContent('Could not update the order.');
    expect(status).toBe('PREPARING');

    fireEvent.click(screen.getByRole('button', { name: 'Mark as prepared' }));
    expect(await screen.findByText('Ready for rider pickup')).toBeVisible();
    expect(api.updateRestaurantOrderStatus).toHaveBeenLastCalledWith(7, 'PREPARED');
    expect(screen.queryByRole('button', { name: 'Mark as prepared' })).not.toBeInTheDocument();
  });

  it('marks a whole batch as prepared only when every order is preparing', () => {
    const onChange = vi.fn();
    const trip = { id: 4, status: 'CLOSED', deliveryType: 'SAVER', orderCount: 2 };
    const first = { ...order, id: 1, status: 'PREPARING', trip };
    const second = { ...order, id: 2, status: 'ACCEPTED', trip };
    const { rerender } = render(
      <RestaurantBatches orders={[first, second]} updatingId={null} onChange={onChange} />,
    );
    expect(
      screen.queryByRole('button', { name: 'Mark all orders as prepared' }),
    ).not.toBeInTheDocument();

    rerender(
      <RestaurantBatches
        orders={[first, { ...second, status: 'PREPARING' }]}
        updatingId={null}
        onChange={onChange}
      />,
    );
    fireEvent.click(screen.getByRole('button', { name: 'Mark all orders as prepared' }));
    expect(onChange).toHaveBeenCalledWith(4, 'PREPARED');
  });

  it('shows pickup confirmation only after every active order is prepared', async () => {
    let current = {
      id: 5,
      status: 'ASSIGNED',
      deliveryType: 'SAVER',
      restaurant: 'Curry Corner',
      orders: [
        { ...order, id: 7, status: 'PREPARED' },
        { ...order, id: 8, orderNumber: 'FD-8', status: 'PREPARING' },
        { ...order, id: 9, orderNumber: 'FD-9', status: 'CANCELLED' },
      ],
    };
    api.getRiderAvailability.mockResolvedValue({ available: false });
    api.getAvailableTrips.mockResolvedValue({ trips: [] });
    api.getCurrentRiderTrip.mockImplementation(async () => ({ trip: current }));
    api.pickupRiderTrip.mockImplementation(async () => {
      current = {
        ...current,
        status: 'IN_PROGRESS',
        orders: current.orders.map((entry) =>
          entry.status === 'CANCELLED' ? entry : { ...entry, status: 'OUT_FOR_DELIVERY' },
        ),
      };
      return {};
    });

    const { unmount } = render(<RiderWorkspace />);
    expect(
      await screen.findByText(/Waiting for the restaurant to prepare all orders/),
    ).toBeVisible();
    expect(screen.queryByRole('button', { name: 'Confirm pickup' })).not.toBeInTheDocument();
    expect(screen.queryByText('Order FD-8')).not.toBeInTheDocument();
    unmount();

    current = {
      ...current,
      orders: current.orders.map((entry) =>
        entry.id === 8 ? { ...entry, status: 'PREPARED' } : entry,
      ),
    };
    render(<RiderWorkspace />);
    fireEvent.click(await screen.findByRole('button', { name: 'Confirm pickup' }));
    await waitFor(() => expect(api.pickupRiderTrip).toHaveBeenCalledWith(5));
    await waitFor(() => {
      const drops = document.querySelectorAll('.rider-drop');
      expect([...drops].filter((drop) => drop.textContent.includes('On the way'))).toHaveLength(2);
    });
    expect(document.querySelector('.rider-trip-header')).toHaveTextContent('On the way');
  });

  it('shows the customer the complete progress and hides it for cancelled orders', () => {
    const { rerender } = render(<OrderProgress status="PREPARED" />);
    const progress = screen.getByRole('list', { name: 'Order progress' });
    const steps = within(progress).getAllByRole('listitem');
    expect(steps).toHaveLength(5);
    ['Accepted', 'Preparing', 'Prepared', 'On the way', 'Delivered'].forEach((label, index) => {
      expect(within(steps[index]).getByText(label)).toBeVisible();
    });
    expect(steps[0]).toHaveTextContent('Completed');
    expect(steps[1]).toHaveTextContent('Completed');
    expect(steps[2]).toHaveAttribute('aria-current', 'step');
    expect(steps[3]).toHaveTextContent('Upcoming');

    rerender(<OrderProgress status="DELIVERED" />);
    expect(screen.getAllByText('Completed')).toHaveLength(5);

    rerender(<OrderProgress status="CANCELLED" />);
    expect(screen.queryByRole('list', { name: 'Order progress' })).not.toBeInTheDocument();
  });
});
