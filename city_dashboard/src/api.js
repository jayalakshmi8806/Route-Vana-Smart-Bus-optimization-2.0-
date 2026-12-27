/**
 * RouteVana City API client, Admin RBAC guard, and city KPI aggregation helpers.
 */

export function assertAdminRole(user) {
  if (!user || user.role !== "admin") {
    const role = user?.role ?? "anonymous";
    throw new Error(`Access restricted to City Administrator role (current role: ${role}).`);
  }
  return user;
}

export function summarizeCityMetrics(analytics) {
  const vehicles = Number(analytics?.total_vehicles ?? 0);
  const active = Number(analytics?.active_vehicles ?? 0);
  const deviceGps = Number(analytics?.device_gps_count ?? 0);
  const simGps = Number(analytics?.simulated_gps_count ?? 0);
  return {
    totalOperators: Number(analytics?.total_operators ?? 0),
    activeOperators: Number(analytics?.active_operators ?? 0),
    fleetUtilizationPct: vehicles > 0 ? Math.round((active / vehicles) * 1000) / 10 : 0,
    evSharePct: Number(analytics?.ev_fleet_share_percent ?? 0),
    avoidedCo2Kg: Number(analytics?.estimated_network_co2_avoided_kg ?? 0),
    telemetryTotal: deviceGps + simGps,
    deviceGps,
    simGps,
  };
}

export class CityApiClient {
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

  async verifyAdminSession() {
    const res = await this.request("/api/v1/auth/session", { method: "POST" });
    assertAdminRole(res.user);
    return res.user;
  }

  getCityAnalytics() {
    return this.request("/api/v1/analytics/city");
  }

  getDemandForecast() {
    return this.request("/api/v1/analytics/demand?use_sample_if_empty=true");
  }

  getEvAnalytics() {
    return this.request("/api/v1/green/ev/analytics");
  }

  listOperators() {
    return this.request("/api/v1/city/operators");
  }

  updateOperator(operatorId, body) {
    return this.request(`/api/v1/city/operators/${operatorId}`, {
      method: "PATCH",
      body: JSON.stringify(body),
    });
  }

  listAlerts() {
    return this.request("/api/v1/notifications/alerts");
  }

  publishAlert(body) {
    return this.request("/api/v1/notifications/alerts", {
      method: "POST",
      body: JSON.stringify(body),
    });
  }
}
