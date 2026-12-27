import { LocationPrecision } from './LocationPrecision.jsx';
import { ConfirmAction } from './ConfirmAction.jsx';
import './saved-addresses.css';

export function SavedAddresses({
  addresses,
  selectedAddress,
  disabled,
  editing,
  onSelect,
  onEdit,
  onMakeDefault,
  onDelete,
  onRefreshLocation,
}) {
  return (
    <fieldset className="saved-addresses">
      <legend className="saved-addresses-legend">Saved addresses</legend>
      {addresses.map((address) => {
        const selected = String(selectedAddress?.id ?? '') === String(address.id);
        return (
          <div
            className={selected ? 'saved-address-card is-selected' : 'saved-address-card'}
            key={address.id}
          >
            <label
              className={disabled ? 'saved-address-option is-disabled' : 'saved-address-option'}
            >
              <input
                type="radio"
                name="saved-delivery-address"
                value={String(address.id)}
                checked={selected}
                disabled={disabled}
                onChange={() => onSelect(String(address.id))}
              />
              <span className="saved-address-icon" aria-hidden="true">
                <svg
                  viewBox="0 0 24 24"
                  width="20"
                  height="20"
                  fill="none"
                  stroke="currentColor"
                  strokeWidth="1.8"
                  strokeLinecap="round"
                  strokeLinejoin="round"
                >
                  <path d="M20 10c0 5-8 11-8 11S4 15 4 10a8 8 0 1 1 16 0Z" />
                  <circle cx="12" cy="10" r="2.5" />
                </svg>
              </span>
              <span className="saved-address-details">
                <span className="saved-address-title">
                  <strong>{address.label}</strong>
                  {address.isDefault && (
                    <span className="saved-address-badge">Default address</span>
                  )}
                </span>
                <span className="saved-address-text">{address.addressText}</span>
                <span className="saved-address-city">
                  {[address.city, address.stateProvince].filter(Boolean).join(', ')}
                </span>
                <LocationPrecision precision={address.locationPrecision} />
              </span>
            </label>
            {selected && !editing && (
              <div className="saved-address-actions">
                <button
                  aria-label={`Edit ${address.label} address`}
                  className="secondary-button"
                  disabled={disabled}
                  onClick={() => onEdit(address)}
                  type="button"
                >
                  Edit address
                </button>
                {onRefreshLocation && address.locationPrecision !== 'EXACT' && (
                  <button
                    aria-label={`Look up ${address.label} address again`}
                    className="secondary-button"
                    disabled={disabled}
                    onClick={() => onRefreshLocation(address)}
                    type="button"
                  >
                    Look up address again
                  </button>
                )}
                {!address.isDefault && (
                  <button
                    className="secondary-button"
                    disabled={disabled}
                    onClick={() => onMakeDefault(address)}
                    type="button"
                  >
                    Set as default
                  </button>
                )}
                <ConfirmAction
                  ariaLabel={`Delete ${address.label} address`}
                  className="secondary-button reject-button"
                  confirmLabel="Yes, delete address"
                  disabled={disabled}
                  key={address.id}
                  message={`Delete the ${address.label} address?`}
                  onConfirm={() => onDelete(address)}
                >
                  Delete address
                </ConfirmAction>
              </div>
            )}
          </div>
        );
      })}
    </fieldset>
  );
}
