# RouteVana 2.0 — API Documentation (`/api/v1`)

> [!IMPORTANT]
> **Status:** **Phases 2 & 4–10 Implemented** (`/health`, `/api/v1/auth`, `/api/v1/users`, `/api/v1/stops`, `/api/v1/routes`, `/api/v1/schedules`, `/api/v1/buses`, `/api/v1/tracking`, `/api/v1/ws/tracking`, `/api/v1/predictions/arrival`, `/api/v1/traffic/segments`, `/api/v1/analytics/demand`, `/api/v1/optimization`, `/api/v1/emissions/estimate`, `/api/v1/green/ev/*`, `/api/v1/tickets/*`, `/api/v1/payments/*`, `/api/v1/rewards/*`); Phase 11 dashboard endpoints below remain **Planned Specifications**.

---

## 1. API Conventions

- **Base Prefix:** `/api/v1`
- **Transport:** HTTPS REST (JSON) + WebSockets (`/api/v1/ws/...` planned for Phase 5).
- **Authentication:** `Authorization: Bearer <firebase_id_token>` verified server-side via Firebase Admin SDK (`check_revoked=True`).
- **Authorization (RBAC):** Enforced on every protected endpoint across roles: `passenger`, `driver`, `operator`, `admin`. Self-registered users always provision as `passenger`.
- **Rate Limiting & Tracing:** Rolling 60-second IP rate limiter (`X-RateLimit-Limit`, `X-RateLimit-Remaining`, `429 RATE_LIMIT_EXCEEDED`) and `X-Request-ID` header correlation.
- **Standard Error Envelope:**
  ```json
  {
    "error": {
      "code": "STRING_CODE",
      "message": "Human-readable explanation",
      "details": {}
    },
    "request_id": "uuid"
  }
  ```
- **Data Provenance Fields:** Endpoints serving AI predictions, traffic estimates, or dev-simulator GPS data must explicitly include `is_simulated` (boolean), `is_experimental` (boolean), and `data_source` / `model_version`.

---

## 2. Implemented Phase 2 Endpoints

### System Health
- `GET /health` (**Implemented**) — Public liveness/readiness check returning:
  - `200 OK`: `{ "status": "ok"|"degraded", "app": "RouteVana", "environment": "...", "database": "ok"|"error", "firebase_configured": true|false }`

### `/api/v1/auth` (**Implemented**)
- `POST /api/v1/auth/session` — Requires `Authorization: Bearer <firebase_id_token>`. Verifies Email/Password, Google (`google.com`), or Phone OTP (`phone`) Firebase token, auto-provisions `users` + `passengers` record on first sign-in (default role `passenger`), blocks disabled accounts (`403 USER_DISABLED`), and returns `{ "authenticated": true, "user": UserResponse }`.

### `/api/v1/users` (**Implemented**)
- `GET /api/v1/users/me` — Requires authenticated active user. Returns `UserResponse`.
- `PATCH /api/v1/users/me` — Requires authenticated active user. Validates and updates `full_name` (2–120 chars), `avatar_url`, `preferred_language`, and `accessibility_needs`.
- `GET /api/v1/users?limit=50&offset=0` — Requires `admin` role (`403 INSUFFICIENT_ROLE` for `passenger`, `driver`, `operator`). Lists paginated users.
- `POST /api/v1/users/{user_id}/role` — Requires `admin` role. Promotes/assigns `role` (`passenger` | `driver` | `operator` | `admin`) and creates the corresponding profile row (`operators` requires `agency_name` + `license_number`; `drivers` requires `driver_license_no`; missing metadata returns `409`).

---

## 3. Implemented Phase 4 Endpoints (Transit & Fleet Management)

### `/api/v1/stops` (**Implemented**)
- `GET /api/v1/stops` — Search/list stops (`q`, `accessible_only`, `limit`, `offset`).
- `GET /api/v1/stops/nearby` — Haversine proximity query (`lat`, `lng`, `radius_m`, `limit`) returning stops sorted ascending by `distance_m`.
- `POST /api/v1/stops` — Operator/Admin stop registration (`stop_code`, `name`, `latitude`, `longitude`, `shelter_available`, `wheelchair_accessible`).

