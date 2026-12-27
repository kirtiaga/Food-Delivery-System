import { ThemeSelector } from './ThemeSelector.jsx';
import { useEffect, useRef, useState } from 'react';
import { Link, Navigate, useNavigate } from 'react-router-dom';
import { ConfirmAction } from './ConfirmAction.jsx';
import { AddressForm } from './AddressForm.jsx';
import { useAddressBook } from '../useAddressBook.js';
import { OnlinePayment } from './OnlinePayment.jsx';
import { DeliveryPreview, EstimatedDelivery } from './DeliveryPreview.jsx';
import {
  checkDeliveryBatch,
  clearCustomerCart,
  getCustomerAddresses,
  getCustomerCart,
  placeCustomerOrder,
  removeCartItem,
  updateCartItem,
} from '../api.js';
import { useCity, useAuth } from '../context/appContexts.js';
import { LoadingState } from './SharedLayout.jsx';

export function CheckoutPage() {
  const { user, loading: sessionLoading } = useAuth();
  const { selectedCity } = useCity();
  const navigate = useNavigate();
  const [cart, setCart] = useState(null);
  const [deliveryType, setDeliveryType] = useState('EXPRESS');
  const [paymentMethod, setPaymentMethod] = useState('COD');
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const [order, setOrder] = useState(null);
  const [configuration, setConfiguration] = useState(null);
  const [loadError, setLoadError] = useState('');
  const [reloadKey, setReloadKey] = useState(0);
  const [priceNotice, setPriceNotice] = useState('');
  const [batchPreview, setBatchPreview] = useState(null);
  const [placingOrder, setPlacingOrder] = useState(false);
  const cartUpdateRef = useRef(false);
  const {
    addresses,
    addressId,
    setAddressId,
    selectedAddress,
    cityMismatch,
    form,
    setForm,
    location,
    locationSource,
    mapRequest,
    selectMapLocation,
    selectPlace,
    isAddressFormOpen,
    editingAddressId,
    editingLocationChanged,
    loadAddresses,
    clearAddressSelection,
    captureLocation,
    clearLocation,
    closeAddressForm,
    openNewAddress,
    editAddress,
    saveAddress,
    removeAddress,
    makeDefaultAddress,
  } = useAddressBook({ cart, selectedCity, setBusy, setError });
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
        loadAddresses(addressResponse.addresses, cartResponse.cart);
        setLoadError('');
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
  }, [user, reloadKey, loadAddresses]);

  const hasUnavailableItems = Boolean(cart?.items.some((item) => item.available === false));
  const cartId = cart?.restaurant?.id;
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
  if (user.role !== 'CUSTOMER') {
    return <Navigate to="/login" replace state={{ routeAccessIssue: 'forbidden' }} />;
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
      clearAddressSelection();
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
        <div className="header-actions">
          <Link className="secondary-button button-link" to="/">
            Continue browsing
          </Link>
          <ThemeSelector />
        </div>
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
            <div
              className={
                addresses.length === 0 ? 'address-actions address-actions-empty' : 'address-actions'
              }
            >
              {addresses.length === 0 && (
                <p className="field-hint">Add a delivery address to place your order.</p>
              )}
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
            </div>
            {isAddressFormOpen && (
              <AddressForm
                form={form}
                setForm={setForm}
                location={location}
                locationSource={locationSource}
                mapRequest={mapRequest}
                onSelectMapLocation={selectMapLocation}
                onSelectPlace={selectPlace}
                editingAddressId={editingAddressId}
                editingLocationChanged={editingLocationChanged}
                busy={busy}
                onSubmit={saveAddress}
                onCaptureLocation={captureLocation}
                onClearLocation={clearLocation}
              />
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
            <section className="checkout-total" aria-labelledby="checkout-summary-title">
              <h2 id="checkout-summary-title">Order summary</h2>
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
            </section>
          </>
        )}
      </section>
    </main>
  );
}
