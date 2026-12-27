import { NewAccountTab } from './NewAccountTab.jsx';
import { SignOutButton } from './SignOutButton.jsx';
import { ThemeSelector } from './ThemeSelector.jsx';
import { useCallback, useEffect, useRef, useState } from 'react';
import { Link, Navigate, useParams, useSearchParams } from 'react-router-dom';
import { LocationPrecision } from './LocationPrecision.jsx';
import { OnlinePayment } from './OnlinePayment.jsx';
import { CustomerOrderReviewForm } from './CustomerOrderReviewForm.jsx';
import { ConfirmAction } from './ConfirmAction.jsx';
import { EstimatedDelivery } from './DeliveryPreview.jsx';
import { cancelCustomerOrder, getCustomerOrder, getCustomerOrders } from '../api.js';
import { useAuth } from '../context/appContexts.js';
import { LoadingState } from './SharedLayout.jsx';
import { usePolling } from '../usePolling.js';
import {
  deliveryTypeLabel,
  orderStatusLabel,
  paymentLabel,
  tripStatusLabel,
} from '../orderStatus.js';
import { OrderProgress } from './OrderProgress.jsx';
import './order-menu-ui.css';

const CUSTOMER_ORDERS_PAGE_SIZE = 20;

export function CustomerOrdersPage() {
  const { orderId } = useParams();
  const [searchParams] = useSearchParams();
  const { user, loading: sessionLoading } = useAuth();
  const [orders, setOrders] = useState([]);
  const [order, setOrder] = useState(null);
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const [now, setNow] = useState(0);
  const [loadedView, setLoadedView] = useState(null);
  const [orderOffset, setOrderOffset] = useState(0);
  const [hasMoreOrders, setHasMoreOrders] = useState(false);
  const [cancelError, setCancelError] = useState('');
  const loadRequestId = useRef(0);
  const currentView = orderId || `list-${orderOffset}`;

  const fetchOrders = useCallback(async () => {
    const requestId = ++loadRequestId.current;
    setError('');
    try {
      if (orderId) {
        const response = await getCustomerOrder(orderId);
        if (requestId !== loadRequestId.current) return;
        setOrder(response.order);
      } else {
        const response = await getCustomerOrders({
          limit: CUSTOMER_ORDERS_PAGE_SIZE,
          offset: orderOffset,
        });
        if (requestId !== loadRequestId.current) return;
        setOrders(response.orders);
        setHasMoreOrders(Boolean(response.pagination?.hasMore));
      }
      setLoadedView(orderId || `list-${orderOffset}`);
    } catch {
      if (requestId !== loadRequestId.current) return;
      setError(
        orderId
          ? 'We couldn’t load this order. It may not belong to your account.'
          : 'We couldn’t load your orders right now.',
      );
    } finally {
      if (requestId === loadRequestId.current) setLoading(false);
    }
  }, [orderId, orderOffset]);

  const load = usePolling(fetchOrders, orderId ? 7000 : 15000, () => setLoading(true));

  useEffect(() => {
    const initialTick = window.setTimeout(() => setNow(Date.now()), 0);
    const interval = window.setInterval(() => setNow(Date.now()), 1000);
    return () => {
      window.clearTimeout(initialTick);
      window.clearInterval(interval);
    };
  }, []);

  if (sessionLoading) return <LoadingState />;
  if (!user) return <Navigate to="/login" replace />;
  if (user.role !== 'CUSTOMER') {
    return <Navigate to="/login" replace state={{ routeAccessIssue: 'forbidden' }} />;
  }

  async function cancelOrder() {
    if (!order) return;
    setBusy(true);
    setCancelError('');
    try {
      await cancelCustomerOrder(order.id);
      await load();
    } catch (failure) {
      setCancelError(
        failure?.status === 503 && failure.message
          ? failure.message
          : 'This order can no longer be cancelled. Refresh its status and try again.',
      );
    } finally {
      setBusy(false);
    }
  }

  function changeOrderPage(nextOffset) {
    setLoading(true);
    setError('');
    setOrderOffset(nextOffset);
  }

  function tripCountdown() {
    if (!order?.trip || order.trip.status !== 'OPEN') return null;
    const remainingSeconds = Math.max(
      0,
      Math.ceil((new Date(order.trip.closesAt).getTime() - now) / 1000),
    );
    return `${Math.floor(remainingSeconds / 60)}:${String(remainingSeconds % 60).padStart(2, '0')}`;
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
          <Link className="secondary-button button-link" to="/checkout">
            Cart and checkout
          </Link>
          <Link className="secondary-button button-link" to="/orders">
            My orders
          </Link>
          <NewAccountTab />
          <ThemeSelector />
          <SignOutButton />
        </div>
      </header>
      <section className="customer-orders-panel">
        <div className="customer-orders-toolbar">
          <Link className="secondary-button button-link" to={orderId ? '/orders' : '/'}>
            <span aria-hidden="true">←</span>
            {orderId ? 'Back to my orders' : 'Back to restaurants'}
          </Link>
          <button className="secondary-button button-link" onClick={load} type="button">
            <span aria-hidden="true">↻</span>
            Refresh {orderId ? 'order' : 'orders'}
          </button>
        </div>
        <div className="customer-orders-intro">
          <p className="eyebrow">Your orders</p>
          <h1>{orderId ? 'Order tracking' : 'My orders'}</h1>
          <p>
            {orderId
              ? 'Follow your order and review its delivery and payment details.'
              : 'Select an order to track its delivery and view the details.'}
          </p>
        </div>
        {error && (
          <>
            <p className="form-error" role="alert">
              {error}
            </p>
            {!loading && loadedView === currentView && (
              <button className="secondary-button" onClick={load} type="button">
                Try again
              </button>
            )}
          </>
        )}
        {orderId && cancelError && (
          <p className="form-error" role="alert">
            {cancelError}
          </p>
        )}
        {loading ? (
          <LoadingState message="Loading orders..." />
        ) : error && loadedView !== currentView ? (
          <div className="restaurant-orders-empty">
            <h2>Orders couldn’t load</h2>
            <button className="secondary-button" onClick={load} type="button">
              Try again
            </button>
          </div>
        ) : orderId ? (
          order ? (
            <article className="customer-order-card">
              <header className="customer-order-heading">
                <div>
                  <p className="eyebrow">
                    {order.restaurant} · {deliveryTypeLabel(order.deliveryType)}
                  </p>
                  <h2>Order {order.orderNumber}</h2>
                  <p className="restaurant-order-meta">
                    Placed {new Date(order.placedAt).toLocaleString()}
                  </p>
                </div>
                <span className={`order-status status-${order.status.toLowerCase()}`}>
                  {orderStatusLabel(order.status)}
                </span>
              </header>
              <EstimatedDelivery order={order} />
              <OrderProgress status={order.status} />
              <ol aria-label="Order status history" className="customer-order-timeline">
                {order.history.map((entry, index) => (
                  <li key={`${entry.changedAt}-${index}`}>
                    <span aria-hidden="true" className="timeline-marker" />
                    <div>
                      <strong>{orderStatusLabel(entry.status)}</strong>
                      <time dateTime={entry.changedAt}>
                        {new Date(entry.changedAt).toLocaleString()}
                      </time>
                      {entry.note && <p>{entry.note}</p>}
                    </div>
                  </li>
                ))}
              </ol>
              {order.deliveryType === 'SAVER' && order.trip && (
                <section className="customer-trip-summary" aria-label="Saver trip status">
                  <div>
                    <p className="eyebrow">Saver delivery</p>
                    <strong>{tripStatusLabel(order.trip.status)}</strong>
                  </div>
                  <div>
                    <span>Orders in trip</span>
                    <strong>{order.trip.orderCount} of 4</strong>
                  </div>
                  {tripCountdown() !== null && (
                    <div>
                      <span>Batch closes in</span>
                      <strong aria-live="off">{tripCountdown()}</strong>
                    </div>
                  )}
                </section>
              )}
              <div className="customer-order-info">
                <div>
                  <h3>Delivery address</h3>
                  <p>
                    {order.deliveryAddress}, {order.deliveryCity}
                  </p>
                  <LocationPrecision precision={order.locationPrecision} />
                </div>
                <div>
                  <h3>Payment</h3>
                  <p>{paymentLabel(order.paymentMethod, order.paymentStatus)}</p>
                  <OnlinePayment
                    key={order.id}
                    order={order}
                    returnStatus={searchParams.get('payment')}
                  />
                </div>
              </div>
              <ul className="customer-order-items">
                {order.items.map((item, index) => (
                  <li key={`${item.name}-${index}`}>
                    <span>
                      {item.quantity} × {item.name}
                    </span>
                    <strong>₹{item.lineTotal}</strong>
                  </li>
                ))}
              </ul>
              <p className="customer-order-total">
                Total <strong>₹{order.grandTotal}</strong>
              </p>
              {order.status === 'DELIVERED' && (
                <CustomerOrderReviewForm
                  key={order.id}
                  onSubmitted={load}
                  orderId={order.id}
                  review={order.review}
                />
              )}
              <div className="customer-order-actions">
                <Link className="secondary-button button-link" to="/orders">
                  All orders
                </Link>
                {order.cancellationAllowed && (
                  <ConfirmAction
                    className="secondary-button reject-button"
                    confirmLabel="Yes, cancel order"
                    disabled={busy}
                    key={order.id}
                    message="Cancel this order? This cannot be undone."
                    onConfirm={cancelOrder}
                  >
                    {busy ? 'Cancelling...' : 'Cancel order'}
                  </ConfirmAction>
                )}
              </div>
            </article>
          ) : (
            <div className="restaurant-orders-empty">
              <h2>Order not found</h2>
            </div>
          )
        ) : orders.length ? (
          <div className="customer-orders-list">
            {orders.map((entry) => (
              <Link className="customer-order-list-card" key={entry.id} to={`/orders/${entry.id}`}>
                <span className="customer-order-list-icon" aria-hidden="true">
                  ↗
                </span>
                <span className="customer-order-list-main">
                  <strong>{entry.restaurant}</strong>
                  <small>
                    <span className="order-number">Order {entry.orderNumber}</span>
                    <span className="order-delivery-separator"> · </span>
                    <span className="order-delivery-type">
                      {deliveryTypeLabel(entry.deliveryType)}
                    </span>
                  </small>
                  {entry.placedAt && <small>{new Date(entry.placedAt).toLocaleString()}</small>}
                </span>
                <span className={`order-status status-${entry.status.toLowerCase()}`}>
                  {orderStatusLabel(entry.status)}
                </span>
                <span className="customer-order-list-total">
                  <small>Total</small>
                  <strong>₹{entry.grandTotal}</strong>
                </span>
                <span className="customer-order-list-view">View details →</span>
              </Link>
            ))}
          </div>
        ) : (
          <div className="restaurant-orders-empty">
            <h2>{orderOffset > 0 ? 'No more orders' : 'No orders yet'}</h2>
            <p>Your orders will appear here after checkout.</p>
            <Link className="primary-button button-link" to="/">
              Explore restaurants
            </Link>
          </div>
        )}
        {!orderId &&
          !loading &&
          loadedView === currentView &&
          (orderOffset > 0 || hasMoreOrders) && (
            <nav className="pagination-controls" aria-label="Order history pages">
              <button
                className="secondary-button"
                disabled={orderOffset === 0}
                onClick={() =>
                  changeOrderPage(Math.max(0, orderOffset - CUSTOMER_ORDERS_PAGE_SIZE))
                }
                type="button"
              >
                Newer orders
              </button>
              <span>Page {Math.floor(orderOffset / CUSTOMER_ORDERS_PAGE_SIZE) + 1}</span>
              <button
                className="secondary-button"
                disabled={!hasMoreOrders}
                onClick={() => changeOrderPage(orderOffset + CUSTOMER_ORDERS_PAGE_SIZE)}
                type="button"
              >
                Older orders
              </button>
            </nav>
          )}
        {!orderId && !loading && error && loadedView !== currentView && orderOffset > 0 && (
          <button className="secondary-button" onClick={() => changeOrderPage(0)} type="button">
            Back to newest orders
          </button>
        )}
      </section>
    </main>
  );
}
