const ORDER_STATUS_LABELS = {
  PLACED: 'Placed',
  ACCEPTED: 'Accepted',
  PREPARING: 'Preparing',
  PREPARED: 'Prepared',
  OUT_FOR_DELIVERY: 'On the way',
  DELIVERED: 'Delivered',
  CANCELLED: 'Cancelled',
};

const TRIP_STATUS_LABELS = {
  OPEN: 'Open for more orders',
  CLOSED: 'Waiting for a rider',
  ASSIGNED: 'Rider assigned',
  IN_PROGRESS: 'On the way',
  COMPLETED: 'Completed',
  CANCELLED: 'Cancelled',
};

const PAYMENT_STATUS_LABELS = {
  PENDING: 'Pending',
  PAID: 'Paid',
  FAILED: 'Failed',
  CANCELLED: 'Cancelled',
  REFUNDED: 'Refunded',
};

function readable(value) {
  const text = String(value || '')
    .replaceAll('_', ' ')
    .toLowerCase();
  return text.charAt(0).toUpperCase() + text.slice(1);
}

export function orderStatusLabel(status) {
  return ORDER_STATUS_LABELS[status] || readable(status);
}

export function tripStatusLabel(status) {
  return TRIP_STATUS_LABELS[status] || readable(status);
}

export function deliveryTypeLabel(type) {
  return readable(type);
}

export function paymentLabel(method, status) {
  const methodLabel =
    method === 'COD'
      ? 'Cash on delivery'
      : method === 'ONLINE'
        ? 'Online payment'
        : readable(method);
  const statusLabel =
    method === 'COD' && status === 'PENDING'
      ? 'Pay when delivered'
      : PAYMENT_STATUS_LABELS[status] || readable(status);
  return `${methodLabel} · ${statusLabel}`;
}
