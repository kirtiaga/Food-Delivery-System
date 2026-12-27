import './order-progress.css';

const STEPS = [
  ['ACCEPTED', 'Accepted'],
  ['PREPARING', 'Preparing'],
  ['PREPARED', 'Prepared'],
  ['OUT_FOR_DELIVERY', 'On the way'],
  ['DELIVERED', 'Delivered'],
];

export function OrderProgress({ status }) {
  if (status === 'CANCELLED') return null;
  const current = STEPS.findIndex(([value]) => value === status);

  return (
    <ol aria-label="Order progress" className="order-progress">
      {STEPS.map(([value, label], index) => {
        const complete = current >= 0 && (index < current || status === 'DELIVERED');
        const active = index === current && status !== 'DELIVERED';
        return (
          <li
            aria-current={active ? 'step' : undefined}
            className={complete ? 'complete' : active ? 'active' : ''}
            key={value}
          >
            <span aria-hidden="true" className="order-progress-marker">
              {complete ? '✓' : index + 1}
            </span>
            <span>{label}</span>
            <span className="order-progress-state">
              {complete ? 'Completed' : active ? 'Current' : 'Upcoming'}
            </span>
          </li>
        );
      })}
    </ol>
  );
}
