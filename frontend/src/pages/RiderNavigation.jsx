import { useState } from 'react';

function coordinates(order) {
  const latitude = Number(order.latitude);
  const longitude = Number(order.longitude);
  if (
    order.latitude == null ||
    order.longitude == null ||
    !Number.isFinite(latitude) ||
    !Number.isFinite(longitude)
  ) {
    return null;
  }
  return { latitude, longitude };
}

function distanceMeters(a, b) {
  const radians = (value) => (value * Math.PI) / 180;
  const dLat = radians(b.latitude - a.latitude);
  const dLon = radians(b.longitude - a.longitude);
  const h =
    Math.sin(dLat / 2) ** 2 +
    Math.cos(radians(a.latitude)) * Math.cos(radians(b.latitude)) * Math.sin(dLon / 2) ** 2;
  return 6371000 * 2 * Math.asin(Math.min(1, Math.sqrt(h)));
}

function formatDistance(meters) {
  return meters < 1000 ? `${Math.round(meters)} m` : `${(meters / 1000).toFixed(1)} km`;
}

function direction(a, b) {
  const radians = (value) => (value * Math.PI) / 180;
  const lat1 = radians(a.latitude);
  const lat2 = radians(b.latitude);
  const dLon = radians(b.longitude - a.longitude);
  const y = Math.sin(dLon) * Math.cos(lat2);
  const x = Math.cos(lat1) * Math.sin(lat2) - Math.sin(lat1) * Math.cos(lat2) * Math.cos(dLon);
  const bearing = ((Math.atan2(y, x) * 180) / Math.PI + 360) % 360;
  return ['north', 'northeast', 'east', 'southeast', 'south', 'southwest', 'west', 'northwest'][
    Math.round(bearing / 45) % 8
  ];
}

