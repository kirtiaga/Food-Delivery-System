import './location-precision.css';

const MESSAGES = {
  EXACT: 'Exact map location',
  APPROXIMATE: 'Approximate map location. The rider will use the written delivery address.',
  NONE: 'No map location. The rider will use the written delivery address.',
};

export function LocationPrecision({ precision }) {
  const message = MESSAGES[precision];
  if (!message) return null;
  return <span className="field-hint location-precision">{message}</span>;
}
