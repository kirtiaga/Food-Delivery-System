import { act, fireEvent, render, screen, waitFor, within } from '@testing-library/react';
import { beforeEach, describe, expect, it, vi } from 'vitest';

import App from './App.jsx';

function jsonResponse(body, status = 200) {
  return {
    ok: status >= 200 && status < 300,
    status,
    headers: { get: () => 'application/json' },
    json: async () => body,
  };
}

function setup(role, path, handler) {
  window.history.pushState({}, '', path);
  globalThis.fetch = vi.fn(async (url, options = {}) => {
    if (url.endsWith('/api/auth/me')) {
      return jsonResponse({ user: { id: 1, fullName: 'Test User', role } });
    }
    const result = await handler(
      url,
      options.method || 'GET',
      options.body && JSON.parse(options.body),
    );
    return result || jsonResponse({ error: `Unexpected request: ${url}` }, 404);
  });
  return render(<App />);
}

function selectedSavedAddress() {
  const group = screen.getByRole('group', { name: 'Saved addresses' });
  return within(group)
    .getAllByRole('radio')
    .find((radio) => radio.checked)?.value;
}

const configuration = {
  maxItemQuantity: 99,
  deliveryFees: { EXPRESS: '40.00', SAVER: '20.00' },
  deliveryEstimates: {
    EXPRESS: { minMinutes: 30, maxMinutes: 45 },
    SAVER: { minMinutes: 30, maxMinutes: 55 },
  },
};

function makeCart(price = '100.00', available = true) {
  return {
    restaurant: { id: 1, name: 'Curry Corner', city: 'Jaipur', stateProvince: 'Rajasthan' },
    items: [{ menuItemId: 10, name: 'Paneer Bowl', price, quantity: 2, available }],
    subtotal: (Number(price) * 2).toFixed(2),
  };
}

const home = {
  id: 1,
  label: 'Home',
  addressText: '12 Main Road',
  city: 'Jaipur',
  stateProvince: 'Rajasthan',
  isDefault: true,
};
const office = {
  id: 2,
  label: 'Office',
  addressText: '8 Park Road',
  city: 'Delhi',
  stateProvince: 'Delhi',
  isDefault: false,
};

function checkoutSetup(options = {}) {
  const state = {
    cart: options.cart || makeCart(),
    addresses: options.addresses || [{ ...home }, { ...office }],
    calls: [],
    failures: options.failures || 0,
  };
  setup('CUSTOMER', '/checkout', (url, method, body) => {
    state.calls.push({ url, method, body });
    if (options.googleMaps && url.startsWith('/api/customer/maps/')) {
      return options.googleMaps(url, method, body);
    }
    if (url === '/api/customer/cart') {
      if (state.failures > 0) {
        state.failures -= 1;
        return jsonResponse({ error: 'Checkout unavailable.' }, 503);
      }
      return jsonResponse({ cart: state.cart, configuration });
    }
    if (url === '/api/customer/addresses' && method === 'GET') {
      return jsonResponse({ addresses: state.addresses.map((address) => ({ ...address })) });
    }
    if (url === '/api/customer/addresses' && method === 'POST') {
      if (state.addressError) {
        const error = state.addressError;
        state.addressError = null;
        return jsonResponse({ error: error.message }, error.status);
      }
      const address = { ...body, id: 3 };
      delete address.latitude;
      delete address.longitude;
      state.addresses.push(address);
      return jsonResponse({ address }, 201);
    }
    if (url.startsWith('/api/customer/addresses/')) {
      const id = Number(url.split('/').pop());
      if (method === 'DELETE') {
        state.addresses = state.addresses.filter((address) => address.id !== id);
        return jsonResponse({ message: 'Address removed.' });
      }
      if (body.isDefault) {
        state.addresses = state.addresses.map((address) => ({ ...address, isDefault: false }));
      }
      state.addresses = state.addresses.map((address) =>
        address.id === id ? { ...address, ...body } : address,
      );
      return jsonResponse({ address: state.addresses.find((address) => address.id === id) });
    }
    if (url === '/api/customer/cart/items/10' && method === 'DELETE') {
      state.cart = null;
      return jsonResponse({ cart: null });
    }
    if (url === '/api/batches/check') {
      return jsonResponse({
        saver: { willJoinBatch: true, orderCount: 2, closesAt: null },
        estimates: configuration.deliveryEstimates,
        deliveryFees: configuration.deliveryFees,
      });
    }
    if (url === '/api/orders' && method === 'POST') {
      if (options.changePrice) {
        options.changePrice = false;
        state.cart = makeCart('120.00');
        return jsonResponse({ error: 'The order total has changed.' }, 409);
      }
      return jsonResponse(
        {
          order: {
            id: 9,
            orderNumber: 'FD-9',
            restaurant: 'Curry Corner',
            deliveryType: body.deliveryType,
            grandTotal: body.expectedTotal,
            status: 'PLACED',
          },
        },
        201,
      );
    }
    return null;
  });
  return state;
}

