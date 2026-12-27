import { useCallback, useState } from 'react';
import {
  createCustomerAddress,
  deleteCustomerAddress,
  getCustomerAddresses,
  updateCustomerAddress,
} from './api.js';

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

  function captureLocation() {
    setError('');
    if (!navigator.geolocation) {
      setError('This browser cannot capture a delivery location.');
      return;
    }
    navigator.geolocation.getCurrentPosition(
      ({ coords }) => setLocation({ latitude: coords.latitude, longitude: coords.longitude }),
      () =>
        setError(
          'Location access is needed to save a delivery address. Allow location access and try again.',
        ),
      { enableHighAccuracy: true, timeout: 15000, maximumAge: 0 },
    );
  }

  function closeAddressForm() {
    setIsAddressFormOpen(false);
    setEditingAddressId(null);
    setForm(EMPTY_ADDRESS_FORM);
    setLocation(null);
  }

  function openNewAddress() {
    setEditingAddressId(null);
    setForm({
      ...EMPTY_ADDRESS_FORM,
      city: cart?.restaurant?.city || selectedCity,
      stateProvince: cart?.restaurant?.stateProvince || '',
    });
    setLocation(null);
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
    setLocation(null);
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
    const locationChanged = addressLocationChanged(editing, form);
    if (!location && (!editing || locationChanged)) {
      setError('Capture your delivery location before saving the address.');
      return;
    }
    setBusy(true);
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
      setError(saveError.message);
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
      setError(removeError.message);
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
      setError(defaultError.message);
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
    setForm,
    location,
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
    makeDefaultAddress,
  };
}
