import { useEffect, useRef, useState } from 'react';
import { loadGoogleMaps } from '../googleMaps.js';

function clamp(value, minimum, maximum) {
  return Math.min(maximum, Math.max(minimum, value));
}

function normalizeLongitude(longitude) {
  if (longitude >= -180 && longitude <= 180) return longitude;
  return ((((longitude + 180) % 360) + 360) % 360) - 180;
}

export function DeliveryMap({ apiKey, center, location, busy, onChange }) {
  const container = useRef(null);
  const mapState = useRef(null);
  const latest = useRef({ center, location, busy, onChange });
  const [status, setStatus] = useState('loading');

  useEffect(() => {
    latest.current = { center, location, busy, onChange };
  });

  useEffect(() => {
    let active = true;
    let cleanup = () => {};

    function authFailure() {
      if (active) setStatus('error');
    }
    const previousAuthFailure = window.gm_authFailure;
    window.gm_authFailure = authFailure;

    loadGoogleMaps(apiKey)
      .then((maps) => {
        if (!active || !container.current) return;
        const initial = latest.current.location || latest.current.center;
        const map = new maps.Map(container.current, {
          center: { lat: initial.latitude, lng: initial.longitude },
          zoom: latest.current.location ? 17 : initial.country ? 5 : 12,
          clickableIcons: false,
          streetViewControl: false,
          mapTypeControl: false,
          fullscreenControl: false,
          gestureHandling: 'cooperative',
        });

        function choose(latitude, longitude) {
          if (latest.current.busy) return;
          latest.current.onChange({
            latitude: clamp(latitude, -90, 90),
            longitude: normalizeLongitude(longitude),
          });
        }

        class DeliveryPin extends maps.OverlayView {
          onAdd() {
            this.element = document.createElement('div');
            this.element.className = 'delivery-map-pin';
            this.element.tabIndex = 0;
            this.element.setAttribute('role', 'button');
            this.element.setAttribute(
              'aria-label',
              'Delivery location pin. Drag or use arrow keys to move it.',
            );
            this.element.innerHTML = '<span aria-hidden="true"></span>';
            this.getPanes().overlayMouseTarget.appendChild(this.element);

            let drag = null;
            this.element.addEventListener('pointerdown', (event) => {
              event.stopPropagation();
              if (latest.current.busy || !this.position) return;
              event.preventDefault();
              const projection = this.getProjection();
              const pixel = projection.fromLatLngToDivPixel(
                new maps.LatLng(this.position.latitude, this.position.longitude),
              );
              drag = {
                x: event.clientX,
                y: event.clientY,
                pixelX: pixel.x,
                pixelY: pixel.y,
              };
              this.element.setPointerCapture(event.pointerId);
            });
            this.element.addEventListener('pointermove', (event) => {
              if (!drag) return;
              event.stopPropagation();
              const point = this.getProjection().fromDivPixelToLatLng(
                new maps.Point(
                  drag.pixelX + event.clientX - drag.x,
                  drag.pixelY + event.clientY - drag.y,
                ),
              );
              if (point) {
                this.position = { latitude: point.lat(), longitude: point.lng() };
                this.draw();
              }
            });
            const endDrag = (event) => {
              if (!drag) return;
              event.stopPropagation();
              drag = null;
              if (this.position) choose(this.position.latitude, this.position.longitude);
            };
            this.element.addEventListener('pointerup', endDrag);
            this.element.addEventListener('pointercancel', endDrag);
            this.element.addEventListener('click', (event) => event.stopPropagation());
            this.element.addEventListener('keydown', (event) => {
              const moves = {
                ArrowUp: [0.0001, 0],
                ArrowDown: [-0.0001, 0],
                ArrowLeft: [0, -0.0001],
                ArrowRight: [0, 0.0001],
              };
              const move = moves[event.key];
              if (!move || !this.position) return;
              event.preventDefault();
              choose(this.position.latitude + move[0], this.position.longitude + move[1]);
            });
          }

          draw() {
            if (!this.element) return;
            if (!this.position) {
              this.element.hidden = true;
              return;
            }
            const pixel = this.getProjection()?.fromLatLngToDivPixel(
              new maps.LatLng(this.position.latitude, this.position.longitude),
            );
            if (!pixel) return;
            this.element.hidden = false;
            this.element.style.left = `${pixel.x}px`;
            this.element.style.top = `${pixel.y}px`;
          }

          onRemove() {
            this.element?.remove();
            this.element = null;
          }
        }

        const pin = new DeliveryPin();
        pin.position = latest.current.location;
        pin.setMap(map);
        const clickListener = map.addListener('click', (event) => {
          if (event.latLng) choose(event.latLng.lat(), event.latLng.lng());
        });
        mapState.current = { map, pin };
        setStatus('ready');
        cleanup = () => {
          clickListener.remove();
          pin.setMap(null);
          maps.event?.clearInstanceListeners(map);
          mapState.current = null;
        };
      })
      .catch(() => {
        if (active) setStatus('error');
      });

    return () => {
      active = false;
      cleanup();
      if (window.gm_authFailure === authFailure) {
        if (previousAuthFailure) window.gm_authFailure = previousAuthFailure;
        else delete window.gm_authFailure;
      }
    };
  }, [apiKey]);

  const latitude = location?.latitude;
  const longitude = location?.longitude;
  useEffect(() => {
    const state = mapState.current;
    if (!state) return;
    if (latitude !== undefined && longitude !== undefined) {
      const position = { latitude, longitude };
      state.pin.position = position;
      state.pin.draw();
      const point = { lat: latitude, lng: longitude };
      const bounds = state.map.getBounds?.();
      if (!bounds || !bounds.contains(point)) state.map.panTo(point);
      if (state.map.getZoom() < 15) state.map.setZoom(17);
    } else {
      state.pin.position = null;
      state.pin.draw();
    }
  }, [latitude, longitude, status]);

  useEffect(() => {
    const state = mapState.current;
    if (!state || latest.current.location || !center) return;
    state.map.setCenter({ lat: center.latitude, lng: center.longitude });
  }, [center]);

  return (
    <div className="delivery-map-wrapper">
      <div
        aria-label="Delivery location map"
        className="delivery-map"
        ref={container}
        role="region"
      />
      {status === 'loading' && (
        <p className="delivery-map-status" role="status">
          Loading map...
        </p>
      )}
      {status === 'error' && (
        <p className="delivery-map-status" role="alert">
          Google Maps could not load. You can still save the typed address or try again later.
        </p>
      )}
      <p className="field-hint">
        {location
          ? 'Drag the pin or click the map to adjust the delivery location.'
          : 'Click the map to place a pin at the delivery location.'}
      </p>
      {status === 'ready' && !location && (
        <button
          className="secondary-button"
          disabled={busy}
          type="button"
          onClick={() => {
            const middle = mapState.current?.map.getCenter();
            if (middle) onChange({ latitude: middle.lat(), longitude: middle.lng() });
          }}
        >
          Place pin at map center
        </button>
      )}
    </div>
  );
}
