import { orderStatusLabel, tripStatusLabel } from '../orderStatus.js';

const batchActions = {
  ACCEPTED: 'Accept all orders',
  PREPARING: 'Start preparing all orders',
  PREPARED: 'Mark all orders as prepared',
};

export function RestaurantBatches({ orders, updatingId, onChange }) {
  const batches = new Map();
  for (const order of orders) {
    if (!order.trip) continue;
    if (!batches.has(order.trip.id)) {
      batches.set(order.trip.id, { trip: order.trip, restaurant: order.restaurant, orders: [] });
    }
    batches.get(order.trip.id).orders.push(order);
  }
  if (batches.size === 0) return null;

  return (
    <section className="restaurant-batches" aria-labelledby="restaurant-batches-title">
      <h2 id="restaurant-batches-title">Batches and trips</h2>
      <div className="restaurant-batch-grid">
        {[...batches.values()].map(({ trip, restaurant, orders: batchOrders }) => {
          const allPlaced = batchOrders.every((order) => order.status === 'PLACED');
          const allAccepted = batchOrders.every((order) => order.status === 'ACCEPTED');
          const allPreparing = batchOrders.every((order) => order.status === 'PREPARING');
          const nextStatus = allPlaced
            ? 'ACCEPTED'
            : allAccepted
              ? 'PREPARING'
              : allPreparing
                ? 'PREPARED'
                : null;
          const awaitingPayment = batchOrders.some(
            (order) => order.paymentMethod === 'ONLINE' && order.paymentStatus !== 'PAID',
          );
          return (
            <article className="restaurant-batch-card" key={trip.id}>
              <h3>
                {trip.deliveryType === 'SAVER' ? 'Saver batch' : 'Express trip'} #{trip.id}
              </h3>
              <p>
                {restaurant} · {tripStatusLabel(trip.status)}
              </p>
              <p>
                {trip.orderCount} {trip.orderCount === 1 ? 'order' : 'orders'}
                {trip.status === 'OPEN' && trip.closesAt
                  ? ` · closes at ${new Date(trip.closesAt).toLocaleTimeString([], {
                      hour: '2-digit',
                      minute: '2-digit',
                    })}`
                  : ''}
              </p>
              <ul>
                {batchOrders.map((order) => (
                  <li key={order.id}>
                    {order.orderNumber} · {orderStatusLabel(order.status)}
                  </li>
                ))}
              </ul>
              {batchOrders.length > 1 && nextStatus && awaitingPayment && (
                <p className="field-hint">
                  Waiting for online payment before accepting this batch.
                </p>
              )}
              {batchOrders.length > 1 && nextStatus && (
                <button
                  className="secondary-button"
                  disabled={updatingId !== null || awaitingPayment}
                  onClick={() => onChange(trip.id, nextStatus)}
                  type="button"
                >
                  {batchActions[nextStatus]}
                </button>
              )}
            </article>
          );
        })}
      </div>
    </section>
  );
}