### `/api/v1/routes` (**Implemented**)
- `GET /api/v1/routes` — Search/list routes (`q`, `origin`, `destination`, `ev_only`, `active_only`, `limit`, `offset`) with ordered `stop_names` and `departure_times`.
- `GET /api/v1/routes/{route_id}` — Detailed route response with ordered `RouteStopDetail` entries and `schedules`.
- `POST /api/v1/routes` — Operator/Admin route creation with optional initial ordered `stops`.
- `PATCH /api/v1/routes/{route_id}` — Operator/Admin route metadata updates (`name`, `base_fare`, `ev_preferred`, `is_active`, `polyline_encoded`).
- `PUT /api/v1/routes/{route_id}/stops` — Operator/Admin atomic replacement of ordered `route_stops`.

### `/api/v1/schedules` (**Implemented**)
- `GET /api/v1/schedules` — Filter active schedules (`route_id`, `day_type` in `WEEKDAY|WEEKEND|HOLIDAY`, `active_only`).
- `POST /api/v1/schedules` — Operator/Admin schedule creation validating `HH:MM:SS` departure format and `headway_minutes`.

### `/api/v1/buses` (**Implemented**)
- `GET /api/v1/buses` — Operator/Admin fleet list joined with `Vehicle` metadata (`ev_only`, `route_id`, `status`). Operators see only their own agency's vehicles.
- `POST /api/v1/buses` — Operator/Admin registers `Vehicle` + `Bus` (`fuel_type`, `is_ev`, `battery_capacity_kwh`, `battery_soc_percent`, `capacity`).
- `PATCH /api/v1/buses/{bus_id}` — Operator/Admin assigns `current_route_id`, `current_driver_id`, `status`, or `battery_soc_percent` (cross-operator modification returns `403 CROSS_OPERATOR_FORBIDDEN`).

---

## 4. Implemented Phase 5 Endpoints (Real-Time GPS Tracking)

### `/api/v1/tracking` & WebSockets (**Implemented**)
- `POST /api/v1/tracking/location` — Authenticated `driver` (must be assigned to target bus and set `is_simulated=false`), `operator`, or `admin` GPS ingestion. Persists to `vehicle_locations`, computes `next_stop_id`, `next_stop_name`, `route_progress_pct`, and baseline `estimated_eta_minutes`, mirrors to Firestore `vehicle_locations/{vehicleId}` when Firebase is configured, and broadcasts over WebSockets. Rejects `is_simulated=true` if `GPS_SIMULATOR_ENABLED=false` (`403 SIMULATOR_DISABLED`) or if sent by a driver (`403 SIMULATED_DATA_FORBIDDEN_FOR_DRIVER`).
- `GET /api/v1/tracking/vehicles/{vehicle_id}` — Returns latest enriched `VehicleTrackingResponse` with `is_simulated` and `data_source` (`device_gps` vs `dev_gps_simulator`).
- `GET /api/v1/tracking/routes/{route_id}/live` — Returns active vehicles currently reporting on `route_id` with `contains_simulated_data`.
- `WS /api/v1/ws/tracking/routes/{route_id}` — Streams initial `"snapshot"` and real-time `"location_update"` events per route.

---

## 5. Implemented Phase 6 Endpoints (AI Arrival Prediction, Traffic & Demand)