export function RiderNavigation({ trip }) {
  const [location, setLocation] = useState(null);
  const [locating, setLocating] = useState(false);
  const [message, setMessage] = useState('');
  const [confirmingMap, setConfirmingMap] = useState(false);

  const pickup = trip.status === 'ASSIGNED';
  const drop = trip.orders.find((order) => order.status === 'OUT_FOR_DELIVERY');
  const destination = pickup
    ? [trip.restaurant, trip.restaurantAddress, trip.restaurantCity].filter(Boolean).join(', ')
    : drop
      ? `${drop.deliveryAddress}, ${drop.deliveryCity}`
      : '';
  const destinationCoordinates = !pickup && drop ? coordinates(drop) : null;
  const approximate = !pickup && drop?.locationPrecision === 'APPROXIMATE';
  const mapDestination =
    destinationCoordinates && !approximate
      ? `${destinationCoordinates.latitude},${destinationCoordinates.longitude}`
      : destination;

  const points = trip.orders
    .map((order, index) => ({ order, number: index + 1, position: coordinates(order) }))
    .filter((point) => point.order.status !== 'CANCELLED' && point.position);

  const all = points.map((point) => point.position);
  if (location) all.push(location);
  const latitudes = all.map((point) => point.latitude);
  const longitudes = all.map((point) => point.longitude);
  const minLat = Math.min(...latitudes);
  const maxLat = Math.max(...latitudes);
  const minLon = Math.min(...longitudes);
  const maxLon = Math.max(...longitudes);
  const scale = Math.max(maxLat - minLat, maxLon - minLon);
  const centerLat = (minLat + maxLat) / 2;
  const centerLon = (minLon + maxLon) / 2;

  function project(point) {
    if (!scale) return { x: 160, y: 100 };
    return {
      x: 160 + ((point.longitude - centerLon) / scale) * 160,
      y: 100 - ((point.latitude - centerLat) / scale) * 160,
    };
  }

  function locate() {
    setMessage('');
    if (!navigator.geolocation) {
      setMessage('This browser cannot determine your location.');
      return;
    }
    setLocating(true);
    navigator.geolocation.getCurrentPosition(
      ({ coords }) => {
        setLocation({ latitude: coords.latitude, longitude: coords.longitude });
        setLocating(false);
      },
      () => {
        setMessage('We couldn’t get your location. Allow location access and try again.');
        setLocating(false);
      },
      { enableHighAccuracy: true, timeout: 15000, maximumAge: 0 },
    );
  }

  async function copyAddress() {
    try {
      await navigator.clipboard.writeText(destination);
      setMessage('Address copied.');
    } catch {
      setMessage(`Copy this address: ${destination}`);
    }
  }

  if (!destination) return null;

  const remaining =
    destinationCoordinates && location ? distanceMeters(location, destinationCoordinates) : null;

  return (
    <section className="rider-navigation" aria-label="Navigation">
      <h3>{pickup ? 'Navigate to pickup' : 'Navigate to next delivery'}</h3>
      <p>{destination}</p>
      {approximate && (
        <p className="field-hint">
          The map location is approximate. Navigation uses the written delivery address.
        </p>
      )}
      {points.length > 0 && (
        <svg
          className="rider-route-map"
          viewBox="0 0 320 200"
          role="img"
          aria-label="Private diagram of delivery locations, with north at the top"
        >
          <text x="300" y="18" textAnchor="middle" fontSize="12">
            N
          </text>
          <polyline
            points={points
              .map((point) => {
                const p = project(point.position);
                return `${p.x},${p.y}`;
              })
              .join(' ')}
            fill="none"
            stroke="#52766b"
            strokeWidth="2"
            strokeDasharray="5 4"
          />
          {points.map((point) => {
            const p = project(point.position);
            return (
              <g key={point.order.id}>
                <circle
                  cx={p.x}
                  cy={p.y}
                  r="11"
                  fill={point.order.status === 'DELIVERED' ? '#667085' : '#087f5b'}
                />
                <text x={p.x} y={p.y + 4} textAnchor="middle" fontSize="12" fill="#ffffff">
                  {point.number}
                </text>
              </g>
            );
          })}
          {location && (
            <g>
              <circle cx={project(location).x} cy={project(location).y} r="6" fill="#175cd3" />
              <text
                x={Math.min(280, project(location).x + 10)}
                y={Math.max(12, project(location).y - 8)}
                fontSize="12"
                fill="#175cd3"
              >
                You
              </text>
            </g>
          )}
        </svg>
      )}
      {remaining !== null && (
        <p role="status">
          {approximate
            ? `The approximate area is ${formatDistance(remaining)} ${direction(location, destinationCoordinates)} of your last captured location (straight line).`
            : remaining < 10
              ? 'You are at the delivery location.'
              : `Delivery is ${formatDistance(remaining)} ${direction(location, destinationCoordinates)} of your last captured location (straight line).`}
        </p>
      )}
      <div className="inline-actions">
        <button className="secondary-button" type="button" onClick={copyAddress}>
          Copy address
        </button>
        {!pickup && destinationCoordinates && (
          <button className="secondary-button" type="button" onClick={locate} disabled={locating}>
            {locating
              ? 'Finding location...'
              : location
                ? 'Update my location'
                : 'Show my location'}
          </button>
        )}
        {!confirmingMap && (
          <button className="secondary-button" type="button" onClick={() => setConfirmingMap(true)}>
            Open navigation
          </button>
        )}
      </div>
      {confirmingMap && (
        <div className="confirm-action" role="group" aria-label="Open external navigation">
          <p>Opening Google Maps will share this destination with Google: {destination}.</p>
          <div className="inline-actions">
            <a
              className="primary-button button-link"
              href={`https://www.google.com/maps/dir/?${new URLSearchParams({
                api: '1',
                destination: mapDestination,
              }).toString()}`}
              target="_blank"
              rel="noopener noreferrer"
              referrerPolicy="no-referrer"
              onClick={() => window.setTimeout(() => setConfirmingMap(false), 0)}
            >
              Continue to Google Maps
            </a>
            <button
              className="secondary-button"
              type="button"
              onClick={() => setConfirmingMap(false)}
            >
              Go back
            </button>
          </div>
        </div>
      )}
      {message && <p role="status">{message}</p>}
    </section>
  );
}
