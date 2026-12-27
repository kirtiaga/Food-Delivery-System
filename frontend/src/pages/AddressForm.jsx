import { useEffect, useRef, useState } from 'react';
import {
  getAddressPlace,
  getAddressSuggestions,
  getMapsConfig,
  locateDeliveryAddress,
} from '../api.js';
import { createSessionToken } from '../googleMaps.js';
import { DeliveryMap } from './DeliveryMap.jsx';
import './address-map.css';

export function AddressForm({
  form,
  setForm,
  location,
  locationSource,
  mapRequest = 0,
  editingAddressId,
  editingLocationChanged,
  busy,
  onSubmit,
  onCaptureLocation,
  onClearLocation,
  onSelectPlace,
  onSelectMapLocation,
}) {
  const [maps, setMaps] = useState(null);
  const [search, setSearch] = useState(null);
  const [suggestions, setSuggestions] = useState([]);
  const [activeSuggestion, setActiveSuggestion] = useState(-1);
  const [searchStatus, setSearchStatus] = useState('');
  const [searchError, setSearchError] = useState('');
  const [pending, setPending] = useState(false);
  const [mapCenter, setMapCenter] = useState(null);
  const session = useRef(null);
  const operation = useRef(0);
  const latest = useRef(null);
  const handledMapRequest = useRef(mapRequest);

  useEffect(() => {
    latest.current = { form, location, editingAddressId };
  });

  useEffect(() => {
    let active = true;
    getMapsConfig()
      .then((config) => {
        if (active && config?.enabled) setMaps(config);
      })
      .catch(() => {
        // Saving a typed address remains available if map settings cannot be loaded.
      });
    return () => {
      active = false;
      operation.current += 1;
    };
  }, []);

  const city = form.city || '';
  const stateProvince = form.stateProvince || '';

  useEffect(() => {
    if (!maps || search === null) return undefined;
    const query = search.trim();
    if (query.length < 3) return undefined;
    let active = true;
    const timer = window.setTimeout(() => {
      if (!session.current) session.current = createSessionToken();
      setSearchStatus('loading');
      getAddressSuggestions({
        input: query,
        city,
        stateProvince,
        sessionToken: session.current,
      })
        .then((response) => {
          if (!active) return;
          setSuggestions(response.suggestions || []);
          setActiveSuggestion(-1);
          setSearchStatus(response.suggestions?.length ? 'results' : 'empty');
        })
        .catch((error) => {
          if (!active) return;
          setSuggestions([]);
          setSearchStatus('');
          setSearchError(error.message);
        });
    }, 350);
    return () => {
      active = false;
      window.clearTimeout(timer);
    };
  }, [maps, search, city, stateProvince]);

  function dismissSuggestions() {
    setSearch(null);
    setSuggestions([]);
    setActiveSuggestion(-1);
    setSearchStatus('');
    setSearchError('');
  }

  function invalidatePending() {
    operation.current += 1;
    setPending(false);
  }

  function updateForm(field, value) {
    setForm({ ...form, [field]: value });
    if (field === 'label') return;
    invalidatePending();
    if (field === 'addressText') {
      setSearch(value);
      setSuggestions([]);
      setActiveSuggestion(-1);
      setSearchStatus('');
      setSearchError('');
    } else {
      dismissSuggestions();
      setMapCenter(null);
    }
  }

  async function chooseSuggestion(suggestion) {
    if (busy) return;
    const requestId = ++operation.current;
    if (!session.current) session.current = createSessionToken();
    dismissSuggestions();
    setPending(true);
    try {
      const response = await getAddressPlace({
        placeId: suggestion.placeId,
        sessionToken: session.current,
        city,
        stateProvince,
      });
      if (requestId !== operation.current) return;
      const place = response.place;
      onSelectPlace(place);
      setMapCenter({ latitude: place.latitude, longitude: place.longitude });
      session.current = null;
    } catch (error) {
      if (requestId === operation.current) setSearchError(error.message);
    } finally {
      if (requestId === operation.current) setPending(false);
    }
  }

  async function openMap() {
    if (!maps) return;
    dismissSuggestions();
    const current = latest.current;
    if (current.location) {
      setMapCenter({ ...current.location });
      return;
    }
    const requestId = ++operation.current;
    setPending(true);
    try {
      const response = await locateDeliveryAddress({
        addressText: current.form.addressText,
        city: current.form.city || '',
        stateProvince: current.form.stateProvince || '',
        ...(current.editingAddressId !== null ? { addressId: current.editingAddressId } : {}),
      });
      if (requestId !== operation.current) return;
      setMapCenter({ ...response.location, country: Boolean(response.country) });
      if (response.selected) onSelectMapLocation(response.location);
    } catch (error) {
      if (requestId !== operation.current) return;
      setSearchError(error.message);
    } finally {
      if (requestId === operation.current) setPending(false);
    }
  }

  const openMapRef = useRef(openMap);
  useEffect(() => {
    openMapRef.current = openMap;
  });
  useEffect(() => {
    if (mapRequest !== handledMapRequest.current) {
      handledMapRequest.current = mapRequest;
      if (maps) openMapRef.current();
    }
  }, [mapRequest, maps]);

  function onAddressKeyDown(event) {
    if (!maps) return;
    if (event.key === 'ArrowDown' && suggestions.length) {
      event.preventDefault();
      setActiveSuggestion((current) => (current + 1) % suggestions.length);
    } else if (event.key === 'ArrowUp' && suggestions.length) {
      event.preventDefault();
      setActiveSuggestion((current) => (current <= 0 ? suggestions.length - 1 : current - 1));
    } else if (event.key === 'Enter' && activeSuggestion >= 0 && suggestions[activeSuggestion]) {
      event.preventDefault();
      chooseSuggestion(suggestions[activeSuggestion]);
    } else if (event.key === 'Escape' && (suggestions.length || searchStatus)) {
      event.preventDefault();
      dismissSuggestions();
    }
  }

  const disabled = busy || pending;
  const displayedLocation = location;
  let locationHint = '';
  if (location?.locationPrecision === 'APPROXIMATE') {
    locationHint =
      'This map location is approximate. Move the pin to your delivery entrance or save to let the rider use your written address.';
  } else if (location) {
    locationHint =
      locationSource === 'map'
        ? 'The pin on the map will be used for this delivery. You can add your house or flat number to the street address.'
        : 'Your current device location will be used for this delivery.';
  } else if (editingAddressId !== null && !editingLocationChanged) {
    locationHint =
      'Your saved delivery details will be kept unless you change the address or capture a new location.';
  } else if (maps) {
    locationHint =
      'Select a Google Maps suggestion, choose a location on the map, or save to let Google Maps look up the address you entered.';
  }

  return (
    <form
      className="address-form"
      onSubmit={(event) => {
        if (pending) {
          event.preventDefault();
          return;
        }
        dismissSuggestions();
        onSubmit(event);
      }}
    >
      <h3>{editingAddressId !== null ? 'Edit delivery address' : 'Add a delivery address'}</h3>
      <label htmlFor="address-label">Label</label>
      <input
        id="address-label"
        maxLength="50"
        onChange={(event) => updateForm('label', event.target.value)}
        placeholder="Home"
        required
        value={form.label}
      />
      <label htmlFor="address-text">Street address</label>
      <input
        id="address-text"
        maxLength="500"
        placeholder="House or flat number, building, street, or landmark"
        onChange={(event) => updateForm('addressText', event.target.value)}
        onKeyDown={onAddressKeyDown}
        required
        value={form.addressText}
        {...(maps
          ? {
              role: 'combobox',
              autoComplete: 'off',
              'aria-autocomplete': 'list',
              'aria-expanded': suggestions.length > 0,
              'aria-controls': 'address-suggestions',
              'aria-activedescendant':
                activeSuggestion >= 0 ? `address-suggestion-${activeSuggestion}` : undefined,
              placeholder: 'Search for a building, street, or area',
            }
          : {})}
      />
      {maps && (suggestions.length > 0 || searchStatus) && (
        <div className="address-suggestions">
          <div
            id="address-suggestions"
            role="listbox"
            aria-label="Address suggestions"
            hidden={suggestions.length === 0}
          >
            {suggestions.map((suggestion, index) => (
              <button
                type="button"
                role="option"
                id={`address-suggestion-${index}`}
                aria-selected={index === activeSuggestion}
                className="address-suggestion"
                disabled={busy}
                key={suggestion.placeId}
                onClick={() => chooseSuggestion(suggestion)}
              >
                <strong>{suggestion.mainText}</strong>
                {suggestion.secondaryText && <span>{suggestion.secondaryText}</span>}
              </button>
            ))}
          </div>
          {searchStatus === 'loading' && (
            <p className="field-hint" role="status">
              Searching addresses...
            </p>
          )}
          {searchStatus === 'empty' && (
            <p className="field-hint" role="status">
              No suggestions found. You can save the typed address or choose a location on the map.
            </p>
          )}
          {suggestions.length > 0 && <p className="address-suggestions-attribution">Google Maps</p>}
        </div>
      )}
      <label htmlFor="address-city">City</label>
      <input
        autoComplete="address-level2"
        id="address-city"
        maxLength="100"
        onChange={(event) => updateForm('city', event.target.value)}
        required
        value={form.city || ''}
      />
      <label htmlFor="address-state">State / province</label>
      <input
        id="address-state"
        maxLength="100"
        onChange={(event) => updateForm('stateProvince', event.target.value)}
        required
        value={form.stateProvince}
      />
      {locationHint && (
        <p className="field-hint" id="address-location-hint">
          {locationHint}
        </p>
      )}
      {searchError && (
        <p className="address-search-error" role="alert">
          {searchError}
        </p>
      )}
      {pending && (
        <p className="field-hint" role="status">
          Finding delivery location...
        </p>
      )}
      {maps && (mapCenter || (location && locationSource === 'map')) && (
        <DeliveryMap
          apiKey={maps.browserKey}
          center={mapCenter || displayedLocation}
          location={displayedLocation}
          busy={disabled}
          onChange={onSelectMapLocation}
        />
      )}
      {maps && !mapCenter && !(location && locationSource === 'map') && (
        <button className="secondary-button" disabled={disabled} onClick={openMap} type="button">
          Choose on map
        </button>
      )}
      <button
        className="secondary-button"
        disabled={disabled}
        onClick={() => {
          dismissSuggestions();
          onCaptureLocation();
        }}
        type="button"
      >
        {location && locationSource !== 'map'
          ? 'Delivery location captured'
          : 'Use my delivery location'}
      </button>
      {location && (
        <button
          className="secondary-button"
          disabled={disabled}
          onClick={() => {
            invalidatePending();
            setMapCenter(null);
            onClearLocation();
          }}
          type="button"
        >
          Use typed address instead
        </button>
      )}
      <button
        className="secondary-button"
        aria-describedby={locationHint ? 'address-location-hint' : undefined}
        disabled={disabled}
        type="submit"
      >
        {busy ? 'Saving address...' : 'Save address'}
      </button>
    </form>
  );
}
