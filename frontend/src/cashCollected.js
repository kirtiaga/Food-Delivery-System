export function cashCollected(orders) {
  return orders
    .filter((order) => order.status === 'DELIVERED' && order.paymentMethod !== 'ONLINE')
    .reduce((sum, order) => sum + Number(order.grandTotal), 0)
    .toFixed(2);
}
