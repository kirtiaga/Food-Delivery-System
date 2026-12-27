export function AddressForm({
  form,
  setForm,
  location,
  editingAddressId,
  editingLocationChanged,
  busy,
  onSubmit,
  onCaptureLocation,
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
      {editingAddressId === null && !location && (
        <p className="field-hint" id="address-location-hint">
          Click <strong>Use my delivery location</strong> and allow location access to enable{' '}
          <strong>Save address</strong>. Your location helps group nearby deliveries and plan the
          rider's route.
        </p>
      )}
      {editingAddressId !== null && !location && (
        <p className="field-hint">
          {editingLocationChanged
            ? 'Capture a new delivery location because the address changed.'
            : 'Your previously saved delivery location will be kept unless you capture a new one.'}
        </p>
      )}
      <button
        className="secondary-button"
        disabled={busy}
        onClick={onCaptureLocation}
        type="button"
      >
        {location ? 'Delivery location captured' : 'Use my delivery location'}
      </button>
      <button
        className="secondary-button"
        aria-describedby={
          editingAddressId === null && !location ? 'address-location-hint' : undefined
        }
        disabled={busy || (!location && (editingAddressId === null || editingLocationChanged))}
        type="submit"
      >
        {busy ? 'Saving address...' : 'Save address'}
      </button>
    </form>
  );
}
