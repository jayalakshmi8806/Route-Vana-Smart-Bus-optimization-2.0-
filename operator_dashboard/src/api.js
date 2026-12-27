/**
 * RouteVana Fleet API client, RBAC helper, and fleet summary calculations.
 */

export const ALLOWED_FLEET_ROLES = new Set(["operator", "admin"]);

export function assertOperatorOrAdminRole(user) {
  if (!user || !ALLOWED_FLEET_ROLES.has(user.role)) {
    const role = user?.role ?? "anonymous";
    throw new Error(`Access restricted to Operator or Admin roles (current role: ${role}).`);
  }
  return user;
}

export function summarizeFleetMetrics(overview) {
  const total = Number(overview?.total_vehicles ?? 0);
  const ev = Number(overview?.ev_vehicles ?? 0);
  const active = Number(overview?.active_vehicles ?? 0);
  return {
    totalVehicles: total,
    activeVehicles: active,
    evSharePct: total > 0 ? Math.round((ev / total) * 1000) / 10 : 0,
    activeRatePct: total > 0 ? Math.round((active / total) * 1000) / 10 : 0,
    openMaintenance: Number(overview?.open_maintenance_count ?? 0),
  };
}

export class FleetApiClient {
  constructor(baseUrl = "http://127.0.0.1:8000", token = "", fetchImpl = globalThis.fetch) {
    this.baseUrl = baseUrl.replace(/\/+$/, "");
    this.token = token.trim();
    this.fetchImpl = fetchImpl;
  }

  async request(path, options = {}) {
    if (!this.fetchImpl) {
      throw new Error("Fetch API unavailable.");
    }
    const headers = {
      "Content-Type": "application/json",
      ...(options.headers ?? {}),
    };
    if (this.token) {
      headers.Authorization = `Bearer ${this.token}`;
    }
    const response = await this.fetchImpl(`${this.baseUrl}${path}`, {
      ...options,
      headers,
    });
    const text = await response.text();
    const payload = text ? JSON.parse(text) : null;
    if (!response.ok) {
      const msg = payload?.error?.message || payload?.detail || `HTTP ${response.status}`;
      throw new Error(msg);
    }
    return payload;
  }

  async verifySession() {
    const res = await this.request("/api/v1/auth/session", { method: "POST" });
    assertOperatorOrAdminRole(res.user);
    return res.user;
  }

  getOverview() {
    return this.request("/api/v1/fleet/overview");
  }

  listBuses() {
    return this.request("/api/v1/buses?limit=100");
  }

  createBus(body) {
    return this.request("/api/v1/buses", { method: "POST", body: JSON.stringify(body) });
  }

  updateBus(busId, body) {
    return this.request(`/api/v1/buses/${busId}`, { method: "PATCH", body: JSON.stringify(body) });
  }

  listDrivers() {
    return this.request("/api/v1/fleet/drivers");
  }

  listRoutes() {
    return this.request("/api/v1/routes?active_only=false");
  }

  listSchedules() {
    return this.request("/api/v1/schedules?active_only=false");
  }

  createSchedule(body) {
    return this.request("/api/v1/schedules", { method: "POST", body: JSON.stringify(body) });
  }

  listMaintenance() {
    return this.request("/api/v1/fleet/maintenance");
  }

  createMaintenance(body) {
    return this.request("/api/v1/fleet/maintenance", { method: "POST", body: JSON.stringify(body) });
  }

  completeMaintenance(recordId) {
    return this.request(`/api/v1/fleet/maintenance/${recordId}`, {
      method: "PATCH",
      body: JSON.stringify({ status: "COMPLETED" }),
    });
  }

  listPassengerLoads() {
    return this.request("/api/v1/fleet/passenger-loads");
  }

  getEvStatus() {
    return this.request("/api/v1/green/ev/status");
  }

  getEvAnalytics() {
    return this.request("/api/v1/green/ev/analytics");
  }

  prioritizeEvRoute(routeId, minSoc = 25) {
    return this.request("/api/v1/green/ev/assign", {
      method: "POST",
      body: JSON.stringify({ route_id: routeId, min_soc_percent: minSoc }),
    });
  }

  recordEvEnergy(body) {
    return this.request("/api/v1/green/ev/energy-logs", {
      method: "POST",
      body: JSON.stringify(body),
    });
  }
}
