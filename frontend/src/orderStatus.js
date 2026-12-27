const ORDER_STATUS_LABELS = {
  PLACED: 'PLACED',
  ACCEPTED: 'ACCEPTED',
  PREPARING: 'PREPARING',
  PREPARED: 'PREPARED',
  OUT_FOR_DELIVERY: 'ON THE WAY',
  DELIVERED: 'DELIVERED',
  CANCELLED: 'CANCELLED',
};

export function orderStatusLabel(status) {
  return ORDER_STATUS_LABELS[status] || status.replaceAll('_', ' ');
}
