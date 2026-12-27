import { cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { createCustomerAddress, updateCustomerAddress } from './api.js';
import { showFeedback } from './feedback.js';
import { AddressForm } from './pages/AddressForm.jsx';
import { OnlinePayment } from './pages/OnlinePayment.jsx';
import { RiderNavigation } from './pages/RiderNavigation.jsx';
import { SavedAddresses } from './pages/SavedAddresses.jsx';
import { useAddressBook } from './useAddressBook.js';

vi.mock('./api.js', () => ({
  createCustomerAddress: vi.fn(),
  deleteCustomerAddress: vi.fn(),
  getCustomerAddresses: vi.fn(),
  updateCustomerAddress: vi.fn(),
  getAddressPlace: vi.fn(),
  getAddressSuggestions: vi.fn(),
  getMapsConfig: vi.fn(async () => ({ enabled: false })),
  locateDeliveryAddress: vi.fn(),
  startOnlinePayment: vi.fn(),
}));
vi.mock('./feedback.js', () => ({ showFeedback: vi.fn() }));

const address = {
  id: 1,
  label: 'Home',
  addressText: 'Flat 12, MI Road',
  city: 'Jaipur',
  stateProvince: 'Rajasthan',
  isDefault: true,
  locationPrecision: 'APPROXIMATE',
};

function AddressHarness({ initial = address }) {
  const book = useAddressBook({
    cart: null,
    selectedCity: 'Jaipur',
    setBusy: () => {},
    setError: () => {},
  });
  return (
    <>
      <button type="button" onClick={() => book.loadAddresses([initial], null)}>
        Load addresses
      </button>
      <SavedAddresses
        addresses={book.addresses}
        selectedAddress={book.selectedAddress}
        onSelect={book.setAddressId}
        onEdit={book.editAddress}
        onRefreshLocation={book.refreshAddressLocation}
        onDelete={book.removeAddress}
        onMakeDefault={book.makeDefaultAddress}
      />
      <button
        type="button"
        onClick={() => {
          book.openNewAddress();
        }}
      >
        New address
      </button>
      {book.isAddressFormOpen && (
        <>
          <AddressForm
            form={book.form}
            setForm={book.setForm}
            location={book.location}
            locationSource={book.locationSource}
            editingAddressId={book.editingAddressId}
            editingLocationChanged={book.editingLocationChanged}
            onSubmit={book.saveAddress}
            onCaptureLocation={book.captureLocation}
            onClearLocation={book.clearLocation}
            onSelectPlace={book.selectPlace}
            onSelectMapLocation={book.selectMapLocation}
          />
          <button
            type="button"
            onClick={() =>
              book.selectMapLocation({
                latitude: 26.91,
                longitude: 75.78,
                locationPrecision: 'APPROXIMATE',
              })
            }
          >
            Select approximate location
          </button>
          <button
            type="button"
            onClick={() => book.selectMapLocation({ latitude: 26.92, longitude: 75.79 })}
          >
            Move pin
          </button>
        </>
      )}
    </>
  );
}

beforeEach(() => {
  vi.clearAllMocks();
});

afterEach(() => {
  cleanup();
  delete navigator.geolocation;
});

describe('delivery location precision', () => {
  it('shows an approximate address and refreshes its location', async () => {
    updateCustomerAddress.mockResolvedValue({
      address: { ...address, locationPrecision: 'EXACT' },
    });
    render(<AddressHarness />);
    fireEvent.click(screen.getByRole('button', { name: 'Load addresses' }));
    expect(screen.getByText(/Approximate map location/)).toBeVisible();

    fireEvent.click(screen.getByRole('button', { name: 'Look up Home address again' }));
    expect(await screen.findByText('Exact map location')).toBeVisible();
    expect(updateCustomerAddress).toHaveBeenCalledWith(1, {
      label: 'Home',
      addressText: 'Flat 12, MI Road',
      city: 'Jaipur',
      stateProvince: 'Rajasthan',
      isDefault: true,
      refreshLocation: true,
    });
    expect(
      screen.queryByRole('button', { name: 'Look up Home address again' }),
    ).not.toBeInTheDocument();
  });

  it('keeps the saved address when refreshing its location fails', async () => {
    updateCustomerAddress.mockRejectedValue(new Error('Lookup failed.'));
    render(<AddressHarness />);
    fireEvent.click(screen.getByRole('button', { name: 'Load addresses' }));
    fireEvent.click(screen.getByRole('button', { name: 'Look up Home address again' }));
    await waitFor(() =>
      expect(showFeedback).toHaveBeenCalledWith(
        'error',
        'Address request failed',
        'Lookup failed.',
      ),
    );
    expect(screen.getByText(/Approximate map location/)).toBeVisible();
  });

  it.each([
    [false, 'APPROXIMATE'],
    [true, undefined],
  ])('saves the precision of the selected map location (moved: %s)', async (move, expected) => {
    createCustomerAddress.mockResolvedValue({ address });
    render(<AddressHarness />);
    fireEvent.click(screen.getByRole('button', { name: 'New address' }));
    fireEvent.click(screen.getByRole('button', { name: 'Select approximate location' }));
    expect(screen.getByText(/This map location is approximate/)).toBeVisible();
    if (move) {
      fireEvent.click(screen.getByRole('button', { name: 'Move pin' }));
      expect(screen.queryByText(/This map location is approximate/)).not.toBeInTheDocument();
    }
    fireEvent.submit(screen.getByRole('button', { name: 'Save address' }).closest('form'));
    await waitFor(() => expect(createCustomerAddress).toHaveBeenCalledTimes(1));
    expect(createCustomerAddress.mock.calls[0][0].locationPrecision).toBe(expected);
  });

  it('marks a low-accuracy device location as approximate', async () => {
    Object.defineProperty(navigator, 'geolocation', {
      configurable: true,
      value: {
        getCurrentPosition: (success) =>
          success({ coords: { latitude: 26.91, longitude: 75.78, accuracy: 800 } }),
      },
    });
    createCustomerAddress.mockResolvedValue({ address });
    render(<AddressHarness />);
    fireEvent.click(screen.getByRole('button', { name: 'New address' }));
    fireEvent.click(screen.getByRole('button', { name: 'Use my delivery location' }));
    fireEvent.submit(screen.getByRole('button', { name: 'Save address' }).closest('form'));
    await waitFor(() => expect(createCustomerAddress).toHaveBeenCalledTimes(1));
    expect(createCustomerAddress.mock.calls[0][0].locationPrecision).toBe('APPROXIMATE');
  });

  it.each([
    ['APPROXIMATE', 'Flat 12, MI Road, Jaipur'],
    ['EXACT', '26.91,75.78'],
    [undefined, '26.91,75.78'],
  ])('navigates to the appropriate destination for %s', (precision, expected) => {
    render(
      <RiderNavigation
        trip={{
          status: 'IN_PROGRESS',
          orders: [
            {
              id: 3,
              status: 'OUT_FOR_DELIVERY',
              deliveryAddress: 'Flat 12, MI Road',
              deliveryCity: 'Jaipur',
              latitude: '26.91',
              longitude: '75.78',
              locationPrecision: precision,
            },
          ],
        }}
      />,
    );
    fireEvent.click(screen.getByRole('button', { name: 'Open navigation' }));
    const link = screen.getByRole('link', { name: 'Continue to Google Maps' });
    expect(new URL(link.href).searchParams.get('destination')).toBe(expected);
  });
});

describe('online payment deadline', () => {
  const order = {
    id: 7,
    status: 'PLACED',
    paymentMethod: 'ONLINE',
    paymentStatus: 'PENDING',
    grandTotal: '145.00',
  };

  it('shows the deadline and allows payment before it', () => {
    render(
      <OnlinePayment
        order={{ ...order, paymentExpiresAt: new Date(Date.now() + 60000).toISOString() }}
      />,
    );
    expect(screen.getByText(/Unpaid online orders are cancelled automatically/)).toBeVisible();
    expect(screen.getByRole('button', { name: /Pay .* online/ })).toBeEnabled();
  });

  it('disables payment after the deadline', () => {
    render(
      <OnlinePayment
        order={{ ...order, paymentExpiresAt: new Date(Date.now() - 1000).toISOString() }}
      />,
    );
    expect(screen.getByText(/The payment deadline has passed/)).toBeVisible();
    expect(screen.getByRole('button', { name: /Pay .* online/ })).toBeDisabled();
  });

  it('shows a completed payment without a deadline', () => {
    render(<OnlinePayment order={{ ...order, paymentStatus: 'PAID' }} />);
    expect(screen.getByText('Online payment received.')).toBeVisible();
    expect(screen.queryByRole('button')).not.toBeInTheDocument();
  });
});
