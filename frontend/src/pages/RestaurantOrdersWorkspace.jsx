import { useCallback, useRef, useState } from 'react';
import { usePolling } from '../usePolling.js';
import { deliveryTypeLabel, orderStatusLabel } from '../orderStatus.js';
import { LocationPrecision } from './LocationPrecision.jsx';
import { ConfirmAction } from './ConfirmAction.jsx';
import { RestaurantBatches } from './RestaurantBatches.jsx';
import {
  updateRestaurantTripStatus,
  getRestaurantOrders,
  updateRestaurantOrderStatus,
} from '../api.js';
import { LoadingState } from './SharedLayout.jsx';
import './order-menu-ui.css';

export function RestaurantOrdersWorkspace() {
  const [orders, setOrders] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [actionError, setActionError] = useState('');
  const [updatingId, setUpdatingId] = useState(null);
  const loadRequestId = useRef(0);

  const fetchOrders = useCallback(async () => {
    const requestId = ++loadRequestId.current;
    setError('');
    try {
      const response = await getRestaurantOrders();
      if (requestId !== loadRequestId.current) return;
      setOrders(response.orders);
    } catch {
      if (requestId !== loadRequestId.current) return;
      setError('We couldn’t load orders right now. Please try again.');
    } finally {
      if (requestId === loadRequestId.current) setLoading(false);
    }
  }, []);

  const loadOrders = usePolling(fetchOrders, 10000);

  async function changeStatus(orderId, status) {
    setUpdatingId(orderId);
    setError('');
    setActionError('');
    try {
      await updateRestaurantOrderStatus(orderId, status);
      await loadOrders();
    } catch (updateError) {
      setActionError(
        updateError?.message || 'We couldn’t update this order. Please refresh and try again.',
      );
    } finally {
      setUpdatingId(null);
    }
  }

  async function changeTripStatus(tripId, status) {
    setUpdatingId(`trip-${tripId}`);
    setActionError('');
    try {
      await updateRestaurantTripStatus(tripId, status);
      await loadOrders();
    } catch (updateError) {
      setActionError(
        updateError?.message || 'We couldn’t update this batch. Please refresh and try again.',
      );
    } finally {
      setUpdatingId(null);
    }
  }

  return (
    <section aria-labelledby="restaurant-orders-title" className="restaurant-orders-panel">
      <div className="restaurant-orders-heading">
        <div>
          <p className="eyebrow">Restaurant workspace</p>
          <h1 id="restaurant-orders-title">Incoming and active orders</h1>
          <p className="intro">
            Review new orders and keep customers up to date as you prepare them.
          </p>
        </div>
        <button className="secondary-button" disabled={loading} onClick={loadOrders} type="button">
          Refresh orders
        </button>
      </div>
      {actionError && (
        <div className="form-error" role="alert">
          <p>{actionError}</p>
          <button className="secondary-button" onClick={() => setActionError('')} type="button">
            Dismiss
          </button>
        </div>
      )}
      {error && orders.length > 0 && (
        <p className="form-error" role="alert">
          {error}
        </p>
      )}
      {!loading && (
        <RestaurantBatches orders={orders} updatingId={updatingId} onChange={changeTripStatus} />
      )}
      {loading ? (
        <LoadingState message="Loading orders..." />
      ) : error && orders.length === 0 ? (
        <div className="restaurant-orders-empty" role="alert">
          <h2>Orders couldn’t load</h2>
          <p>{error}</p>
          <button className="secondary-button" onClick={loadOrders} type="button">
            Try again
          </button>
        </div>
      ) : orders.length === 0 ? (
        <div className="restaurant-orders-empty">
          <h2>No active orders</h2>
          <p>New orders will appear here when customers check out.</p>
        </div>
      ) : (
        <div className="restaurant-orders-list">
          {orders.map((order) => (
            <article className="restaurant-order-card" key={order.id}>
              <header className="restaurant-order-header">
                <div>
                  <p className="eyebrow">{order.restaurant}</p>
                  <h2>Order {order.orderNumber}</h2>
                  <p className="restaurant-order-meta">
                    {deliveryTypeLabel(order.deliveryType)} · {order.deliveryCity} ·{' '}
                    {new Date(order.placedAt).toLocaleString()}
                  </p>
                </div>
                <span className={`order-status status-${order.status.toLowerCase()}`}>
                  {order.status === 'CANCELLED' ? 'Rejected' : orderStatusLabel(order.status)}
                </span>
              </header>
              <ul className="restaurant-order-items">
                {order.items.map((item, index) => (
                  <li key={`${order.id}-${index}`}>
                    <span>
                      {item.quantity} × {item.name}
                    </span>
                    <span>₹{item.lineTotal}</span>
                  </li>
                ))}
              </ul>
              <div>
                <p className="restaurant-order-address">Deliver to: {order.deliveryAddress}</p>
                <LocationPrecision precision={order.locationPrecision} />
              </div>
              <div className="restaurant-order-footer">
                <strong>
                  Total ₹{order.grandTotal} ·{' '}
                  {order.paymentMethod === 'ONLINE'
                    ? order.paymentStatus === 'PAID'
                      ? 'Paid online'
                      : order.paymentStatus === 'PENDING'
                        ? 'Awaiting online payment'
                        : `Online payment ${String(order.paymentStatus || '').toLowerCase()}`
                    : 'Cash on delivery'}
                </strong>
                <div className="restaurant-order-actions">
                  {order.status === 'PLACED' && (
                    <>
                      <ConfirmAction
                        className="secondary-button reject-button"
                        disabled={updatingId !== null}
                        message={`Reject order ${order.orderNumber}? The customer’s order will be cancelled.`}
                        confirmLabel="Confirm rejection"
                        onConfirm={() => changeStatus(order.id, 'CANCELLED')}
                      >
                        Reject
                      </ConfirmAction>
                      <button
                        className="primary-button"
                        disabled={
                          updatingId !== null ||
                          (order.paymentMethod === 'ONLINE' && order.paymentStatus !== 'PAID')
                        }
                        onClick={() => changeStatus(order.id, 'ACCEPTED')}
                        type="button"
                      >
                        Accept order
                      </button>
                    </>
                  )}
                  {order.status === 'ACCEPTED' && (
                    <button
                      className="primary-button"
                      disabled={updatingId !== null}
                      onClick={() => changeStatus(order.id, 'PREPARING')}
                      type="button"
                    >
                      Start preparing
                    </button>
                  )}
                  {order.status === 'PREPARING' && (
                    <button
                      className="primary-button"
                      disabled={updatingId !== null}
                      onClick={() => changeStatus(order.id, 'PREPARED')}
                      type="button"
                    >
                      Mark as prepared
                    </button>
                  )}
                  {order.status === 'PREPARED' && (
                    <span className="restaurant-order-meta">Ready for rider pickup</span>
                  )}
                </div>
              </div>
            </article>
          ))}
        </div>
      )}
    </section>
  );
}
