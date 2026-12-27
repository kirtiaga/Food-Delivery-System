import { useEffect, useRef, useState } from 'react';
import { Link, Navigate, useNavigate } from 'react-router-dom';
import { ConfirmAction } from './ConfirmAction.jsx';
import { OnlinePayment } from './OnlinePayment.jsx';
import { DeliveryPreview, EstimatedDelivery } from './DeliveryPreview.jsx';
import {
  checkDeliveryBatch,
  deleteCustomerAddress,
  updateCustomerAddress,
  clearCustomerCart,
  createCustomerAddress,
  getCustomerAddresses,
  getCustomerCart,
  placeCustomerOrder,
  removeCartItem,
  updateCartItem,
} from '../api.js';
import { useCity, useAuth } from '../context/appContexts.js';
import { LoadingState } from './SharedLayout.jsx';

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

export function CheckoutPage() {
  const { user, loading: sessionLoading } = useAuth();
  const { selectedCity } = useCity();
  const navigate = useNavigate();
  const [cart, setCart] = useState(null);
  const [addresses, setAddresses] = useState([]);
  const [addressId, setAddressId] = useState('');
  const [deliveryType, setDeliveryType] = useState('EXPRESS');
  const [paymentMethod, setPaymentMethod] = useState('COD');
  const [form, setForm] = useState({ label: '', addressText: '', stateProvince: '' });
  const [location, setLocation] = useState(null);
  const [isAddressFormOpen, setIsAddressFormOpen] = useState(false);
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const [order, setOrder] = useState(null);
  const [configuration, setConfiguration] = useState(null);
  const [loadError, setLoadError] = useState('');
  const [reloadKey, setReloadKey] = useState(0);
  const [editingAddressId, setEditingAddressId] = useState(null);
  const [priceNotice, setPriceNotice] = useState('');
  const [batchPreview, setBatchPreview] = useState(null);
  const [placingOrder, setPlacingOrder] = useState(false);
  const cartUpdateRef = useRef(false);
  const maxItemQuantity = configuration?.maxItemQuantity ?? 99;
  const deliveryFees = configuration?.deliveryFees ?? { EXPRESS: '40.00', SAVER: '20.00' };

  useEffect(() => {
    if (user?.role !== 'CUSTOMER') return undefined;

    let active = true;
    Promise.all([getCustomerCart(), getCustomerAddresses()])
      .then(([cartResponse, addressResponse]) => {
        if (!active) return;
        setCart(cartResponse.cart);
        setConfiguration(cartResponse.configuration || cartResponse.cart?.configuration || null);
        setAddresses(addressResponse.addresses);
        setLoadError('');
        setAddressId((current) => {
          if (current && addressResponse.addresses.some((a) => String(a.id) === current)) {
            return current;
          }
          const restaurant = cartResponse.cart?.restaurant;
          const matching = restaurant
            ? addressResponse.addresses.filter((address) => sameCity(address, restaurant))
            : addressResponse.addresses;
          const candidates = matching.length > 0 ? matching : addressResponse.addresses;
          return String(
            candidates.find((address) => address.isDefault)?.id || candidates[0]?.id || '',
          );
        });
      })
      .catch((failure) => {
        if (active) setLoadError(failure.message || 'We couldn’t load your checkout.');
      })
      .finally(() => {
        if (active) setLoading(false);
      });

    return () => {
      active = false;
    };
  }, [user, reloadKey]);

  const selectedAddress = addresses.find((address) => String(address.id) === String(addressId));
  const cityMismatch = Boolean(
    cart && selectedAddress && cart.restaurant.city && !sameCity(selectedAddress, cart.restaurant),
  );
  const hasUnavailableItems = Boolean(cart?.items.some((item) => item.available === false));
  const cartId = cart?.restaurant?.id;
  const editingAddress = addresses.find((address) => address.id === editingAddressId);
  const editingLocationChanged = Boolean(
    editingAddress &&
    (form.addressText.trim() !== editingAddress.addressText ||
      (form.city || '').trim() !== editingAddress.city ||
      form.stateProvince.trim() !== (editingAddress.stateProvince || '')),
  );

  useEffect(() => {
    if (user?.role !== 'CUSTOMER' || !cartId || !addressId || cityMismatch) return undefined;
    let active = true;
    const timer = window.setTimeout(() => {
      checkDeliveryBatch(Number(addressId))
        .then((response) => {
          if (active) setBatchPreview({ addressId, data: response });
        })
        .catch(() => {
          if (active) setBatchPreview({ addressId, error: true });
        });
    }, 0);
    return () => {
      active = false;
      window.clearTimeout(timer);
    };
  }, [user, cartId, addressId, cityMismatch, selectedAddress]);

  if (sessionLoading) return <LoadingState />;
  if (!user) return <Navigate to="/login" replace />;
  if (user.role !== 'CUSTOMER') return <Navigate to="/" replace />;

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
    const locationChanged =
      editing &&
      (form.addressText.trim() !== editing.addressText ||
        form.city.trim() !== editing.city ||
        form.stateProvince.trim() !== (editing.stateProvince || ''));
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

  async function checkout() {
    setBusy(true);
    setPlacingOrder(true);
    setError('');
    setPriceNotice('');
    try {
      const expectedTotal = (Number(cart.subtotal) + fee).toFixed(2);
      const response =
        paymentMethod === 'ONLINE'
          ? await placeCustomerOrder(Number(addressId), deliveryType, expectedTotal, 'ONLINE')
          : await placeCustomerOrder(Number(addressId), deliveryType, expectedTotal);
      setOrder(response.order);
      setCart(null);
    } catch (checkoutError) {
      setError(checkoutError.message);
      if (checkoutError?.status === 409) {
        try {
          const refreshed = await getCustomerCart();
          if (refreshed.configuration) setConfiguration(refreshed.configuration);
          if (refreshed.cart) {
            const oldTotal = Number(cart.subtotal) + fee;
            const newFees = refreshed.configuration?.deliveryFees || deliveryFees;
            const newTotal = Number(refreshed.cart.subtotal) + Number(newFees[deliveryType]);
            if (Math.abs(oldTotal - newTotal) >= 0.005) {
              setPriceNotice(
                `The total changed from ₹${oldTotal.toFixed(2)} to ₹${newTotal.toFixed(2)}. Review the updated total and place your order again.`,
              );
            }
          }
          setCart(refreshed.cart);
        } catch {
          // Keep the original checkout error visible.
        }
      }
    } finally {
      setBusy(false);
      setPlacingOrder(false);
    }
  }

  async function clearCart() {
    setBusy(true);
    setError('');
    try {
      await clearCustomerCart();
      setCart(null);
      setAddressId('');
    } catch (clearError) {
      setError(clearError.message);
    } finally {
      setBusy(false);
    }
  }

  const fee = Number(deliveryFees[deliveryType]);
  async function changeCartItem(menuItemId, quantity) {
    if (cartUpdateRef.current) return;
    cartUpdateRef.current = true;
    setBusy(true);
    setError('');
    try {
      const response =
        quantity === 0
          ? await removeCartItem(menuItemId)
          : await updateCartItem(menuItemId, quantity);
      setCart(response.cart);
    } catch (updateError) {
      setError(updateError.message);
    } finally {
      cartUpdateRef.current = false;
      setBusy(false);
    }
  }
  return (
    <main className="dashboard-page">
      <header className="dashboard-header">
        <Link aria-label="Food Delivery home" className="dashboard-brand" to="/">
          <span className="brand-mark" aria-hidden="true">
            FD
          </span>
          <span>Food Delivery</span>
        </Link>
        <Link className="secondary-button button-link" to="/">
          Continue browsing
        </Link>
      </header>
      <section className="checkout-panel">
        <p className="eyebrow">Your order</p>
        <h1>Cart and checkout</h1>
        {error && (
          <p className="form-error" role="alert">
            {error}
          </p>
        )}
        {loading ? (
          <p role="status">Loading your cart...</p>
        ) : order ? (
          <div className="order-confirmation">
            <h2>Order placed</h2>
            <p>
              Order {order.orderNumber} at {order.restaurant}
            </p>
            <p>
              {order.deliveryType} · ₹{order.grandTotal} ·{' '}
              {order.paymentMethod === 'ONLINE' ? 'Online payment' : 'Cash on delivery'}
            </p>
            <p>Status: {order.status}</p>
            <OnlinePayment order={order} />
            <EstimatedDelivery order={order} />
            <Link className="primary-button button-link" to={`/orders/${order.id}`}>
              Track this order
            </Link>
            <button className="primary-button" onClick={() => navigate('/')}>
              Back to restaurants
            </button>
          </div>
        ) : loadError ? (
          <div className="restaurant-orders-empty">
            <h2>Checkout couldn’t load</h2>
            <p className="form-error" role="alert">
              {loadError}
            </p>
            <button
              className="secondary-button"
              onClick={() => {
                setLoading(true);
                setLoadError('');
                setReloadKey((key) => key + 1);
              }}
              type="button"
            >
              Try again
            </button>
          </div>
        ) : !cart ? (
          <p className="empty-state">
            Your cart is empty. Choose items from a restaurant menu to get started.
          </p>
        ) : (
          <>
            <div className="restaurant-orders-heading">
              <h2>{cart.restaurant.name}</h2>
              <ConfirmAction
                confirmLabel="Yes, clear cart"
                disabled={busy}
                message="Remove all items from your cart?"
                onConfirm={clearCart}
              >
                Clear cart
              </ConfirmAction>
            </div>
            <div className="checkout-cart-items">
              {cart.items.map((item) => (
                <div className="checkout-cart-item" key={item.menuItemId}>
                  <div>
                    <strong>{item.name}</strong>
                    <span>₹{item.price} each</span>
                    {item.available === false && (
                      <>
                        <span className="unavailable-label">Currently unavailable</span>
                        <button
                          aria-label={`Remove ${item.name} from cart`}
                          className="secondary-button"
                          disabled={busy}
                          onClick={() => changeCartItem(item.menuItemId, 0)}
                          type="button"
                        >
                          Remove item
                        </button>
                      </>
                    )}
                  </div>
                  <div className="quantity-control" aria-label={`${item.name} quantity`}>
                    <button
                      aria-label={`Decrease ${item.name} quantity`}
                      disabled={busy}
                      onClick={() => changeCartItem(item.menuItemId, item.quantity - 1)}
                      type="button"
                    >
                      −
                    </button>
                    <span aria-live="polite">{item.quantity}</span>
                    <button
                      aria-label={`Increase ${item.name} quantity`}
                      disabled={
                        busy || item.quantity >= maxItemQuantity || item.available === false
                      }
                      onClick={() => changeCartItem(item.menuItemId, item.quantity + 1)}
                      type="button"
                    >
                      +
                    </button>
                  </div>
                </div>
              ))}
            </div>
            <fieldset className="delivery-choice">
              <legend>Delivery speed</legend>
              <label>
                <input
                  checked={deliveryType === 'EXPRESS'}
                  onChange={() => setDeliveryType('EXPRESS')}
                  type="radio"
                  value="EXPRESS"
                />{' '}
                Express · ₹{Number(deliveryFees.EXPRESS).toFixed(2)}
              </label>
              <label>
                <input
                  checked={deliveryType === 'SAVER'}
                  onChange={() => setDeliveryType('SAVER')}
                  type="radio"
                  value="SAVER"
                />{' '}
                Saver · ₹{Number(deliveryFees.SAVER).toFixed(2)}
              </label>
            </fieldset>
            {hasUnavailableItems && (
              <p className="form-error" role="alert">
                Some items are no longer available. Remove them before placing your order.
              </p>
            )}
            {priceNotice && (
              <p className="checkout-notice" role="status">
                {priceNotice}
              </p>
            )}
            <DeliveryPreview
              deliveryType={deliveryType}
              preview={!cityMismatch && batchPreview?.addressId === addressId ? batchPreview : null}
              estimates={configuration?.deliveryEstimates}
            />
            <h2>Delivery address</h2>
            {addresses.length > 0 && (
              <label className="checkout-address-select">
                Saved address
                <select
                  aria-label="Saved address"
                  disabled={busy || isAddressFormOpen}
                  onChange={(event) => setAddressId(event.target.value)}
                  value={addressId}
                >
                  {addresses.map((address) => (
                    <option key={address.id} value={address.id}>
                      {address.label}: {address.addressText}, {address.city}
                    </option>
                  ))}
                </select>
              </label>
            )}
            {cityMismatch && (
              <p className="form-error" role="alert">
                This restaurant only delivers within {cart.restaurant.city}. Choose or add a
                delivery address in that city.
              </p>
            )}
            <div className="address-actions">
              <button
                className="secondary-button"
                disabled={busy}
                onClick={isAddressFormOpen ? closeAddressForm : openNewAddress}
                type="button"
              >
                {isAddressFormOpen
                  ? editingAddressId !== null
                    ? 'Cancel editing address'
                    : 'Cancel adding address'
                  : 'Add address'}
              </button>
              {selectedAddress && !isAddressFormOpen && (
                <>
                  <button
                    aria-label={`Edit ${selectedAddress.label} address`}
                    className="secondary-button"
                    disabled={busy}
                    onClick={() => editAddress(selectedAddress)}
                    type="button"
                  >
                    Edit address
                  </button>
                  {selectedAddress.isDefault ? (
                    <span className="field-hint">Default address</span>
                  ) : (
                    <button
                      className="secondary-button"
                      disabled={busy}
                      onClick={() => makeDefaultAddress(selectedAddress)}
                      type="button"
                    >
                      Set as default
                    </button>
                  )}
                  <ConfirmAction
                    ariaLabel={`Delete ${selectedAddress.label} address`}
                    className="secondary-button reject-button"
                    confirmLabel="Yes, delete address"
                    disabled={busy}
                    key={selectedAddress.id}
                    message={`Delete the ${selectedAddress.label} address?`}
                    onConfirm={() => removeAddress(selectedAddress)}
                  >
                    Delete address
                  </ConfirmAction>
                </>
              )}
              {addresses.length === 0 && (
                <p className="field-hint">Add a delivery address to place your order.</p>
              )}
            </div>
            {isAddressFormOpen && (
              <form className="address-form" onSubmit={saveAddress}>
                <h3>
                  {editingAddressId !== null ? 'Edit delivery address' : 'Add a delivery address'}
                </h3>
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
                  onClick={captureLocation}
                  type="button"
                >
                  {location ? 'Delivery location captured' : 'Use my delivery location'}
                </button>
                <button
                  className="secondary-button"
                  disabled={
                    busy || (!location && (editingAddressId === null || editingLocationChanged))
                  }
                  type="submit"
                >
                  {busy ? 'Saving address...' : 'Save address'}
                </button>
              </form>
            )}
            {configuration?.onlinePaymentsEnabled && (
              <fieldset className="delivery-choice" disabled={busy}>
                <legend>Payment method</legend>
                <label>
                  <input
                    type="radio"
                    name="payment-method"
                    checked={paymentMethod === 'COD'}
                    onChange={() => setPaymentMethod('COD')}
                    value="COD"
                  />{' '}
                  Cash on delivery
                </label>
                <label>
                  <input
                    type="radio"
                    name="payment-method"
                    checked={paymentMethod === 'ONLINE'}
                    onChange={() => setPaymentMethod('ONLINE')}
                    value="ONLINE"
                  />{' '}
                  Pay online with Stripe
                </label>
              </fieldset>
            )}
            <div className="checkout-total">
              <p>
                Subtotal <strong>₹{cart.subtotal}</strong>
              </p>
              <p>
                Delivery fee <strong>₹{fee.toFixed(2)}</strong>
              </p>
              <p className="grand-total">
                Total <strong>₹{(Number(cart.subtotal) + fee).toFixed(2)}</strong>
              </p>
              <button
                className="primary-button"
                disabled={
                  busy ||
                  !selectedAddress ||
                  cityMismatch ||
                  hasUnavailableItems ||
                  cart.items.length === 0 ||
                  isAddressFormOpen
                }
                onClick={checkout}
                type="button"
              >
                {placingOrder
                  ? 'Placing order...'
                  : paymentMethod === 'ONLINE'
                    ? 'Place order and pay online'
                    : 'Place COD order'}
              </button>
            </div>
          </>
        )}
      </section>
    </main>
  );
}
