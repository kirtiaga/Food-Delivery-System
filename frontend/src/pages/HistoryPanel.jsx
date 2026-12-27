import { useCallback, useEffect, useState } from 'react';

import { getRestaurantOrderHistory, getRiderTripHistory } from '../api.js';

export function HistoryPanel({ role }) {
  const [open, setOpen] = useState(false);
  const [entries, setEntries] = useState([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');
  const isRider = role === 'RIDER';

  const load = useCallback(async () => {
    setLoading(true);
    setError('');
    try {
      const response = isRider ? await getRiderTripHistory() : await getRestaurantOrderHistory();
      setEntries((isRider ? response.trips : response.orders) || []);
    } catch {
      setError('We couldn’t load your history. Please try again.');
    } finally {
      setLoading(false);
    }
  }, [isRider]);

  useEffect(() => {
    if (!open) return undefined;
    const timer = window.setTimeout(load, 0);
    return () => window.clearTimeout(timer);
  }, [open, load]);

  return (
    <section className="history-panel" aria-label={isRider ? 'Delivery history' : 'Order history'}>
      <details
        onToggle={(event) => {
          const isOpen = event.currentTarget.open;
          if (isOpen) setLoading(true);
          setOpen(isOpen);
        }}
      >
        <summary>{isRider ? 'Delivery history' : 'Order history'}</summary>
        {open && (
          <div className="history-content">
            <button className="secondary-button" disabled={loading} onClick={load} type="button">
              Refresh history
            </button>
            {loading ? (
              <p role="status">Loading history...</p>
            ) : error ? (
              <p className="form-error" role="alert">
                {error}
              </p>
            ) : entries.length === 0 ? (
              <p>{isRider ? 'No completed deliveries yet.' : 'No previous orders yet.'}</p>
            ) : (
              <ul className="history-list">
                {entries.map((entry) => (
                  <li key={entry.id}>
                    <div>
                      <strong>
                        {isRider
                          ? `Trip #${entry.id} · ${entry.restaurant}`
                          : `Order ${entry.orderNumber}`}
                      </strong>
                      <span>
                        {entry.deliveryType} · {entry.status.replaceAll('_', ' ')}
                      </span>
                      {!isRider && entry.placedAt && (
                        <small>{new Date(entry.placedAt).toLocaleString()}</small>
                      )}
                    </div>
                    <strong>
                      ₹
                      {isRider
                        ? entry.orders
                            .filter((order) => order.status === 'DELIVERED')
                            .reduce((sum, order) => sum + Number(order.grandTotal), 0)
                            .toFixed(2)
                        : entry.grandTotal}
                    </strong>
                  </li>
                ))}
              </ul>
            )}
          </div>
        )}
      </details>
    </section>
  );
}
