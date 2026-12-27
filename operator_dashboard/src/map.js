/**
 * Geospatial coordinate projection and crisp vector fleet map renderer.
 * Works offline without third-party map tiles while preserving lat/lng accuracy.
 */

export function computeGeoBounds(points) {
  if (!points || points.length === 0) {
    return { minLat: 12.95, maxLat: 13.0, minLng: 77.55, maxLng: 77.64 };
  }
  let minLat = Infinity;
  let maxLat = -Infinity;
  let minLng = Infinity;
  let maxLng = -Infinity;
  for (const pt of points) {
    if (typeof pt.latitude !== "number" || typeof pt.longitude !== "number") continue;
    minLat = Math.min(minLat, pt.latitude);
    maxLat = Math.max(maxLat, pt.latitude);
    minLng = Math.min(minLng, pt.longitude);
    maxLng = Math.max(maxLng, pt.longitude);
  }
  const latPad = Math.max((maxLat - minLat) * 0.18, 0.005);
  const lngPad = Math.max((maxLng - minLng) * 0.18, 0.005);
  return {
    minLat: minLat - latPad,
    maxLat: maxLat + latPad,
    minLng: minLng - lngPad,
    maxLng: maxLng + lngPad,
  };
}

export function projectCoordinates(lat, lng, bounds, width = 640, height = 320, padding = 28) {
  const usableW = Math.max(1, width - padding * 2);
  const usableH = Math.max(1, height - padding * 2);
  const lngSpan = Math.max(1e-6, bounds.maxLng - bounds.minLng);
  const latSpan = Math.max(1e-6, bounds.maxLat - bounds.minLat);

  const x = padding + ((lng - bounds.minLng) / lngSpan) * usableW;
  const y = height - padding - ((lat - bounds.minLat) / latSpan) * usableH;
  return { x: Math.round(x * 10) / 10, y: Math.round(y * 10) / 10 };
}

export function renderFleetSvgMap(vehicles = [], stops = []) {
  const width = 680;
  const height = 320;
  const allPts = [...vehicles, ...stops];
  const bounds = computeGeoBounds(allPts);

  const stopDots = stops
    .map((s) => {
      const { x, y } = projectCoordinates(s.latitude, s.longitude, bounds, width, height);
      return `<g>
        <circle cx="${x}" cy="${y}" r="4" fill="#173B65" opacity="0.7" />
        <text x="${x + 7}" y="${y + 3}" font-size="10" fill="currentColor" opacity="0.72">${escapeXml(s.stop_code || s.name || "")}</text>
      </g>`;
    })
    .join("");

  const vehiclePins = vehicles
    .map((v) => {
      const { x, y } = projectCoordinates(v.latitude, v.longitude, bounds, width, height);
      const color = v.is_ev ? "#25B779" : "#173B65";
      const ring = v.is_simulated ? "#F59E0B" : "#FFFFFF";
      const label = `${v.bus_code || v.vehicle_id.slice(0, 6)} (${Math.round(v.speed_kmh || 0)} km/h)`;
      return `<g>
        <circle cx="${x}" cy="${y}" r="11" fill="${color}" stroke="${ring}" stroke-width="2.5" />
        <text x="${x + 14}" y="${y + 4}" font-size="11" font-weight="700" fill="currentColor">${escapeXml(label)}</text>
      </g>`;
    })
    .join("");

  return `<svg viewBox="0 0 ${width} ${height}" style="width:100%;height:320px;border-radius:12px;background:var(--rv-surface-alt);border:1px solid var(--rv-border)">
    <defs>
      <pattern id="rvGrid" width="32" height="32" patternUnits="userSpaceOnUse">
        <path d="M 32 0 L 0 0 0 32" fill="none" stroke="currentColor" stroke-opacity="0.06" stroke-width="1"/>
      </pattern>
    </defs>
    <rect width="100%" height="100%" fill="url(#rvGrid)" />
    ${stopDots}
    ${vehiclePins}
    <text x="14" y="${height - 12}" font-size="11" fill="currentColor" opacity="0.7">
      Green = EV | Blue = Non-EV | Amber ring = Dev GPS Simulator | White ring = Device GPS
    </text>
  </svg>`;
}

function escapeXml(str) {
  return String(str)
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;");
}
