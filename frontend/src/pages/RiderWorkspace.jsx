import { useCallback, useEffect, useRef, useState } from 'react';
import { ConfirmAction } from './ConfirmAction.jsx';
import { HistoryPanel } from './HistoryPanel.jsx';
import { RiderNavigation } from './RiderNavigation.jsx';
import {
  acceptRiderTrip,
  deliverRiderOrder,
  getAvailableTrips,
  getCurrentRiderTrip,
  getRiderAvailability,
  pickupRiderTrip,
  setRiderAvailability,
} from '../api.js';
import { LoadingState } from './SharedLayout.jsx';

export function RiderWorkspace() {
  const [available, setAvailable] = useState(false);
  const [trips, setTrips] = useState([]);
  const [currentTrip, setCurrentTrip] = useState(null);
  const [loading, setLoading] = useState(true);
  const [updating, setUpdating] = useState(false);
  const [error, setError] = useState('');
  const [actionError, setActionError] = useState('');
  const [completedTrip, setCompletedTrip] = useState(null);
  const loadRequestId = useRef(0);

  const loadTrips = useCallback(async () => {
    const requestId = ++loadRequestId.current;
    setError('');
    try {
      const [availability, availableResponse, currentResponse] = await Promise.all([
        getRiderAvailability(),
        getAvailableTrips(),
        getCurrentRiderTrip(),
      ]);
      if (requestId !== loadRequestId.current) return;
      setAvailable(availability.available);
      setTrips(availableResponse.trips);
      setCurrentTrip(currentResponse.trip);
    } catch {
      if (requestId !== loadRequestId.current) return;
      setError('We couldn’t load your delivery trips. Please try again.');
    } finally {
      if (requestId === loadRequestId.current) setLoading(false);
    }
  }, []);

  useEffect(() => {
    const initialLoad = window.setTimeout(loadTrips, 0);
    const interval = window.setInterval(loadTrips, 10000);
    return () => {
      window.clearTimeout(initialLoad);
      window.clearInterval(interval);
    };
  }, [loadTrips]);

  async function runAction(action) {
    setUpdating(true);
    setError('');
    setActionError('');
    try {
      await action();
      await loadTrips();
    } catch (updateError) {
      setActionError(
        updateError instanceof Error && updateError.message
          ? updateError.message
          : 'We couldn’t update this delivery. Refresh and try again.',
      );
    } finally {
      setUpdating(false);
    }
  }

  function deliverNextDrop() {
    const trip = currentTrip;
    const drop = pendingDrop;
    return runAction(async () => {
      const response = await deliverRiderOrder(trip.id, drop.id);
      const remaining = trip.orders.filter(
        (order) => order.status === 'OUT_FOR_DELIVERY' && order.id !== drop.id,
      );
      if (response?.trip?.status === 'COMPLETED' || remaining.length === 0) {
        const delivered = trip.orders.filter(
          (order) => order.status === 'DELIVERED' || order.id === drop.id,
        );
        setCompletedTrip({
          id: trip.id,
          restaurant: trip.restaurant,
          count: delivered.length,
          cash: delivered
            .reduce(
              (sum, order) =>
                order.paymentMethod === 'ONLINE' ? sum : sum + Number(order.grandTotal),
              0,
            )
            .toFixed(2),
        });
      }
    });
  }

  const pendingDrop = currentTrip?.orders.find((order) => order.status === 'OUT_FOR_DELIVERY');
  const pickupReady =
    currentTrip?.status === 'ASSIGNED' &&
    currentTrip.orders.some((order) => order.status === 'PREPARING') &&
    currentTrip.orders.every((order) => ['PREPARING', 'CANCELLED'].includes(order.status));

  return (
    <section aria-labelledby="rider-workspace-title" className="rider-workspace">
      <div className="rider-workspace-heading">
        <div>
          <p className="eyebrow">Rider workspace</p>
          <h1 id="rider-workspace-title">Your delivery trips</h1>
          <p className="intro">Go available to see closed trips and deliver orders.</p>
        </div>
        <button
          aria-pressed={available}
          className={available ? 'secondary-button' : 'primary-button'}
          disabled={loading || updating || Boolean(currentTrip)}
          onClick={() => {
            setCompletedTrip(null);
            runAction(() => setRiderAvailability(!available));
          }}
          type="button"
        >
          {available ? 'Go offline' : 'Go available'}
        </button>
      </div>
      {actionError && (
        <div className="rider-feedback" role="alert">
          <p>{actionError}</p>
          <button className="secondary-button" onClick={() => setActionError('')} type="button">
            Dismiss
          </button>
        </div>
      )}
      {completedTrip && (
        <section className="rider-trip-card trip-completion" aria-label="Trip completed">
          <h2>Trip #{completedTrip.id} completed</h2>
          <p>
            {completedTrip.count} {completedTrip.count === 1 ? 'order' : 'orders'} delivered from{' '}
            {completedTrip.restaurant}. Cash collected: ₹{completedTrip.cash}.
          </p>
          <p>Go available when you are ready for another delivery.</p>
        </section>
      )}
      {error && (
        <div className="rider-feedback" role="alert">
          <p>{error}</p>
          <button className="secondary-button" onClick={loadTrips} type="button">
            Try again
          </button>
        </div>
      )}
      {loading ? (
        <LoadingState message="Loading delivery trips..." />
      ) : currentTrip ? (
        <article className="rider-trip-card">
          <header className="rider-trip-header">
            <div>
              <p className="eyebrow">{currentTrip.deliveryType} delivery</p>
              <h2>{currentTrip.restaurant}</h2>
              {currentTrip.restaurantAddress && (
                <p className="restaurant-order-meta">
                  Pickup: {currentTrip.restaurantAddress}
                  {currentTrip.restaurantCity ? `, ${currentTrip.restaurantCity}` : ''}
                </p>
              )}
              <p className="restaurant-order-meta">Trip #{currentTrip.id}</p>
            </div>
            <span className={`order-status status-${currentTrip.status.toLowerCase()}`}>
              {currentTrip.status === 'IN_PROGRESS' ? 'On the way' : 'Assigned'}
            </span>
          </header>
          <RiderNavigation
            key={`${currentTrip.id}-${currentTrip.status}-${pendingDrop?.id || ''}`}
            trip={currentTrip}
          />
          <ol className="rider-drop-list">
            {currentTrip.orders.map((order, index) => (
              <li className="rider-drop" key={order.id}>
                <span aria-hidden="true" className="rider-drop-number">
                  {index + 1}
                </span>
                <div className="rider-drop-content">
                  <strong>Order {order.orderNumber}</strong>
                  <span>
                    {order.deliveryAddress}, {order.deliveryCity}
                  </span>
                  <small>
                    {order.status.replaceAll('_', ' ')}
                    {order.paymentMethod === 'ONLINE' &&
                      (order.paymentStatus === 'PAID'
                        ? ' · Paid online'
                        : ` · Online payment ${String(order.paymentStatus || '').toLowerCase()}`)}
                  </small>
                </div>
                <strong>₹{order.grandTotal}</strong>
              </li>
            ))}
          </ol>
          <div className="rider-trip-actions">
            {currentTrip.status === 'ASSIGNED' && (
              <button
                className="primary-button"
                disabled={!pickupReady || updating}
                onClick={() => runAction(() => pickupRiderTrip(currentTrip.id))}
                type="button"
              >
                {pickupReady ? 'Confirm pickup' : 'Waiting for restaurant to prepare all orders'}
              </button>
            )}
            {currentTrip.status === 'IN_PROGRESS' && pendingDrop && (
              <ConfirmAction
                key={pendingDrop.id}
                className="primary-button"
                disabled={updating}
                message={
                  pendingDrop.paymentMethod === 'ONLINE'
                    ? `Confirm delivery of order ${pendingDrop.orderNumber}? This order was paid online.`
                    : `Confirm delivery of order ${pendingDrop.orderNumber} and collection of ₹${pendingDrop.grandTotal} in cash?`
                }
                confirmLabel={
                  pendingDrop.paymentMethod === 'ONLINE'
                    ? 'Confirm delivery'
                    : 'Confirm delivery and cash'
                }
                onConfirm={deliverNextDrop}
              >
                {pendingDrop.paymentMethod === 'ONLINE'
                  ? 'Deliver next order · paid online'
                  : `Deliver next order · collect ₹${pendingDrop.grandTotal}`}
              </ConfirmAction>
            )}
          </div>
        </article>
      ) : trips.length ? (
        <div className="rider-trip-list">
          {trips.map((trip) => (
            <article className="rider-trip-card" key={trip.id}>
              <header className="rider-trip-header">
                <div>
                  <p className="eyebrow">
                    {trip.deliveryType} delivery ·{' '}
                    {trip.orders.filter((order) => order.status !== 'CANCELLED').length}{' '}
                    {trip.orders.filter((order) => order.status !== 'CANCELLED').length === 1
                      ? 'drop'
                      : 'drops'}
                  </p>
                  <h2>{trip.restaurant}</h2>
                  {trip.restaurantAddress && (
                    <p className="restaurant-order-meta">
                      Pickup: {trip.restaurantAddress}
                      {trip.restaurantCity ? `, ${trip.restaurantCity}` : ''}
                    </p>
                  )}
                </div>
                <button
                  className="primary-button"
                  disabled={!available || updating}
                  onClick={() => runAction(() => acceptRiderTrip(trip.id))}
                  type="button"
                >
                  Accept trip
                </button>
              </header>
              <ul className="rider-trip-preview">
                {trip.orders
                  .filter((order) => order.status !== 'CANCELLED')
                  .map((order) => (
                    <li key={order.id}>
                      <span>
                        {order.deliveryAddress}, {order.deliveryCity}
                      </span>
                      <span>₹{order.grandTotal}</span>
                    </li>
                  ))}
              </ul>
            </article>
          ))}
        </div>
      ) : (
        <div className="restaurant-orders-empty">
          <h2>{available ? 'No trips available right now' : 'You are offline'}</h2>
          <p>
            {available
              ? 'Closed trips will appear here when restaurants have orders ready.'
              : 'Go available when you are ready to accept deliveries.'}
          </p>
        </div>
      )}
      <HistoryPanel role="RIDER" />
    </section>
  );
}