describe('delivery workflow improvements', () => {
  beforeEach(() => {
    sessionStorage.clear();
    sessionStorage.setItem('customer-city', 'Delhi');
    document.cookie = 'csrf_access_token=csrf-value; path=/';
    document.cookie = 'csrf_refresh_token=refresh-csrf-value; path=/';
    Object.defineProperty(navigator, 'geolocation', {
      configurable: true,
      value: {
        getCurrentPosition: (success) => success({ coords: { latitude: 26.9, longitude: 75.8 } }),
      },
    });
  });

  it('retries a failed checkout load without showing an empty cart', async () => {
    checkoutSetup({ failures: 1 });
    expect(await screen.findByRole('heading', { name: 'Checkout couldn’t load' })).toBeVisible();
    expect(screen.queryByText(/Your cart is empty/)).not.toBeInTheDocument();
    fireEvent.click(screen.getByRole('button', { name: 'Try again' }));
    expect(await screen.findByText('Paneer Bowl')).toBeVisible();
  });

  it('previews Saver delivery and blocks checkout to another city', async () => {
    checkoutSetup();
    await screen.findByRole('group', { name: 'Saved addresses' });
    expect(selectedSavedAddress()).toBe('1');
    expect(screen.getByText('30–45 minutes')).toBeVisible();
    const summary = screen.getByRole('region', { name: 'Order summary' });
    expect(summary).toHaveTextContent('Delivery fee ₹40.00');
    expect(summary).toHaveTextContent('Total ₹240.00');
    fireEvent.click(screen.getByRole('radio', { name: /Saver/ }));
    expect(await screen.findByText(/can join a nearby Saver batch with 2 orders/)).toBeVisible();
    expect(screen.getByText('30–55 minutes')).toBeVisible();
    expect(summary).toHaveTextContent('Subtotal ₹200.00');
    expect(summary).toHaveTextContent('Delivery fee ₹20.00');
    expect(summary).toHaveTextContent('Total ₹220.00');

    fireEvent.click(screen.getByRole('radio', { name: /Office/ }));
    expect(screen.getByRole('alert')).toHaveTextContent('only delivers within Jaipur');
    expect(screen.getByRole('button', { name: 'Place COD order' })).toBeDisabled();
  });

  it('shows a changed total and requires another confirmation', async () => {
    const state = checkoutSetup({ changePrice: true });
    fireEvent.click(await screen.findByRole('button', { name: 'Place COD order' }));
    expect(await screen.findByText(/The total changed from ₹240.00 to ₹280.00/)).toBeVisible();
    fireEvent.click(screen.getByRole('button', { name: 'Place COD order' }));
    expect(await screen.findByRole('heading', { name: 'Order placed' })).toBeVisible();
    expect(
      state.calls
        .filter((call) => call.url === '/api/orders')
        .map((call) => call.body.expectedTotal),
    ).toEqual(['240.00', '280.00']);
  });

  it('prevents ordering unavailable items and allows removing them', async () => {
    checkoutSetup({ cart: makeCart('100.00', false) });
    expect(await screen.findByText('Currently unavailable')).toBeVisible();
    expect(screen.getByRole('button', { name: 'Place COD order' })).toBeDisabled();
    expect(screen.getByRole('button', { name: 'Increase Paneer Bowl quantity' })).toBeDisabled();
    fireEvent.click(screen.getByRole('button', { name: 'Remove Paneer Bowl from cart' }));
    expect(await screen.findByText(/Your cart is empty/)).toBeVisible();
  });

  it('creates an address in the restaurant city and edits and deletes addresses', async () => {
    const state = checkoutSetup();
    fireEvent.click(await screen.findByRole('button', { name: 'Add address' }));
    expect(screen.getByLabelText('City')).toHaveValue('Jaipur');
    fireEvent.change(screen.getByLabelText('Label'), { target: { value: 'Friend' } });
    fireEvent.change(screen.getByLabelText('Street address'), { target: { value: '4 Lake Road' } });
    expect(screen.getByRole('button', { name: 'Save address' })).toBeEnabled();
    expect(
      screen.queryByText(/OpenStreetMap will look up the address you entered/),
    ).not.toBeInTheDocument();
    fireEvent.click(screen.getByRole('button', { name: 'Use my delivery location' }));
    expect(
      screen.getByText('Your current device location will be used for this delivery.'),
    ).toBeVisible();
    fireEvent.click(screen.getByRole('button', { name: 'Save address' }));
    await waitFor(() => expect(selectedSavedAddress()).toBe('3'));

    fireEvent.click(screen.getByRole('button', { name: 'Edit Friend address' }));
    expect(
      screen.getByText(
        'Your saved delivery details will be kept unless you change the address or capture a new location.',
      ),
    ).toBeVisible();
    fireEvent.change(screen.getByLabelText('Label'), { target: { value: 'Family' } });
    fireEvent.click(screen.getByRole('button', { name: 'Save address' }));
    expect(await screen.findByRole('button', { name: 'Edit Family address' })).toBeVisible();
    const update = state.calls.find((call) => call.method === 'PUT');
    expect(update.body).not.toHaveProperty('latitude');

    fireEvent.click(screen.getByRole('button', { name: 'Edit Family address' }));
    fireEvent.change(screen.getByLabelText('Street address'), {
      target: { value: '5 Lake Road' },
    });
    expect(screen.getByRole('button', { name: 'Save address' })).toBeEnabled();
    fireEvent.click(screen.getByRole('button', { name: 'Save address' }));
    await waitFor(() =>
      expect(state.calls.filter((call) => call.method === 'PUT')).toHaveLength(2),
    );
    const changed = state.calls.filter((call) => call.method === 'PUT')[1];
    expect(changed.body.addressText).toBe('5 Lake Road');
    expect(changed.body).not.toHaveProperty('latitude');
    await waitFor(() => expect(screen.queryByLabelText('Street address')).not.toBeInTheDocument());

    fireEvent.click(screen.getByRole('button', { name: 'Set as default' }));
    await waitFor(() =>
      expect(
        within(screen.getByRole('radio', { name: /Family/ }).closest('label')).getByText(
          'Default address',
        ),
      ).toBeVisible(),
    );

    fireEvent.click(screen.getByRole('button', { name: 'Delete Family address' }));
    fireEvent.click(screen.getByRole('button', { name: 'Yes, delete address' }));
    await waitFor(() => expect(selectedSavedAddress()).toBe('1'));
    expect(state.addresses.map((address) => address.label)).toEqual(['Home', 'Office']);
  });

  it('saves a typed address for another person without using the device location', async () => {
    const state = checkoutSetup();
    const getCurrentPosition = vi.fn((success) =>
      success({ coords: { latitude: 26.9, longitude: 75.8 } }),
    );
    Object.defineProperty(navigator, 'geolocation', {
      configurable: true,
      value: { getCurrentPosition },
    });
    fireEvent.click(await screen.findByRole('button', { name: 'Add address' }));
    fireEvent.change(screen.getByLabelText('Label'), { target: { value: 'Friend' } });
    fireEvent.change(screen.getByLabelText('Street address'), {
      target: { value: 'Unknown place' },
    });
    fireEvent.click(screen.getByRole('button', { name: 'Use my delivery location' }));
    expect(screen.getByRole('button', { name: 'Delivery location captured' })).toBeVisible();

    fireEvent.change(screen.getByLabelText('Street address'), {
      target: { value: '4 Lake Road' },
    });
    expect(screen.getByRole('button', { name: 'Use my delivery location' })).toBeVisible();

    state.addressError = {
      status: 400,
      message:
        'We could not find this delivery address. Add a street name or nearby landmark and try again.',
    };
    fireEvent.click(screen.getByRole('button', { name: 'Save address' }));
    expect(
      await within(screen.getByRole('region', { name: 'Action messages' })).findByText(
        /We could not find this delivery address/,
      ),
    ).toBeVisible();
    expect(screen.getAllByText(/We could not find this delivery address/)).toHaveLength(1);
    expect(screen.getByLabelText('Street address')).toHaveValue('4 Lake Road');

    fireEvent.click(screen.getByRole('button', { name: 'Use my delivery location' }));
    fireEvent.click(screen.getByRole('button', { name: 'Use typed address instead' }));
    state.addressError = {
      status: 503,
      message: 'Address lookup is currently unavailable. Please try again later.',
    };
    fireEvent.click(screen.getByRole('button', { name: 'Save address' }));
    expect(
      (
        await screen.findAllByText(
          'Address lookup is currently unavailable. Please try again later.',
        )
      )[0],
    ).toBeVisible();

    fireEvent.click(screen.getByRole('button', { name: 'Save address' }));
    await waitFor(() => expect(selectedSavedAddress()).toBe('3'));
    const saves = state.calls.filter(
      (call) => call.url === '/api/customer/addresses' && call.method === 'POST',
    );
    expect(saves).toHaveLength(3);
    for (const save of saves) {
      expect(save.body).not.toHaveProperty('latitude');
      expect(save.body).not.toHaveProperty('longitude');
      expect(save.body.addressText).toBe('4 Lake Road');
    }
  });

  it('allows saving a custom address after the device location fails', async () => {
    const state = checkoutSetup({ addresses: [] });
    Object.defineProperty(navigator, 'geolocation', {
      configurable: true,
      value: {
        getCurrentPosition: (success, failure) => failure({ code: 1 }),
      },
    });
    const add = await screen.findByRole('button', { name: 'Add address' });
    const prompt = screen.getByText('Add a delivery address to place your order.');
    expect(prompt.nextElementSibling).toBe(add);
    expect(add.parentElement).toHaveClass('address-actions-empty');

    fireEvent.click(add);
    fireEvent.change(screen.getByLabelText('Label'), { target: { value: '3-A-7' } });
    fireEvent.change(screen.getByLabelText('Street address'), {
      target: { value: 'Multi Story Gandhi Nagar' },
    });
    fireEvent.click(screen.getByRole('button', { name: 'Use my delivery location' }));
    const message =
      'Your current location could not be captured. You can still save the typed address.';
    expect(
      await within(screen.getByRole('region', { name: 'Action messages' })).findByText(message),
    ).toBeVisible();
    expect(screen.getAllByText(message)).toHaveLength(1);

    fireEvent.click(screen.getByRole('button', { name: 'Save address' }));
    await waitFor(() => expect(selectedSavedAddress()).toBe('3'));
    const save = state.calls.find(
      (call) => call.url === '/api/customer/addresses' && call.method === 'POST',
    );
    expect(save.body).toMatchObject({
      label: '3-A-7',
      addressText: 'Multi Story Gandhi Nagar',
      city: 'Jaipur',
    });
    expect(save.body).not.toHaveProperty('latitude');
    expect(screen.getByRole('button', { name: 'Place COD order' })).toBeEnabled();
  });

  describe('Google Maps delivery addresses', () => {
    let mapEvents;

    beforeEach(() => {
      mapEvents = {};
      class LatLng {
        constructor(lat, lng) {
          this.latitude = lat;
          this.longitude = lng;
        }
        lat() {
          return this.latitude;
        }
        lng() {
          return this.longitude;
        }
      }
      class OverlayView {
        setMap(map) {
          if (map) {
            this.onAdd();
            this.draw();
          } else {
            this.onRemove();
          }
        }
        getPanes() {
          return { overlayMouseTarget: mapEvents.container };
        }
        getProjection() {
          return {
            fromLatLngToDivPixel: (point) => ({ x: point.lng() * 10, y: point.lat() * 10 }),
            fromDivPixelToLatLng: (point) => new LatLng(point.y / 10, point.x / 10),
          };
        }
      }
      window.google = {
        maps: {
          LatLng,
          Point: class {
            constructor(x, y) {
              this.x = x;
              this.y = y;
            }
          },
          OverlayView,
          Map: class {
            constructor(container) {
              mapEvents.container = container;
            }
            addListener(name, callback) {
              mapEvents[name] = callback;
              return { remove() {} };
            }
            getBounds() {
              return { contains: () => true };
            }
            getZoom() {
              return 17;
            }
            getCenter() {
              return new LatLng(26.9, 75.8);
            }
            setCenter() {}
            setZoom() {}
            panTo() {}
          },
        },
      };
      return () => {
        delete window.google;
      };
    });

    function googleHandler(url, method, body) {
      if (url.endsWith('/config')) {
        return jsonResponse({ enabled: true, browserKey: 'browser-test-key', mapId: '' });
      }
      if (url.endsWith('/suggestions')) {
        return jsonResponse({
          suggestions: [
            {
              placeId: 'place_123',
              mainText: 'Multi Story Gandhi Nagar',
              secondaryText: 'Jaipur, Rajasthan',
            },
          ],
        });
      }
      if (url.endsWith('/place')) {
        return jsonResponse({
          place: {
            addressText: 'Multi Story Gandhi Nagar, Gandhi Nagar',
            city: 'Jaipur',
            stateProvince: 'Rajasthan',
            latitude: 26.885,
            longitude: 75.805,
          },
        });
      }
      if (url.endsWith('/locate')) {
        return jsonResponse({
          location: { latitude: 26.9124, longitude: 75.7873 },
          selected: Boolean(body.addressId),
          saved: Boolean(body.addressId),
        });
      }
      return null;
    }

    it('selects a suggestion, adjusts the pin, and saves the address', async () => {
      const state = checkoutSetup({ googleMaps: googleHandler });
      fireEvent.click(await screen.findByRole('button', { name: 'Add address' }));
      await screen.findByRole('button', { name: 'Choose on map' });
      fireEvent.change(screen.getByLabelText('Label'), { target: { value: 'Friend' } });
      const input = screen.getByRole('combobox', { name: 'Street address' });
      fireEvent.change(input, { target: { value: 'Multi Story Gandhi Nagar' } });
      await screen.findByRole('option', { name: /Multi Story Gandhi Nagar/ });
      fireEvent.keyDown(input, { key: 'ArrowDown' });
      fireEvent.keyDown(input, { key: 'Enter' });

      const pin = await screen.findByRole('button', { name: /Delivery location pin/ });
      expect(input).toHaveValue('Multi Story Gandhi Nagar, Gandhi Nagar');
      fireEvent.keyDown(pin, { key: 'ArrowUp' });
      fireEvent.change(input, {
        target: { value: '3-A-7, Multi Story Gandhi Nagar, Gandhi Nagar' },
      });
      fireEvent.click(screen.getByRole('button', { name: 'Save address' }));
      await waitFor(() => expect(selectedSavedAddress()).toBe('3'));
      const save = state.calls.find(
        (call) => call.url === '/api/customer/addresses' && call.method === 'POST',
      );
      expect(save.body.addressText).toBe('3-A-7, Multi Story Gandhi Nagar, Gandhi Nagar');
      expect(save.body.latitude).toBeCloseTo(26.8851);
      expect(save.body.longitude).toBeCloseTo(75.805);
    });

    it('opens the map when a typed address cannot be found', async () => {
      const state = checkoutSetup({ googleMaps: googleHandler });
      fireEvent.click(await screen.findByRole('button', { name: 'Add address' }));
      await screen.findByRole('button', { name: 'Choose on map' });
      fireEvent.change(screen.getByLabelText('Label'), { target: { value: 'Friend' } });
      fireEvent.change(screen.getByLabelText('Street address'), {
        target: { value: 'Unknown building' },
      });
      state.addressError = {
        status: 400,
        message:
          'We could not find this delivery address. Select a suggestion or choose a location on the map.',
      };
      fireEvent.click(screen.getByRole('button', { name: 'Save address' }));
      expect(
        await screen.findByText('Click the map to place a pin at the delivery location.'),
      ).toBeVisible();
      await waitFor(() => expect(mapEvents.click).toBeTypeOf('function'));
      act(() => {
        mapEvents.click({ latLng: { lat: () => 26.88, lng: () => 75.81 } });
      });
      fireEvent.click(screen.getByRole('button', { name: 'Save address' }));
      await waitFor(() => expect(selectedSavedAddress()).toBe('3'));
      const saves = state.calls.filter(
        (call) => call.url === '/api/customer/addresses' && call.method === 'POST',
      );
      expect(saves[0].body).not.toHaveProperty('latitude');
      expect(saves[1].body).toMatchObject({
        addressText: 'Unknown building',
        latitude: 26.88,
        longitude: 75.81,
      });
    });

    it('shows the saved pin when editing and clears it when the city changes', async () => {
      const state = checkoutSetup({ googleMaps: googleHandler });
      fireEvent.click(await screen.findByRole('button', { name: 'Edit Home address' }));
      fireEvent.click(await screen.findByRole('button', { name: 'Choose on map' }));
      await screen.findByRole('button', { name: /Delivery location pin/ });
      const locate = state.calls.find((call) => call.url === '/api/customer/maps/locate');
      expect(locate.body.addressId).toBe(1);

      fireEvent.change(screen.getByLabelText('City'), { target: { value: 'Delhi' } });
      expect(
        screen.queryByRole('region', { name: 'Delivery location map' }),
      ).not.toBeInTheDocument();
      fireEvent.change(screen.getByLabelText('State / province'), { target: { value: 'Delhi' } });
      fireEvent.click(screen.getByRole('button', { name: 'Save address' }));
      await waitFor(() => expect(state.calls.some((call) => call.method === 'PUT')).toBe(true));
      expect(state.calls.find((call) => call.method === 'PUT').body).not.toHaveProperty('latitude');
    });

    it('shows a search error and allows saving the typed address', async () => {
      const state = checkoutSetup({
        googleMaps: (url, method, body) =>
          url.endsWith('/suggestions')
            ? jsonResponse(
                { error: 'Address lookup is currently unavailable. Please try again later.' },
                503,
              )
            : googleHandler(url, method, body),
      });
      fireEvent.click(await screen.findByRole('button', { name: 'Add address' }));
      await screen.findByRole('button', { name: 'Choose on map' });
      fireEvent.change(screen.getByLabelText('Label'), { target: { value: 'Friend' } });
      fireEvent.change(screen.getByLabelText('Street address'), {
        target: { value: 'MI Road' },
      });
      expect(
        await screen.findByText('Address lookup is currently unavailable. Please try again later.'),
      ).toBeVisible();
      fireEvent.click(screen.getByRole('button', { name: 'Save address' }));
      await waitFor(() => expect(selectedSavedAddress()).toBe('3'));
      const save = state.calls.find(
        (call) => call.url === '/api/customer/addresses' && call.method === 'POST',
      );
      expect(save.body).not.toHaveProperty('latitude');
    });
  });

  it('searches restaurants and keeps the search across result pages', async () => {
    const requests = [];
    setup('CUSTOMER', '/', (url) => {
      if (!url.startsWith('/api/restaurants?')) return null;
      const params = new URL(url, window.location.origin).searchParams;
      requests.push(params);
      const query = params.get('q');
      if (query === 'nothing') {
        return jsonResponse({ restaurants: [], pagination: { hasMore: false } });
      }
      const second = params.get('offset') !== '0';
      return jsonResponse({
        restaurants: [
          {
            id: second ? 2 : 1,
            name: second ? 'Second Kitchen' : query ? 'Paneer Kitchen' : 'Curry Corner',
            city: 'Delhi',
            stateProvince: 'Delhi',
          },
        ],
        pagination: { hasMore: Boolean(query) && !second },
      });
    });
    expect(await screen.findByText('Curry Corner')).toBeVisible();
    fireEvent.change(screen.getByLabelText('Search restaurants or dishes'), {
      target: { value: ' paneer ' },
    });
    fireEvent.click(screen.getByRole('button', { name: 'Search' }));
    expect(await screen.findByText('Paneer Kitchen')).toBeVisible();
    fireEvent.click(screen.getByRole('button', { name: 'Load more restaurants' }));
    expect(await screen.findByText('Second Kitchen')).toBeVisible();
    expect(requests.at(-1).get('q')).toBe('paneer');
    expect(requests.at(-1).get('city')).toBe('Delhi');

    fireEvent.change(screen.getByLabelText('Search restaurants or dishes'), {
      target: { value: 'nothing' },
    });
    fireEvent.click(screen.getByRole('button', { name: 'Search' }));
    expect(await screen.findByText(/No restaurants or dishes match/)).toBeVisible();
    fireEvent.click(screen.getByRole('button', { name: 'Clear' }));
    expect(await screen.findByText('Curry Corner')).toBeVisible();
  });

  it('pages through customer orders', async () => {
    setup('CUSTOMER', '/orders', (url) => {
      if (!url.startsWith('/api/orders?')) return null;
      const older = url.includes('offset=20');
      return jsonResponse({
        orders: [
          {
            id: older ? 1 : 2,
            orderNumber: older ? 'FD-OLD' : 'FD-NEW',
            restaurant: older ? 'Old Kitchen' : 'New Kitchen',
            deliveryType: 'EXPRESS',
            status: 'DELIVERED',
            grandTotal: '100.00',
          },
        ],
        pagination: { limit: 20, offset: older ? 20 : 0, hasMore: !older },
      });
    });
    expect(await screen.findByText('New Kitchen')).toBeVisible();
    fireEvent.click(screen.getByRole('button', { name: 'Older orders' }));
    expect(await screen.findByText('Old Kitchen')).toBeVisible();
    expect(screen.queryByText('New Kitchen')).not.toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Older orders' })).toBeDisabled();
    fireEvent.click(screen.getByRole('button', { name: 'Newer orders' }));
    expect(await screen.findByText('New Kitchen')).toBeVisible();
  });

  it('redirects to sign in when the session expires', async () => {
    let expired = false;
    setup('CUSTOMER', '/orders', (url) => {
      if (url === '/api/auth/refresh') return jsonResponse({ error: 'Expired.' }, 401);
      if (url.startsWith('/api/orders?')) {
        return expired
          ? jsonResponse({ error: 'Authentication required.' }, 401)
          : jsonResponse({ orders: [], pagination: { hasMore: false } });
      }
      return null;
    });
    expect(await screen.findByRole('heading', { name: 'No orders yet' })).toBeVisible();
    expired = true;
    fireEvent.click(screen.getByRole('button', { name: 'Refresh orders' }));
    expect(await screen.findByRole('heading', { name: 'Sign in' })).toBeVisible();
    expect(screen.getByText('Your session has expired. Please sign in again.')).toBeVisible();
  });

  it('signs out using the refresh CSRF token after the access cookie expires', async () => {
    let csrf;
    setup('RIDER', '/', (url) => {
      if (url === '/api/rider/availability') return jsonResponse({ available: false });
      if (url === '/api/trips/available') return jsonResponse({ trips: [] });
      if (url === '/api/trips/current') return jsonResponse({ trip: null });
      if (url === '/api/auth/logout') {
        const call = globalThis.fetch.mock.calls.find(([path]) => path === '/api/auth/logout');
        csrf = call[1].headers.get('X-CSRF-TOKEN');
        return jsonResponse({ message: 'Logged out.' });
      }
      return null;
    });
    fireEvent.click(await screen.findByRole('button', { name: /Account menu/ }));
    const signOut = await screen.findByRole('menuitem', { name: 'Sign out' });
    document.cookie = 'csrf_access_token=; expires=Thu, 01 Jan 1970 00:00:00 GMT; path=/';
    fireEvent.click(signOut);
    expect(await screen.findByRole('heading', { name: 'Sign in' })).toBeVisible();
    expect(csrf).toBe('refresh-csrf-value');
  });

  it('preserves other price drafts and manages restaurant menu items', async () => {
    let items = [
      { id: 10, name: 'Dosa', description: '', price: '90.00', available: true },
      { id: 11, name: 'Idli', description: '', price: '50.00', available: true },
    ];
    setup('RESTAURANT', '/', (url, method, body) => {
      if (url === '/api/restaurant/orders') return jsonResponse({ orders: [] });
      if (url === '/api/restaurant/menu') {
        return jsonResponse({
          restaurants: [{ id: 1, name: 'Curry Corner', items: items.map((item) => ({ ...item })) }],
        });
      }
      if (url.startsWith('/api/restaurant/menu-items/')) {
        const id = Number(url.split('/').pop());
        if (method === 'DELETE') {
          items = items.filter((item) => item.id !== id);
          return jsonResponse({ message: 'Removed.' });
        }
        items = items.map((item) => {
          if (item.id !== id) return item;
          const changes = { ...body };
          if (changes.price !== undefined) changes.price = Number(changes.price).toFixed(2);
          return { ...item, ...changes };
        });
        return jsonResponse({ item: items.find((item) => item.id === id) });
      }
      return null;
    });

    const dosa = (await screen.findByText('Dosa')).closest('li');
    const idli = screen.getByText('Idli').closest('li');
    fireEvent.change(within(dosa).getByLabelText('Price'), { target: { value: '95' } });
    fireEvent.change(within(idli).getByLabelText('Price'), { target: { value: '55' } });
    fireEvent.click(screen.getByRole('button', { name: 'Save price: Dosa' }));
    await waitFor(() => expect(within(dosa).getByLabelText('Price')).toHaveValue(95));
    await waitFor(() =>
      expect(screen.getByRole('button', { name: 'Save price: Dosa' })).toBeDisabled(),
    );
    expect(within(idli).getByLabelText('Price')).toHaveValue(55);

    fireEvent.click(screen.getByRole('button', { name: 'Mark sold out: Dosa' }));
    expect(await screen.findByRole('button', { name: 'Mark available: Dosa' })).toBeVisible();
    fireEvent.click(screen.getByRole('button', { name: 'Edit details: Dosa' }));
    const editor = within(dosa);
    fireEvent.change(editor.getByLabelText('Item name'), { target: { value: 'Masala Dosa' } });
    fireEvent.click(editor.getByRole('button', { name: 'Save details' }));
    expect(await screen.findByText('Masala Dosa')).toBeVisible();

    fireEvent.click(screen.getByRole('button', { name: 'Remove: Idli' }));
    fireEvent.click(screen.getByRole('button', { name: 'Remove item' }));
    await waitFor(() => expect(screen.queryByText('Idli')).not.toBeInTheDocument());
  });

  it('updates a restaurant batch and loads restaurant history on demand', async () => {
    let status = 'PLACED';
    let historyRequests = 0;
    const trip = { id: 4, status: 'CLOSED', deliveryType: 'SAVER', closesAt: null, orderCount: 2 };
    setup('RESTAURANT', '/', (url, method, body) => {
      if (url === '/api/restaurant/menu') return jsonResponse({ restaurants: [] });
      if (url === '/api/restaurant/orders') {
        return jsonResponse({
          orders: [1, 2].map((id) => ({
            id,
            orderNumber: `FD-${id}`,
            restaurant: 'Curry Corner',
            deliveryType: 'SAVER',
            deliveryCity: 'Jaipur',
            deliveryAddress: '12 Main Road',
            placedAt: '2026-12-27T06:00:00Z',
            status,
            items: [],
            grandTotal: '120.00',
            trip,
          })),
        });
      }
      if (url === '/api/restaurant/trips/4/status' && method === 'PATCH') {
        status = body.status;
        return jsonResponse({ message: 'Updated.' });
      }
      if (url === '/api/restaurant/orders/history') {
        historyRequests += 1;
        if (historyRequests === 1) return jsonResponse({ error: 'Unavailable.' }, 503);
        return jsonResponse({
          orders: [
            {
              id: 8,
              orderNumber: 'FD-8',
              deliveryType: 'EXPRESS',
              status: 'DELIVERED',
              grandTotal: '150.00',
            },
          ],
        });
      }
      return null;
    });

    fireEvent.click(await screen.findByRole('button', { name: 'Accept all orders' }));
    fireEvent.click(await screen.findByRole('button', { name: 'Start preparing all orders' }));
    await waitFor(() => expect(status).toBe('PREPARING'));
    expect(historyRequests).toBe(0);

    const history = screen.getByRole('region', { name: 'Order history' });
    fireEvent.click(within(history).getByText('Order history'));
    expect(await within(history).findByRole('alert')).toHaveTextContent(
      'couldn’t load your history',
    );
    fireEvent.click(within(history).getByRole('button', { name: 'Refresh history' }));
    expect(await within(history).findByText('Order FD-8')).toBeVisible();
  });

  it('shows the rider pickup location and confirms delivery before completing a trip', async () => {
    let current = {
      id: 5,
      status: 'IN_PROGRESS',
      deliveryType: 'EXPRESS',
      restaurant: 'Curry Corner',
      restaurantAddress: '1 Restaurant Road',
      restaurantCity: 'Jaipur',
      orders: [
        {
          id: 7,
          orderNumber: 'FD-7',
          status: 'OUT_FOR_DELIVERY',
          deliveryAddress: '12 Main Road',
          deliveryCity: 'Jaipur',
          grandTotal: '140.00',
        },
      ],
    };
    let deliveries = 0;
    setup('RIDER', '/', (url) => {
      if (url === '/api/rider/availability') return jsonResponse({ available: false });
      if (url === '/api/trips/available') return jsonResponse({ trips: [] });
      if (url === '/api/trips/current') return jsonResponse({ trip: current });
      if (url === '/api/trips/5/deliver') {
        deliveries += 1;
        current = null;
        return jsonResponse({ trip: { id: 5, status: 'COMPLETED' } });
      }
      return null;
    });
    expect(await screen.findByText('Pickup: 1 Restaurant Road, Jaipur')).toBeVisible();
    fireEvent.click(screen.getByRole('button', { name: /Deliver next order/ }));
    expect(deliveries).toBe(0);
    fireEvent.click(screen.getByRole('button', { name: 'Confirm delivery and cash' }));
    const completed = await screen.findByRole('region', { name: 'Trip completed' });
    expect(completed).toHaveTextContent('Cash collected: ₹140.00');
    expect(deliveries).toBe(1);
  });

  it('lets an administrator retry loading applications after an error', async () => {
    let requests = 0;
    setup('ADMIN', '/', (url) => {
      if (!url.startsWith('/api/auth/applications')) return null;
      requests += 1;
      return requests === 1
        ? jsonResponse({ error: 'Applications unavailable.' }, 503)
        : jsonResponse({ applications: [], hasMore: false });
    });
    expect(await screen.findByRole('alert')).toHaveTextContent(
      'Food Delivery is temporarily unavailable. Please try again in a few moments.',
    );
    expect(screen.queryByText('There are no pending applications.')).not.toBeInTheDocument();
    fireEvent.click(screen.getByRole('button', { name: 'Try again' }));
    expect(await screen.findByText('There are no pending applications.')).toBeVisible();
  });
});
