export function AddressForm({
  form,
  setForm,
  location,
  editingAddressId,
  editingLocationChanged,
  busy,
  onSubmit,
  onCaptureLocation,
  onClearLocation,
}) {
  return (
    <form className="address-form" onSubmit={onSubmit}>
      <h3>{editingAddressId !== null ? 'Edit delivery address' : 'Add a delivery address'}</h3>
      <label htmlFor="address-label">Label</label>
      <input
        id="address-label"
        maxLength="50"
        onChange={(event) => setForm({ ...form, label: event.target.value })}
        placeholder="Home"
        required
        value={form.label}
      />
      <label htmlFor="address-text">Street address</label>
      <input
        id="address-text"
        maxLength="500"
        onChange={(event) => setForm({ ...form, addressText: event.target.value })}
        required
        value={form.addressText}
      />
      <label htmlFor="address-city">City</label>
      <input
        autoComplete="address-level2"
        id="address-city"
        maxLength="100"
        onChange={(event) => setForm({ ...form, city: event.target.value })}
        required
        value={form.city || ''}
      />
      <label htmlFor="address-state">State / province</label>
      <input
        id="address-state"
        maxLength="100"
        onChange={(event) => setForm({ ...form, stateProvince: event.target.value })}
        required
        value={form.stateProvince}
      />
      <p className="field-hint" id="address-location-hint">
        {location ? (
          'Your current device location will be used for this delivery.'
        ) : editingAddressId !== null && !editingLocationChanged ? (
          'Your previously saved delivery location will be kept unless you change the address or capture a new location.'
        ) : (
          <>
            When you save, OpenStreetMap will look up the address you entered. Include a street name
            or nearby landmark. Address data ©{' '}
            <a href="https://www.openstreetmap.org/copyright" target="_blank" rel="noreferrer">
              OpenStreetMap contributors
            </a>
            {'.'}
          </>
        )}
      </p>
      <button
        className="secondary-button"
        disabled={busy}
        onClick={onCaptureLocation}
        type="button"
      >
        {location ? 'Delivery location captured' : 'Use my delivery location'}
      </button>
      {location && (
        <button
          className="secondary-button"
          disabled={busy}
          onClick={onClearLocation}
          type="button"
        >
          Use typed address instead
        </button>
      )}
      <button
        className="secondary-button"
        aria-describedby="address-location-hint"
        disabled={busy}
        type="submit"
      >
        {busy ? 'Saving address...' : 'Save address'}
      </button>
    </form>
  );
}
