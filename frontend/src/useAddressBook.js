import { useCallback, useRef, useState } from 'react';
import {
  createCustomerAddress,
  deleteCustomerAddress,
  getCustomerAddresses,
  updateCustomerAddress,
} from './api.js';
import { showFeedback } from './feedback.js';

function sameCity(address, restaurant) {
  const normalize = (value) =>
    String(value || '')
      .trim()
      .toLowerCase();
  if (normalize(address.city) !== normalize(restaurant.city)) return false;
  if (address.stateProvince && restaurant.stateProvince) {
    return normalize(address.stateProvince) === normalize(restaurant.stateProvince);
  }
  return true;
}

function showAddressError(error) {
  if (!error?.notified) {
    showFeedback(
      'error',
      'Address request failed',
      error?.message || 'Something went wrong. Please try again.',
    );
  }
}

const EMPTY_ADDRESS_FORM = { label: '', addressText: '', city: '', stateProvince: '' };

function addressLocationChanged(address, form) {
  return Boolean(
    address &&
    (form.addressText.trim() !== address.addressText ||
      (form.city || '').trim() !== address.city ||
      form.stateProvince.trim() !== (address.stateProvince || '')),
  );
}

export function useAddressBook({ cart, selectedCity, setBusy, setError }) {
  const [addresses, setAddresses] = useState([]);
  const [addressId, setAddressId] = useState('');
  const [form, setForm] = useState({ label: '', addressText: '', stateProvince: '' });
  const [location, setLocation] = useState(null);
  const [locationSource, setLocationSource] = useState(null);
  const [mapRequest, setMapRequest] = useState(0);
  const [isAddressFormOpen, setIsAddressFormOpen] = useState(false);
  const [editingAddressId, setEditingAddressId] = useState(null);

  const selectedAddress = addresses.find((address) => String(address.id) === String(addressId));
  const cityMismatch = Boolean(
    cart && selectedAddress && cart.restaurant.city && !sameCity(selectedAddress, cart.restaurant),
  );
  const editingAddress = addresses.find((address) => address.id === editingAddressId);
  const editingLocationChanged = addressLocationChanged(editingAddress, form);

  const loadAddresses = useCallback((loadedAddresses, loadedCart) => {
    setAddresses(loadedAddresses);
    setAddressId((current) => {
      if (current && loadedAddresses.some((a) => String(a.id) === current)) {
        return current;
      }
      const restaurant = loadedCart?.restaurant;
      const matching = restaurant
        ? loadedAddresses.filter((address) => sameCity(address, restaurant))
        : loadedAddresses;
      const candidates = matching.length > 0 ? matching : loadedAddresses;
      return String(candidates.find((address) => address.isDefault)?.id || candidates[0]?.id || '');
    });
  }, []);

  const locationRequest = useRef(0);

  function clearLocation() {
    locationRequest.current += 1;
    setLocation(null);
    setLocationSource(null);
  }

  function changeForm(nextForm) {
    const changed = ['addressText', 'city', 'stateProvince'].some(
      (field) => (form[field] || '') !== (nextForm[field] || ''),
    );
    const cityChanged = ['city', 'stateProvince'].some(
      (field) => (form[field] || '') !== (nextForm[field] || ''),
    );
    if (changed) {
      // Keep a selected map pin when the customer adds details such as a flat number.
      if (locationSource === 'map' && !cityChanged) {
        locationRequest.current += 1;
      } else {
        clearLocation();
      }
    }
    setForm(nextForm);
  }

  function selectMapLocation(nextLocation) {
    locationRequest.current += 1;
    setLocation({
      latitude: nextLocation.latitude,
      longitude: nextLocation.longitude,
      ...(nextLocation.locationPrecision
        ? { locationPrecision: nextLocation.locationPrecision }
        : {}),
    });
    setLocationSource('map');
    setError('');
  }

  function selectPlace(place) {
    setForm((current) => ({
      ...current,
      addressText: place.addressText,
      city: place.city,
      stateProvince: place.stateProvince,
    }));
    selectMapLocation(place);
  }

  function captureLocation() {
    setError('');
    if (!navigator.geolocation) {
      showFeedback(
        'error',
        'Location unavailable',
        'This browser cannot capture a location. You can still save the typed address.',
      );
      return;
    }
    locationRequest.current += 1;
    const requestId = locationRequest.current;
    navigator.geolocation.getCurrentPosition(
      ({ coords }) => {
        if (requestId === locationRequest.current) {
          setLocation({
            latitude: coords.latitude,
            longitude: coords.longitude,
            ...(typeof coords.accuracy === 'number' && coords.accuracy > 300
              ? { locationPrecision: 'APPROXIMATE' }
              : {}),
          });
          setLocationSource('device');
        }
      },
      () => {
        if (requestId === locationRequest.current) {
          showFeedback(
            'error',
            'Location unavailable',
            'Your current location could not be captured. You can still save the typed address.',
          );
        }
      },
      { enableHighAccuracy: true, timeout: 15000, maximumAge: 0 },
    );
  }

  function closeAddressForm() {
    setIsAddressFormOpen(false);
    setEditingAddressId(null);
    setForm(EMPTY_ADDRESS_FORM);
    clearLocation();
  }

  function openNewAddress() {
    setError('');
    setEditingAddressId(null);
    setForm({
      ...EMPTY_ADDRESS_FORM,
      city: cart?.restaurant?.city || selectedCity,
      stateProvince: cart?.restaurant?.stateProvince || '',
    });
    clearLocation();
    setIsAddressFormOpen(true);
  }

  function editAddress(address) {
    setEditingAddressId(address.id);
    setForm({
      label: address.label,
      addressText: address.addressText,
      city: address.city,
      stateProvince: address.stateProvince || '',
    });
    clearLocation();
    setIsAddressFormOpen(true);
    setError('');
  }

  async function refreshAddresses(preferredId) {
    const response = await getCustomerAddresses();
    setAddresses(response.addresses);
    const preferred = response.addresses.find(
      (address) => String(address.id) === String(preferredId),
    );
    setAddressId(
      String(
        preferred?.id ||
          response.addresses.find((address) => address.isDefault)?.id ||
          response.addresses[0]?.id ||
          '',
      ),
    );
  }

  async function saveAddress(event) {
    event.preventDefault();
    const editing = addresses.find((address) => address.id === editingAddressId);
    setBusy(true);
    setError('');
    try {
      const payload = {
        ...form,
        city: form.city || cart?.restaurant?.city || selectedCity,
        ...(location || {}),
        isDefault: editing ? Boolean(editing.isDefault) : addresses.length === 0,
      };
      const response = editing
        ? await updateCustomerAddress(editing.id, payload)
        : await createCustomerAddress(payload);
      setAddresses((current) =>
        editing
          ? current.map((address) => (address.id === editing.id ? response.address : address))
          : [...current, response.address],
      );
      setAddressId(String(response.address.id));
      closeAddressForm();
      setError('');
    } catch (saveError) {
      showAddressError(saveError);
      if (
        [
          'We could not find this delivery address. Select a suggestion or choose a location on the map.',
          'Address lookup is currently unavailable. Please try again later.',
        ].includes(saveError.message)
      ) {
        setMapRequest((current) => current + 1);
      }
    } finally {
      setBusy(false);
    }
  }

  async function refreshAddressLocation(address) {
    setBusy(true);
    setError('');
    try {
      const response = await updateCustomerAddress(address.id, {
        label: address.label,
        addressText: address.addressText,
        city: address.city,
        stateProvince: address.stateProvince,
        isDefault: Boolean(address.isDefault),
        refreshLocation: true,
      });
      setAddresses((current) =>
        current.map((entry) => (entry.id === address.id ? response.address : entry)),
      );
    } catch (refreshError) {
      showAddressError(refreshError);
    } finally {
      setBusy(false);
    }
  }

  async function removeAddress(address) {
    setBusy(true);
    setError('');
    try {
      await deleteCustomerAddress(address.id);
      await refreshAddresses(null);
      if (editingAddressId === address.id) closeAddressForm();
    } catch (removeError) {
      showAddressError(removeError);
    } finally {
      setBusy(false);
    }
  }

  async function makeDefaultAddress(address) {
    setBusy(true);
    setError('');
    try {
      await updateCustomerAddress(address.id, {
        label: address.label,
        addressText: address.addressText,
        city: address.city,
        stateProvince: address.stateProvince,
        isDefault: true,
      });
      await refreshAddresses(address.id);
    } catch (defaultError) {
      showAddressError(defaultError);
    } finally {
      setBusy(false);
    }
  }

  function clearAddressSelection() {
    setAddressId('');
  }

  return {
    addresses,
    addressId,
    setAddressId,
    selectedAddress,
    cityMismatch,
    form,
    setForm: changeForm,
    location,
    locationSource,
    mapRequest,
    selectMapLocation,
    selectPlace,
    clearLocation,
    isAddressFormOpen,
    editingAddressId,
    editingLocationChanged,
    loadAddresses,
    clearAddressSelection,
    captureLocation,
    closeAddressForm,
    openNewAddress,
    editAddress,
    saveAddress,
    removeAddress,
    refreshAddressLocation,
    makeDefaultAddress,
  };
}
