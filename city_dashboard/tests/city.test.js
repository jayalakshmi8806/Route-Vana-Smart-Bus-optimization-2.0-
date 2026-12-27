import test from "node:test";
import assert from "node:assert/strict";

import { CityApiClient, assertAdminRole, summarizeCityMetrics } from "../src/api.js";

test("assertAdminRole restricts access strictly to admin", () => {
  assert.equal(assertAdminRole({ role: "admin" }).role, "admin");
  assert.throws(() => assertAdminRole({ role: "operator" }), /Administrator/i);
  assert.throws(() => assertAdminRole({ role: "passenger" }), /Administrator/i);
});

test("summarizeCityMetrics computes utilization and GPS provenance totals", () => {
  const kpi = summarizeCityMetrics({
    total_operators: 2,
    active_operators: 2,
    total_vehicles: 8,
    active_vehicles: 6,
    ev_fleet_share_percent: 62.5,
    estimated_network_co2_avoided_kg: 189.4,
    device_gps_count: 1,
    simulated_gps_count: 2,
  });
  assert.deepEqual(kpi, {
    totalOperators: 2,
    activeOperators: 2,
    fleetUtilizationPct: 75,
    evSharePct: 62.5,
    avoidedCo2Kg: 189.4,
    telemetryTotal: 3,
    deviceGps: 1,
    simGps: 2,
  });
});

test("CityApiClient calls admin analytics endpoint with Bearer token", async () => {
  let calledUrl = "";
  const client = new CityApiClient("http://127.0.0.1:8000", "admin-token", async (url, init) => {
    calledUrl = url;
    assert.equal(init.headers.Authorization, "Bearer admin-token");
    return {
      ok: true,
      text: async () => JSON.stringify({ total_operators: 1, total_vehicles: 4 }),
    };
  });
  const data = await client.getCityAnalytics();
  assert.equal(calledUrl, "http://127.0.0.1:8000/api/v1/analytics/city");
  assert.equal(data.total_vehicles, 4);
});
