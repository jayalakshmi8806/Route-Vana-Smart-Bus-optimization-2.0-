import { FleetApiClient, summarizeFleetMetrics } from "./api.js";
import { renderHorizontalBarChart } from "./charts.js";
import { renderFleetSvgMap } from "./map.js";
import { SAMPLE_FLEET_STATE } from "./sampleData.js";

const state = {
  tab: "overview",
  theme: "light",
  connected: false,
  user: null,
  statusMsg: "Viewing labelled sample fleet preview. Connect backend + Operator/Admin token for live data.",
  data: structuredClone(SAMPLE_FLEET_STATE),
  client: new FleetApiClient(),
};

const TABS = [
  { id: "overview", label: "Overview & GPS Map" },
  { id: "fleet", label: "Fleet & Assignments" },
  { id: "schedules", label: "Schedules & Routes" },
  { id: "maintenance", label: "Maintenance & Loads" },
  { id: "ev", label: "EV Fleet Ops" },
];

function escapeHtml(val) {
  return String(val ?? "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;");
}

function statusPill(status) {
  const s = String(status || "").toUpperCase();
  if (["ACTIVE", "COMPLETED", "LOW", "ON_DUTY"].includes(s)) return `<span class="pill pill-green">${escapeHtml(s)}</span>`;
  if (["CHARGING", "MODERATE", "IN_PROGRESS"].includes(s)) return `<span class="pill pill-amber">${escapeHtml(s)}</span>`;
  if (["MAINTENANCE", "OPEN", "HEAVY", "INACTIVE"].includes(s)) return `<span class="pill pill-red">${escapeHtml(s)}</span>`;
  return `<span class="pill pill-blue">${escapeHtml(s || "UNKNOWN")}</span>`;
}

async function syncFromBackend() {
  const apiUrl = document.getElementById("apiUrlInput").value.trim();
  const token = document.getElementById("tokenInput").value.trim();
  state.client = new FleetApiClient(apiUrl, token);

  try {
    const user = await state.client.verifySession();
    const [overview, buses, drivers, routes, schedules, maintenance, loads, evStatus, evAnalytics] =
      await Promise.all([
        state.client.getOverview(),
        state.client.listBuses(),
        state.client.listDrivers(),
        state.client.listRoutes(),
        state.client.listSchedules(),
        state.client.listMaintenance(),
        state.client.listPassengerLoads(),
        state.client.getEvStatus(),
        state.client.getEvAnalytics(),
      ]);

    state.connected = true;
    state.user = user;
    state.data = {
      isSamplePreview: false,
      overview,
      buses,
      drivers,
      routes,
      schedules,
      maintenance,
      loads,
      evStatus,
      evAnalytics,
    };
    state.statusMsg = `Connected to ${apiUrl} as ${user.full_name} (${user.role}).`;
  } catch (err) {
    state.connected = false;
    state.statusMsg = `Backend sync failed (${err.message}). Keeping local sample preview.`;
  }
  render();
}

