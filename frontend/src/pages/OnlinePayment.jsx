import { useEffect, useRef, useState } from 'react';
import { startOnlinePayment } from '../api.js';

export function OnlinePayment({ order, returnStatus }) {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const inFlight = useRef(false);
  const [clock, setClock] = useState(() => Date.now());

  useEffect(() => {
    if (!order.paymentExpiresAt) return undefined;
    const deadline = new Date(order.paymentExpiresAt).getTime();
    const remaining = deadline - Date.now();
    if (!Number.isFinite(deadline) || clock >= deadline) return undefined;
    const timer = window.setTimeout(
      () => setClock(Date.now()),
      Math.min(Math.max(remaining, 0), 2147483647),
    );
    return () => window.clearTimeout(timer);
  }, [order.paymentExpiresAt, clock]);

  useEffect(() => {
    function restore(event) {
      if (event.persisted) {
        inFlight.current = false;
        setBusy(false);
      }
    }
    window.addEventListener('pageshow', restore);
    return () => window.removeEventListener('pageshow', restore);
  }, []);

  if (order.paymentMethod !== 'ONLINE') return null;

  async function pay() {
    if (inFlight.current) return;
    inFlight.current = true;
    setBusy(true);
    setError('');
    try {
      const response = await startOnlinePayment(order.id);
      const url = new URL(response.url);
      if (url.protocol !== 'https:' || url.hostname !== 'checkout.stripe.com') {
        throw new Error('The payment provider returned an invalid checkout link.');
      }
      window.location.assign(url.href);
    } catch (failure) {
      setError(failure.message || 'We couldn’t start the payment. Please try again.');
      inFlight.current = false;
      setBusy(false);
    }
  }

  const awaitingPayment = order.status === 'PLACED' && order.paymentStatus === 'PENDING';
  const deadline = order.paymentExpiresAt ? new Date(order.paymentExpiresAt) : null;
  const expired = Boolean(
    deadline && Number.isFinite(deadline.getTime()) && clock >= deadline.getTime(),
  );
  return (
    <div className="online-payment">
      {order.paymentStatus === 'PAID' && <p role="status">Online payment received.</p>}
      {order.paymentStatus === 'REFUNDED' && (
        <p role="status">A refund has been issued to your original payment method.</p>
      )}
      {awaitingPayment && (
        <>
          <p role="status">
            {returnStatus === 'success'
              ? 'Waiting for payment confirmation. This page updates automatically.'
              : returnStatus === 'cancelled'
                ? 'Payment was not completed. You can pay now or cancel this order.'
                : 'Complete your payment so the restaurant can accept this order.'}
          </p>
          {deadline && Number.isFinite(deadline.getTime()) && (
            <p className="field-hint">
              {expired
                ? 'The payment deadline has passed. This page will update when the order is checked.'
                : `Pay before ${deadline.toLocaleString()}. Unpaid online orders are cancelled automatically after this time.`}
            </p>
          )}
          <p className="field-hint">You’ll be redirected to Stripe to pay securely.</p>
          <button className="primary-button" type="button" disabled={busy || expired} onClick={pay}>
            {busy ? 'Opening payment...' : `Pay ₹${order.grandTotal} online`}
          </button>
        </>
      )}
      {error && (
        <p className="form-error" role="alert">
          {error}
        </p>
      )}
    </div>
  );
}
