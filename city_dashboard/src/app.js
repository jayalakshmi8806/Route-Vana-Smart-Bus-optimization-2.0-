import { CityApiClient, summarizeCityMetrics } from "./api.js";
import { renderFleetSvgMap } from "../../operator_dashboard/src/map.js";
import { renderHorizontalBarChart } from "../../operator_dashboard/src/charts.js";
import { SAMPLE_CITY_STATE } from "./sampleData.js";

const state = {
  tab: "overview",
  theme: "light",
  connected: false,
  statusMsg: "Viewing labelled sample city preview. Connect backend + Admin Bearer token for live data.",
  data: structuredClone(SAMPLE_CITY_STATE),
  client: new CityApiClient(),
};

const TABS = [
  { id: "overview", label: "City Network Map" },
  { id: "traffic", label: "Traffic & Demand" },
  { id: "sustainability", label: "EV & Sustainability" },
  { id: "operators", label: "Operators & Alerts" },
];

function escapeHtml(val) {
  return String(val ?? "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;");
}

function statusPill(status) {
  const s = String(status || "").toUpperCase();
  if (["LOW", "ACTIVE", "TRUE"].includes(s)) return `<span class="pill pill-green">${escapeHtml(s)}</span>`;
  if (["MODERATE", "DELAY_WARNING", "EV_NOTICE"].includes(s)) return `<span class="pill pill-amber">${escapeHtml(s)}</span>`;
  if (["HEAVY", "INACTIVE", "FALSE", "SERVICE_ALERT"].includes(s)) return `<span class="pill pill-red">${escapeHtml(s)}</span>`;
  return `<span class="pill pill-blue">${escapeHtml(s || "INFO")}</span>`;
}

async function syncFromBackend() {
  const apiUrl = document.getElementById("apiUrlInput").value.trim();
  const token = document.getElementById("tokenInput").value.trim();
  state.client = new CityApiClient(apiUrl, token);

  try {
    const user = await state.client.verifyAdminSession();
    const [analytics, demand, evAnalytics, operators, alerts] = await Promise.all([
      state.client.getCityAnalytics(),
      state.client.getDemandForecast(),
      state.client.getEvAnalytics(),
      state.client.listOperators(),
      state.client.listAlerts(),
    ]);
    state.connected = true;
    state.data = {
      isSamplePreview: false,
      analytics,
      demand,
      evAnalytics,
      operators,
      alerts,
    };
    state.statusMsg = `Connected to ${apiUrl} as City Admin (${user.full_name}).`;
  } catch (err) {
    state.connected = false;
    state.statusMsg = `City sync failed (${err.message}). Keeping sample preview.`;
  }
  render();
}

function renderOverviewTab() {
  const an = state.data.analytics;
  const kpi = summarizeCityMetrics(an);
  const routeRows = (an.route_performance || [])
    .map(
      (r) => `<tr>
        <td><strong>${escapeHtml(r.route_code)}</strong></td>
        <td>${escapeHtml(r.route_name)}</td>
        <td>${r.active_buses}</td>
        <td>${r.tickets_issued}</td>
        <td>${r.avg_occupancy_pct != null ? `${r.avg_occupancy_pct}%` : "N/A"}</td>
        <td>${statusPill(r.latest_congestion_level)}</td>
      </tr>`
    )
    .join("");

  return `
    <div class="kpi-grid">
      <div class="card"><div class="kpi-label">Active Operators</div><div class="kpi-value">${kpi.activeOperators} / ${kpi.totalOperators}</div></div>
      <div class="card"><div class="kpi-label">Fleet Utilization</div><div class="kpi-value" style="color:var(--rv-eco-green)">${kpi.fleetUtilizationPct}%</div></div>
      <div class="card"><div class="kpi-label">EV Fleet Share</div><div class="kpi-value">${kpi.evSharePct}%</div></div>
      <div class="card"><div class="kpi-label">GPS Streams (Real / Sim)</div><div class="kpi-value">${kpi.deviceGps} / ${kpi.simGps}</div></div>
    </div>
    <div class="grid-2">
      <div class="card">
        <h3 style="margin-bottom:12px">City-Wide Live Bus Map</h3>
        ${renderFleetSvgMap(an.live_vehicles || [], [])}
      </div>
      <div class="card">
        <h3 style="margin-bottom:12px">Route Demand & Ridership</h3>
        ${renderHorizontalBarChart(an.route_performance || [], "tickets_issued", "route_code")}
      </div>
    </div>
    <div class="card">
      <h3 style="margin-bottom:12px">Transport Network Performance</h3>
      <div class="table-wrap">
        <table>
          <thead><tr><th>Route</th><th>Corridor</th><th>Active Buses</th><th>Tickets</th><th>Avg Load</th><th>Congestion</th></tr></thead>
          <tbody>${routeRows}</tbody>
        </table>
      </div>
    </div>
  `;
}