function renderOverviewTab() {
  const ov = state.data.overview;
  const metrics = summarizeFleetMetrics(ov);
  const liveRows = (ov.live_vehicles || [])
    .map(
      (v) => `<tr>
        <td><strong>${escapeHtml(v.bus_code || v.vehicle_id)}</strong></td>
        <td>${escapeHtml(v.route_code || "-")}</td>
        <td>${Math.round(v.speed_kmh || 0)} km/h</td>
        <td>${escapeHtml(v.next_stop_name || "-")}</td>
        <td>${Math.round(v.route_progress_pct || 0)}%</td>
        <td>${statusPill(v.occupancy_level)}</td>
        <td>${v.is_simulated ? '<span class="pill pill-amber">SIMULATOR</span>' : '<span class="pill pill-green">DEVICE GPS</span>'}</td>
      </tr>`
    )
    .join("");

  return `
    <div class="kpi-grid">
      <div class="card"><div class="kpi-label">Total Fleet Vehicles</div><div class="kpi-value">${metrics.totalVehicles}</div></div>
      <div class="card"><div class="kpi-label">Active Vehicles</div><div class="kpi-value" style="color:var(--rv-eco-green)">${metrics.activeVehicles}</div></div>
      <div class="card"><div class="kpi-label">EV Fleet Share</div><div class="kpi-value">${metrics.evSharePct}%</div></div>
      <div class="card"><div class="kpi-label">Open Maintenance</div><div class="kpi-value">${metrics.openMaintenance}</div></div>
    </div>
    <div class="grid-2">
      <div class="card">
        <h3 style="margin-bottom:12px">Live GPS Fleet Map</h3>
        ${renderFleetSvgMap(ov.live_vehicles || [], [])}
      </div>
      <div class="card">
        <h3 style="margin-bottom:12px">Route Ticket & Utilization Performance</h3>
        ${renderHorizontalBarChart(ov.route_performance || [], "tickets_issued", "route_code")}
      </div>
    </div>
    <div class="card">
      <h3 style="margin-bottom:12px">Live Vehicle Telemetry</h3>
      <div class="table-wrap">
        <table>
          <thead><tr><th>Bus</th><th>Route</th><th>Speed</th><th>Next Stop</th><th>Progress</th><th>Load</th><th>Source</th></tr></thead>
          <tbody>${liveRows || '<tr><td colspan="7">No live vehicle telemetry recorded yet.</td></tr>'}</tbody>
        </table>
      </div>
    </div>
  `;
}

function renderFleetTab() {
  const routesOptions = (state.data.routes || [])
    .map((r) => `<option value="${escapeHtml(r.id)}">${escapeHtml(r.route_code)} — ${escapeHtml(r.name)}</option>`)
    .join("");
  const driverOptions = (state.data.drivers || [])
    .map((d) => `<option value="${escapeHtml(d.driver_id)}">${escapeHtml(d.full_name)} (${escapeHtml(d.driver_license_no)})</option>`)
    .join("");

  const rows = (state.data.buses || [])
    .map(
      (b) => `<tr>
        <td><strong>${escapeHtml(b.bus_code)}</strong></td>
        <td>${escapeHtml(b.registration_plate)}</td>
        <td>${escapeHtml(b.fuel_type)} ${b.is_ev ? '<span class="pill pill-green">EV</span>' : ""}</td>
        <td>${b.battery_soc_percent != null ? `${Math.round(b.battery_soc_percent)}%` : "N/A"}</td>
        <td>${b.capacity}</td>
        <td>${statusPill(b.status)}</td>
        <td>${escapeHtml(b.current_route_id || "Unassigned")}</td>
      </tr>`
    )
    .join("");

  return `
    <div class="card">
      <h3 style="margin-bottom:12px">Register New Vehicle / Bus</h3>
      <form id="registerBusForm" class="form-grid">
        <input class="input" name="bus_code" placeholder="Bus Code (e.g. EV-301)" required />
        <input class="input" name="registration_plate" placeholder="Plate (e.g. KA-01-RV-301)" required />
        <select class="select" name="fuel_type">
          <option value="electric">Electric (EV)</option>
          <option value="hybrid">Hybrid</option>
          <option value="cng">CNG</option>
          <option value="diesel">Diesel</option>
        </select>
        <input class="input" name="capacity" type="number" value="48" min="10" max="200" placeholder="Capacity" />
        <input class="input" name="battery_soc_percent" type="number" value="90" min="0" max="100" placeholder="Battery SoC %" />
        <select class="select" name="current_route_id"><option value="">Route (optional)</option>${routesOptions}</select>
        <select class="select" name="current_driver_id"><option value="">Driver (optional)</option>${driverOptions}</select>
        <button class="btn btn-primary" type="submit">Register Bus</button>
      </form>
    </div>
    <div class="card">
      <h3 style="margin-bottom:12px">Registered Fleet & Assignments</h3>
      <div class="table-wrap">
        <table>
          <thead><tr><th>Bus Code</th><th>Plate</th><th>Powertrain</th><th>SoC</th><th>Capacity</th><th>Status</th><th>Route ID</th></tr></thead>
          <tbody>${rows}</tbody>
        </table>
      </div>
    </div>
  `;
}

