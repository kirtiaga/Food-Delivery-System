export function DeliveryPreview({ deliveryType, preview, estimates }) {
  const estimate = preview?.data?.estimates?.[deliveryType] || estimates?.[deliveryType];
  const saver = preview?.data?.saver;

  if (!estimate && !preview) return null;

  return (
    <div className="delivery-preview" aria-live="polite">
      {estimate && (
        <p>
          Estimated delivery:{' '}
          <strong>
            {estimate.minMinutes}–{estimate.maxMinutes} minutes
          </strong>
        </p>
      )}
      {deliveryType === 'SAVER' && saver && (
        <p>
          {saver.willJoinBatch
            ? `Your order can join a nearby Saver batch with ${saver.orderCount} ${
                saver.orderCount === 1 ? 'order' : 'orders'
              }.`
            : 'Your order will start a new Saver batch. Nearby orders may join it.'}
          {saver.willJoinBatch && saver.closesAt && (
            <>
              {' '}
              Batch closes at{' '}
              {new Date(saver.closesAt).toLocaleTimeString([], {
                hour: '2-digit',
                minute: '2-digit',
              })}
              .
            </>
          )}
        </p>
      )}
      {deliveryType === 'SAVER' && preview?.error && (
        <p>The Saver batch preview is unavailable right now. You can still place your order.</p>
      )}
    </div>
  );
}

export function EstimatedDelivery({ order }) {
  if (!order?.estimatedDelivery) return null;
  const from = new Date(order.estimatedDelivery.from);
  const to = new Date(order.estimatedDelivery.to);
  const format = (date) =>
    date.toLocaleTimeString([], {
      hour: '2-digit',
      minute: '2-digit',
    });
  return (
    <p className="estimated-delivery">
      Estimated delivery:{' '}
      <strong>
        {format(from)}–{format(to)}
      </strong>
    </p>
  );
}