### `/api/v1/predictions`, `/api/v1/traffic`, `/api/v1/analytics` (**Implemented**)
- `GET /api/v1/predictions/arrival?route_id=...&stop_id=...&vehicle_id=...` — Loads trained PyTorch LSTM (`lstm-arrival-v1`) + chronological validation metrics (or falls back to speed-distance baseline), persists `arrival_predictions`, and returns `predicted_eta_minutes`, `baseline_eta_minutes`, `traffic_level`, `traffic_data_source`, `is_experimental`, and `trained_on_sample_data`.
- `GET /api/v1/traffic/segments?route_id=...` — Computes `LOW` / `MODERATE` / `HEAVY` traffic state and `predicted_delay_minutes`, persisting `traffic_observations` and explicitly marking `data_source` (`observed` vs `model_estimated`).
- `GET /api/v1/analytics/demand` — Operator/Admin RBAC (`403 INSUFFICIENT_ROLE` for passengers/drivers). Aggregates database `passenger_counts` or clearly labelled `sample_telemetry_workflow` to report `peak_hours_utc`, `high_demand_stops`, `low_demand_routes`, `underutilized_routes`, `overcrowding_risks`, and operator `recommendations`.

---

## 6. Implemented Phase 7 Endpoints (Route & Fleet Optimization)

### `/api/v1/optimization` (**Implemented**)
- `POST /api/v1/optimization/routes/recommend` — Graph-based `astar` / `dijkstra` multi-criteria path optimization (`balanced`, `fastest`, `greenest`, `lowest_cost`, `prefer_ev`, `require_accessible`, `max_transfers`) separated from LSTM prediction; returns ranked alternatives (`rank`, `route_codes`, `stop_names`, `total_time_min`, `estimated_emissions_kg`, `estimated_operating_cost`, `uses_ev`, `explanations`, `segments`) and `emission_disclosure`.
- `POST /api/v1/optimization/fleet/allocate` — Operator/Admin RBAC (`403` for passengers/drivers). Constraint-based fleet assignment prioritizing EVs with sufficient SoC (`min_ev_soc_percent`) and capacity to match route passenger demand.

---

## 7. Implemented Phase 8 Endpoints (RouteVana Green: EV Prioritization & Carbon Estimator)

### `/api/v1/emissions` & `/api/v1/green/ev` (**Implemented**)
- `POST /api/v1/emissions/estimate` — Computes documented-factor CO2e trip estimates and mode comparisons (`electric_bus`, `hybrid_bus`, `cng_bus`, `diesel_bus`, `petrol_car`), returning `estimated_trip_emissions_kg`, `estimated_emissions_avoided_kg`, explicit `assumptions`, `is_estimate: true`, and `disclosure`.
- `GET /api/v1/green/ev/status` — Operator/Admin RBAC. Lists EV fleet SoC, capacity, status, and dispatch eligibility.
- `POST /api/v1/green/ev/energy-logs` — Driver/Operator/Admin RBAC. Logs EV energy usage (`energy_consumed_kwh`, `distance_km`, `soc_start_percent`, `soc_end_percent`) and updates vehicle SoC (`409 NOT_AN_EV_VEHICLE` for non-EVs).
- `POST /api/v1/green/ev/assign` — Operator/Admin RBAC. Assigns highest-SoC eligible EV bus to the target route (`409 NO_ELIGIBLE_EV` if none meet `min_soc_percent`).
- `GET /api/v1/green/ev/analytics` — Operator/Admin RBAC. Aggregates EV fleet share, available vs. charging EVs, total kWh, total EV distance, and average `kwh/km`.

---

## 8. Implemented Phase 9 Endpoints (RouteVana Pay: QR Ticketing & Payment Sandbox)