function renderTrafficDemandTab() {
  const segments = (state.data.analytics.traffic_segments || [])
    .map(
      (t) => `<tr>
        <td><strong>${escapeHtml(t.route_code)}</strong></td>
        <td>${escapeHtml(t.route_name)}</td>
        <td>${statusPill(t.congestion_level)}</td>
        <td>${Math.round(t.average_speed_kmh || 0)} km/h</td>
        <td>+${t.predicted_delay_minutes} min</td>
        <td>${escapeHtml(t.data_source)}</td>
      </tr>`
    )
    .join("");
  const dm = state.data.demand || {};
  const recs = (dm.recommendations || []).map((r) => `<li>${escapeHtml(r)}</li>`).join("");
  const alerts = (dm.overcrowding_alerts || []).map((a) => `<li>${escapeHtml(a)}</li>`).join("");

  return `
    <div class="card">
      <h3 style="margin-bottom:12px">Traffic Congestion Segments (Observed vs. Estimated)</h3>
      <div class="table-wrap">
        <table>
          <thead><tr><th>Route</th><th>Name</th><th>Congestion</th><th>Avg Speed</th><th>Est. Delay</th><th>Data Source</th></tr></thead>
          <tbody>${segments}</tbody>
        </table>
      </div>
    </div>
    <div class="grid-2">
      <div class="card">
        <h3 style="margin-bottom:10px">Demand Insights (${escapeHtml(dm.data_source)})</h3>
        <p><strong>Peak Hours (UTC):</strong> ${(dm.peak_hours || []).join(", ") || "None"}</p>
        <p><strong>High-Demand Stops:</strong> ${(dm.high_demand_stops || []).map(escapeHtml).join(", ") || "None"}</p>
        <p><strong>Low-Demand / Underutilized:</strong> ${(dm.low_demand_routes || []).map(escapeHtml).join(", ") || "None"}</p>
      </div>
      <div class="card">
        <h3 style="margin-bottom:10px">Overcrowding & Operator Recommendations</h3>
        <ul>${alerts || "<li>No overcrowding alerts detected.</li>"}</ul>
        <ul>${recs || "<li>No dispatch adjustments needed.</li>"}</ul>
      </div>
    </div>
  `;
}

function renderSustainabilityTab() {
  const an = state.data.analytics;
  const ev = state.data.evAnalytics || {};
  return `
    <div class="kpi-grid">
      <div class="card"><div class="kpi-label">Modelled CO2 Avoided</div><div class="kpi-value" style="color:var(--rv-eco-green)">${an.estimated_network_co2_avoided_kg ?? 0} kg</div></div>
      <div class="card"><div class="kpi-label">Total EV Energy Used</div><div class="kpi-value">${ev.total_energy_kwh ?? an.total_ev_energy_kwh ?? 0} kWh</div></div>
      <div class="card"><div class="kpi-label">Active EVs Ready</div><div class="kpi-value">${ev.active_ev_available ?? 0}</div></div>
      <div class="card"><div class="kpi-label">Ticket Revenue Volume</div><div class="kpi-value">$${an.confirmed_payments_total ?? 0}</div></div>
    </div>
    <div class="card">
      <h3 style="margin-bottom:8px">Carbon Methodology & Transparency Disclosure</h3>
      <p style="color:var(--rv-text-muted);margin:0">${escapeHtml(an.emission_estimate_note)}</p>
    </div>
  `;
}

