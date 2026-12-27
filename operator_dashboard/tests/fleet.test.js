import test from "node:test";
import assert from "node:assert/strict";

import { FleetApiClient, assertOperatorOrAdminRole, summarizeFleetMetrics } from "../src/api.js";
import { computeGeoBounds, projectCoordinates, renderFleetSvgMap } from "../src/map.js";

test("assertOperatorOrAdminRole enforces RBAC", () => {
  assert.equal(assertOperatorOrAdminRole({ role: "operator" }).role, "operator");
  assert.equal(assertOperatorOrAdminRole({ role: "admin" }).role, "admin");
  assert.throws(() => assertOperatorOrAdminRole({ role: "passenger" }), /restricted/i);
  assert.throws(() => assertOperatorOrAdminRole(null), /anonymous/i);
});

test("summarizeFleetMetrics computes EV share and active percentages accurately", () => {
  const summary = summarizeFleetMetrics({
    total_vehicles: 4,
    active_vehicles: 3,
    ev_vehicles: 3,
    open_maintenance_count: 1,
  });
  assert.deepEqual(summary, {
    totalVehicles: 4,
    activeVehicles: 3,
    evSharePct: 75,
    activeRatePct: 75,
    openMaintenance: 1,
  });
});

test("geospatial projection renders deterministic SVG vehicle markers", () => {
  const vehicles = [
    { vehicle_id: "v1", bus_code: "EV-101", latitude: 12.976, longitude: 77.571, speed_kmh: 28, is_ev: true, is_simulated: true },
  ];
  const bounds = computeGeoBounds(vehicles);
  const pt = projectCoordinates(12.976, 77.571, bounds, 680, 320);
  assert.ok(pt.x > 0 && pt.x < 680);
  assert.ok(pt.y > 0 && pt.y < 320);

  const svg = renderFleetSvgMap(vehicles, []);
  assert.match(svg, /EV-101/);
  assert.match(svg, /Dev GPS Simulator/);
});

test("FleetApiClient attaches Authorization header and verifies operator session", async () => {
  let capturedUrl = "";
  let capturedHeaders = {};
  const mockFetch = async (url, init) => {
    capturedUrl = url;
    capturedHeaders = init.headers;
    return {
      ok: true,
      text: async () => JSON.stringify({ authenticated: true, user: { role: "operator", full_name: "Ops Lead" } }),
    };
  };
  const client = new FleetApiClient("http://127.0.0.1:8000/", "op-token", mockFetch);
  const user = await client.verifySession();
  assert.equal(capturedUrl, "http://127.0.0.1:8000/api/v1/auth/session");
  assert.equal(capturedHeaders.Authorization, "Bearer op-token");
  assert.equal(user.role, "operator");
});