### `/api/v1/tickets` & `/api/v1/payments` (**Implemented**)
- `POST /api/v1/tickets/quote` — Deterministic fare calculation from `route.base_fare` and ordered `route_stops` traversal count.
- `POST /api/v1/payments/checkout` — Authenticated server-side payment sandbox checkout (`is_sandbox=True`; never accepts or stores raw card PAN/CVV details).
- `POST /api/v1/tickets` — Issues a unique QR ticket (`RV-TKT-...`) with HMAC-SHA256 signed `qr_payload` (`RV1.<claims>.<sig>`), storing only `qr_payload_hash` and preventing payment reuse (`409 PAYMENT_ALREADY_USED`).
- `POST /api/v1/tickets/validate` — Driver/Operator/Admin RBAC (`403` for passengers). Verifies HMAC signature (`400 INVALID_QR_SIGNATURE`), expiration (`409 TICKET_EXPIRED`), refund status (`409 TICKET_REFUNDED`), and performs atomic single-use redemption (`409 TICKET_ALREADY_REDEEMED`).
- `GET /api/v1/tickets/me` & `GET /api/v1/payments/me` — Authenticated user ticket wallet and payment/refund history.
- `POST /api/v1/payments/{payment_id}/refund` — Refunds unused payments and revokes linked `ACTIVE` tickets (`409` if ticket already redeemed).

---

## 9. Implemented Phase 10 Endpoints (Eco-Points & Rewards)

### `/api/v1/rewards` (**Implemented**)
- `GET /api/v1/rewards/balance` — Returns Eco-Points balance, verified trip count, estimated CO2e saved, and immutable `EcoPoint` ledger.
- `POST /api/v1/rewards/journeys/claim` — Awards Eco-Points strictly for server-validated (`USED`) tickets owned by the caller (with EV & campaign bonuses, duplicate claim block `409 POINTS_ALREADY_AWARDED`, and daily anti-fraud cap `429 DAILY_REWARD_CAP_REACHED`). Never awards on app open.
- `GET /api/v1/rewards/catalogue` & `POST /api/v1/rewards/catalogue` (Admin/Operator RBAC) — Lists and manages active sustainability rewards.
- `POST /api/v1/rewards/redeem` & `GET /api/v1/rewards/redemptions` — Atomically deducts Eco-Points (`409 INSUFFICIENT_ECO_POINTS`) and issues unique `RV-RWD-...` reward vouchers.

---

## 10. Implemented Phase 11 Endpoints (RouteVana Fleet & RouteVana City)

### `/api/v1/fleet` & `/api/v1/schedules/{schedule_id}` (**Implemented**)
- `GET /api/v1/fleet/overview` — Operator/Admin RBAC (operator-scoped). Aggregates fleet counts (`total`, `active`, `maintenance`, `charging`, `ev`), open maintenance records, live GPS vehicle snapshots, and route performance metrics.
- `GET /api/v1/fleet/drivers` — Operator/Admin RBAC. Lists driver roster and license/duty metadata for assignment.
- `GET /api/v1/fleet/maintenance`, `POST /api/v1/fleet/maintenance`, `PATCH /api/v1/fleet/maintenance/{record_id}` — Operator/Admin RBAC. Tracks maintenance records and optionally transitions vehicle status between `MAINTENANCE` and `ACTIVE`.
- `GET /api/v1/fleet/passenger-loads`, `POST /api/v1/fleet/passenger-loads` — Driver (assigned vehicle)/Operator/Admin RBAC. Records and lists vehicle passenger boardings, alightings, and occupancy ratios.
- `PATCH /api/v1/schedules/{schedule_id}` — Operator/Admin RBAC. Updates bus assignment, headway, departure time, or active flag.

### `/api/v1/analytics/city`, `/api/v1/city`, & `/api/v1/notifications/alerts` (**Implemented**)
- `GET /api/v1/analytics/city` — Admin-only RBAC (`403` for operators/passengers). Aggregates city-wide operators, routes, stops, EV share, `device_gps_count` vs. `simulated_gps_count`, ticket/payment volume, EV energy usage, traffic segments, route performance, service alerts, and documented CO2 avoided estimates.
- `GET /api/v1/city/operators`, `PATCH /api/v1/city/operators/{operator_id}` — Admin-only RBAC. Lists transit agencies with fleet/EV totals and toggles agency `is_active` or `region_code`.
- `GET /api/v1/notifications/alerts` — Lists city-wide broadcast alerts; `POST /api/v1/notifications/alerts` (Operator/Admin RBAC) publishes new service alerts.