function renderSchedulesTab() {
  const routeOpts = (state.data.routes || [])
    .map((r) => `<option value="${escapeHtml(r.id)}">${escapeHtml(r.route_code)} — ${escapeHtml(r.name)}</option>`)
    .join("");
  const busOpts = (state.data.buses || [])
    .map((b) => `<option value="${escapeHtml(b.bus_id)}">${escapeHtml(b.bus_code)}</option>`)
    .join("");
  const schedRows = (state.data.schedules || [])
    .map(
      (s) => `<tr>
        <td>${escapeHtml(s.route_id)}</td>
        <td>${escapeHtml(s.bus_id || "Unassigned")}</td>
        <td>${escapeHtml(s.day_type)}</td>
        <td><strong>${escapeHtml(s.departure_time)}</strong></td>
        <td>${s.headway_minutes} min</td>
        <td>${s.is_active ? '<span class="pill pill-green">ACTIVE</span>' : '<span class="pill pill-red">INACTIVE</span>'}</td>
      </tr>`
    )
    .join("");

  return `
    <div class="card">
      <h3 style="margin-bottom:12px">Add Departure Schedule</h3>
      <form id="createScheduleForm" class="form-grid">
        <select class="select" name="route_id" required>${routeOpts}</select>
        <select class="select" name="bus_id"><option value="">Assign Bus (optional)</option>${busOpts}</select>
        <select class="select" name="day_type"><option value="WEEKDAY">WEEKDAY</option><option value="WEEKEND">WEEKEND</option><option value="HOLIDAY">HOLIDAY</option></select>
        <input class="input" name="departure_time" value="09:00:00" placeholder="HH:MM:SS" required />
        <input class="input" name="headway_minutes" type="number" value="15" min="1" max="240" />
        <button class="btn btn-primary" type="submit">Add Schedule</button>
      </form>
    </div>
    <div class="card">
      <h3 style="margin-bottom:12px">Published Schedules</h3>
      <div class="table-wrap">
        <table>
          <thead><tr><th>Route</th><th>Bus</th><th>Day Type</th><th>Departure</th><th>Headway</th><th>Status</th></tr></thead>
          <tbody>${schedRows}</tbody>
        </table>
      </div>
    </div>
  `;
}

function renderMaintenanceTab() {
  const vehicleOpts = (state.data.buses || [])
    .map((b) => `<option value="${escapeHtml(b.vehicle_id)}">${escapeHtml(b.bus_code)} (${escapeHtml(b.registration_plate)})</option>`)
    .join("");
  const maintRows = (state.data.maintenance || [])
    .map(
      (m) => `<tr>
        <td><strong>${escapeHtml(m.bus_code || m.vehicle_id)}</strong></td>
        <td>${escapeHtml(m.service_type)}</td>
        <td>${escapeHtml(m.description)}</td>
        <td>${statusPill(m.status)}</td>
        <td>${m.status !== "COMPLETED" ? `<button class="btn btn-outline complete-maint-btn" data-id="${escapeHtml(m.id)}">Mark Completed</button>` : "-"}</td>
      </tr>`
    )
    .join("");

  const loadRows = (state.data.loads || [])
    .map(
      (l) => `<tr>
        <td>${escapeHtml(l.bus_code || l.vehicle_id)}</td>
        <td>${escapeHtml(l.route_code || l.route_id)}</td>
        <td>${l.boardings} / ${l.alightings}</td>
        <td>${l.occupancy_count} / ${l.capacity} (${Math.round(l.occupancy_ratio * 100)}%)</td>
        <td>${escapeHtml(l.data_source)}</td>
      </tr>`
    )
    .join("");

  return `
    <div class="card">
      <h3 style="margin-bottom:12px">Log Maintenance Record</h3>
      <form id="createMaintForm" class="form-grid">
        <select class="select" name="vehicle_id" required>${vehicleOpts}</select>
        <input class="input" name="service_type" placeholder="Service Type (e.g. Battery Check)" required />
        <input class="input" name="description" placeholder="Work summary" required />
        <select class="select" name="status"><option value="OPEN">OPEN</option><option value="IN_PROGRESS">IN_PROGRESS</option><option value="COMPLETED">COMPLETED</option></select>
        <button class="btn btn-primary" type="submit">Log Record</button>
      </form>
    </div>
    <div class="grid-2">
      <div class="card">
        <h3 style="margin-bottom:12px">Maintenance Records</h3>
        <div class="table-wrap"><table><thead><tr><th>Vehicle</th><th>Service</th><th>Notes</th><th>Status</th><th>Action</th></tr></thead><tbody>${maintRows}</tbody></table></div>
      </div>
      <div class="card">
        <h3 style="margin-bottom:12px">Passenger Load Observations</h3>
        <div class="table-wrap"><table><thead><tr><th>Bus</th><th>Route</th><th>Board/Alight</th><th>Occupancy</th><th>Source</th></tr></thead><tbody>${loadRows}</tbody></table></div>
      </div>
    </div>
  `;
}