function renderOperatorsAlertsTab() {
  const opRows = (state.data.operators || [])
    .map(
      (op) => `<tr>
        <td><strong>${escapeHtml(op.agency_name)}</strong></td>
        <td>${escapeHtml(op.license_number)}</td>
        <td>${escapeHtml(op.region_code)}</td>
        <td>${op.active_vehicle_count} / ${op.vehicle_count} (${op.ev_count} EV)</td>
        <td>${op.is_active ? '<span class="pill pill-green">ACTIVE</span>' : '<span class="pill pill-red">SUSPENDED</span>'}</td>
        <td><button class="btn btn-outline toggle-op-btn" data-id="${escapeHtml(op.operator_id)}" data-active="${op.is_active}">${op.is_active ? "Suspend" : "Activate"}</button></td>
      </tr>`
    )
    .join("");

  const alertRows = (state.data.alerts || [])
    .map(
      (a) => `<tr>
        <td>${statusPill(a.category)}</td>
        <td><strong>${escapeHtml(a.title)}</strong></td>
        <td>${escapeHtml(a.body)}</td>
      </tr>`
    )
    .join("");

  return `
    <div class="card">
      <h3 style="margin-bottom:12px">Publish City Service Alert</h3>
      <form id="publishAlertForm" class="form-grid">
        <select class="select" name="category">
          <option value="SERVICE_ALERT">SERVICE_ALERT</option>
          <option value="DELAY_WARNING">DELAY_WARNING</option>
          <option value="EV_NOTICE">EV_NOTICE</option>
          <option value="SYSTEM">SYSTEM</option>
        </select>
        <input class="input" name="title" placeholder="Alert title" required />
        <input class="input" name="body" placeholder="Broadcast message for commuters & operators" required />
        <button class="btn btn-primary" type="submit">Broadcast Alert</button>
      </form>
    </div>
    <div class="grid-2">
      <div class="card">
        <h3 style="margin-bottom:12px">Registered Transit Operators</h3>
        <div class="table-wrap"><table><thead><tr><th>Agency</th><th>License</th><th>Region</th><th>Fleet</th><th>Status</th><th>Action</th></tr></thead><tbody>${opRows}</tbody></table></div>
      </div>
      <div class="card">
        <h3 style="margin-bottom:12px">Active Service Alerts</h3>
        <div class="table-wrap"><table><thead><tr><th>Category</th><th>Title</th><th>Message</th></tr></thead><tbody>${alertRows}</tbody></table></div>
      </div>
    </div>
  `;
}

function attachListeners() {
  document.getElementById("connectBtn")?.addEventListener("click", syncFromBackend);
  document.getElementById("themeToggleBtn")?.addEventListener("click", () => {
    state.theme = state.theme === "light" ? "dark" : "light";
    document.documentElement.setAttribute("data-theme", state.theme);
    render();
  });
  document.querySelectorAll(".nav-btn").forEach((btn) =>
    btn.addEventListener("click", () => {
      state.tab = btn.dataset.tab;
      render();
    })
  );
  document.querySelectorAll(".toggle-op-btn").forEach((btn) =>
    btn.addEventListener("click", async () => {
      if (!state.connected) {
        state.statusMsg = "Connect as City Admin to modify operator status.";
        return render();
      }
      const nextActive = btn.dataset.active !== "true";
      await state.client.updateOperator(btn.dataset.id, { is_active: nextActive });
      await syncFromBackend();
    })
  );
  document.getElementById("publishAlertForm")?.addEventListener("submit", async (e) => {
    e.preventDefault();
    if (!state.connected) {
      state.statusMsg = "Connect as City Admin to publish live service alerts.";
      return render();
    }
    const fd = new FormData(e.target);
    await state.client.publishAlert({
      category: fd.get("category"),
      title: fd.get("title"),
      body: fd.get("body"),
    });
    await syncFromBackend();
  });
}

function render() {
  document.getElementById("navList").innerHTML = TABS.map(
    (t) => `<button class="nav-btn ${state.tab === t.id ? "active" : ""}" data-tab="${t.id}">${t.label}</button>`
  ).join("");

  const view = document.getElementById("viewContainer");
  if (state.tab === "overview") view.innerHTML = renderOverviewTab();
  else if (state.tab === "traffic") view.innerHTML = renderTrafficDemandTab();
  else if (state.tab === "sustainability") view.innerHTML = renderSustainabilityTab();
  else view.innerHTML = renderOperatorsAlertsTab();

  document.getElementById("statusText").textContent = state.statusMsg;
  const badge = document.getElementById("provenanceBadge");
  badge.className = `pill ${state.data.isSamplePreview ? "pill-amber" : "pill-green"}`;
  badge.textContent = state.data.isSamplePreview ? "SAMPLE PREVIEW" : "LIVE BACKEND";
  attachListeners();
}

render();