function renderEvTab() {
  const analytics = state.data.evAnalytics || {};
  const routeOpts = (state.data.routes || [])
    .map((r) => `<option value="${escapeHtml(r.id)}">${escapeHtml(r.route_code)} — ${escapeHtml(r.name)}</option>`)
    .join("");
  const evRows = (state.data.evStatus || [])
    .map(
      (ev) => `<tr>
        <td><strong>${escapeHtml(ev.bus_code || ev.registration_plate)}</strong></td>
        <td>${statusPill(ev.status)}</td>
        <td>${ev.battery_soc_percent != null ? `${Math.round(ev.battery_soc_percent)}%` : "N/A"}</td>
        <td>${ev.available_for_dispatch ? '<span class="pill pill-green">READY</span>' : '<span class="pill pill-amber">LOW SOC / BUSY</span>'}</td>
      </tr>`
    )
    .join("");

  return `
    <div class="kpi-grid">
      <div class="card"><div class="kpi-label">EV Share</div><div class="kpi-value">${analytics.ev_fleet_share_percent ?? 0}%</div></div>
      <div class="card"><div class="kpi-label">Dispatch-Ready EVs</div><div class="kpi-value" style="color:var(--rv-eco-green)">${analytics.active_ev_available ?? 0}</div></div>
      <div class="card"><div class="kpi-label">Recorded EV Energy</div><div class="kpi-value">${analytics.total_energy_kwh ?? 0} kWh</div></div>
      <div class="card"><div class="kpi-label">Efficiency</div><div class="kpi-value">${analytics.avg_kwh_per_km ?? "N/A"} kWh/km</div></div>
    </div>
    <div class="card">
      <h3 style="margin-bottom:12px">Prioritize & Dispatch EV to Route</h3>
      <form id="prioritizeEvForm" class="form-grid">
        <select class="select" name="route_id" required>${routeOpts}</select>
        <input class="input" name="min_soc" type="number" value="25" min="5" max="95" placeholder="Min SoC %" />
        <button class="btn btn-primary" type="submit">Prioritize Highest-SoC EV</button>
      </form>
    </div>
    <div class="card">
      <h3 style="margin-bottom:12px">Electric Fleet Status</h3>
      <div class="table-wrap"><table><thead><tr><th>Bus</th><th>Status</th><th>Battery SoC</th><th>Dispatch Readiness</th></tr></thead><tbody>${evRows}</tbody></table></div>
    </div>
  `;
}

function attachFormListeners() {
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

  document.getElementById("registerBusForm")?.addEventListener("submit", async (e) => {
    e.preventDefault();
    if (!state.connected) {
      state.statusMsg = "Connect with Operator or Admin credentials to register vehicles in PostgreSQL/SQLite.";
      return render();
    }
    const fd = new FormData(e.target);
    try {
      await state.client.createBus({
        bus_code: fd.get("bus_code"),
        registration_plate: fd.get("registration_plate"),
        fuel_type: fd.get("fuel_type"),
        is_ev: fd.get("fuel_type") === "electric",
        capacity: Number(fd.get("capacity") || 48),
        battery_soc_percent: fd.get("fuel_type") === "electric" ? Number(fd.get("battery_soc_percent") || 90) : null,
        battery_capacity_kwh: fd.get("fuel_type") === "electric" ? 320 : null,
        current_route_id: fd.get("current_route_id") || null,
        current_driver_id: fd.get("current_driver_id") || null,
      });
      await syncFromBackend();
    } catch (err) {
      state.statusMsg = `Bus registration error: ${err.message}`;
      render();
    }
  });

  document.getElementById("createScheduleForm")?.addEventListener("submit", async (e) => {
    e.preventDefault();
    if (!state.connected) {
      state.statusMsg = "Connect with Operator/Admin credentials to save schedules.";
      return render();
    }
    const fd = new FormData(e.target);
    try {
      await state.client.createSchedule({
        route_id: fd.get("route_id"),
        bus_id: fd.get("bus_id") || null,
        day_type: fd.get("day_type"),
        departure_time: fd.get("departure_time"),
        headway_minutes: Number(fd.get("headway_minutes") || 15),
      });
      await syncFromBackend();
    } catch (err) {
      state.statusMsg = `Schedule creation error: ${err.message}`;
      render();
    }
  });

  document.getElementById("createMaintForm")?.addEventListener("submit", async (e) => {
    e.preventDefault();
    if (!state.connected) {
      state.statusMsg = "Connect with Operator/Admin credentials to record maintenance.";
      return render();
    }
    const fd = new FormData(e.target);
    try {
      await state.client.createMaintenance({
        vehicle_id: fd.get("vehicle_id"),
        service_type: fd.get("service_type"),
        description: fd.get("description"),
        status: fd.get("status"),
        set_vehicle_maintenance: fd.get("status") !== "COMPLETED",
      });
      await syncFromBackend();
    } catch (err) {
      state.statusMsg = `Maintenance error: ${err.message}`;
      render();
    }
  });

  document.querySelectorAll(".complete-maint-btn").forEach((btn) =>
    btn.addEventListener("click", async () => {
      if (!state.connected) return;
      await state.client.completeMaintenance(btn.dataset.id);
      await syncFromBackend();
    })
  );

  document.getElementById("prioritizeEvForm")?.addEventListener("submit", async (e) => {
    e.preventDefault();
    if (!state.connected) {
      state.statusMsg = "Connect with Operator/Admin credentials to dispatch EVs.";
      return render();
    }
    const fd = new FormData(e.target);
    try {
      const res = await state.client.prioritizeEvRoute(fd.get("route_id"), Number(fd.get("min_soc") || 25));
      state.statusMsg = res.reason;
      await syncFromBackend();
    } catch (err) {
      state.statusMsg = `EV dispatch error: ${err.message}`;
      render();
    }
  });
}

function render() {
  const navEl = document.getElementById("navList");
  navEl.innerHTML = TABS.map(
    (t) => `<button class="nav-btn ${state.tab === t.id ? "active" : ""}" data-tab="${t.id}">${t.label}</button>`
  ).join("");

  const viewEl = document.getElementById("viewContainer");
  if (state.tab === "overview") viewEl.innerHTML = renderOverviewTab();
  else if (state.tab === "fleet") viewEl.innerHTML = renderFleetTab();
  else if (state.tab === "schedules") viewEl.innerHTML = renderSchedulesTab();
  else if (state.tab === "maintenance") viewEl.innerHTML = renderMaintenanceTab();
  else viewEl.innerHTML = renderEvTab();

  document.getElementById("statusText").textContent = state.statusMsg;
  const badge = document.getElementById("provenanceBadge");
  badge.className = `pill ${state.data.isSamplePreview ? "pill-amber" : "pill-green"}`;
  badge.textContent = state.data.isSamplePreview ? "SAMPLE PREVIEW" : "LIVE BACKEND";

  attachFormListeners();
}

render();
