# RouteVana 2.0 — Manual QA & System Verification Checklist

Use this checklist when validating end-to-end staging or device builds alongside automated tests.

## 1. Authentication & Role Isolation
- [ ] Email/Password, Google Sign-In, and Phone OTP tokens sync cleanly via `POST /api/v1/auth/session`.
- [ ] Self-registered accounts receive `passenger` role and cannot access `/api/v1/fleet/*` or `/api/v1/analytics/city` (`403 Forbidden`).
- [ ] Disabled accounts (`is_active=false`) are rejected across authenticated endpoints.

## 2. Passenger App ([mobile/passenger_app](file:///d:/PROJECTS/Routevana/mobile/passenger_app/lib/main.dart))
- [ ] Splash -> Onboarding -> Login -> Home Dashboard flow works smoothly in both Light and Dark themes.
- [ ] Search Routes, Route Details, and Nearby Bus Stops work against seeded backend routes and fallback cleanly when offline.
- [ ] Offline Travel screen explicitly displays last-synced timestamp and avoids claiming live tracking/ETA when disconnected.
- [ ] Live Map renders bus markers, stops, selected routes, and user location (after explicit OS permission).
- [ ] ETA Prediction screen clearly labels `lstm-arrival-v1` experimental status and sample-data provenance when `trained_on_sample_data=true`.

## 3. Ticketing, Payment Sandbox & Eco-Points
- [ ] Ticket fare quote matches backend `POST /api/v1/tickets/quote` calculation.
- [ ] Sandbox payment creates `SANDBOX` record (`POST /api/v1/payments/checkout`) with zero card PAN/CVV fields.
- [ ] Signed QR ticket renders in Digital Wallet and transitions to `USED` on single-use driver scan (`POST /api/v1/tickets/validate`).
- [ ] Scanning an already redeemed, expired, tampered, or refunded ticket returns `409` / `400`.
- [ ] Opening the app or attempting `POST /api/v1/rewards/journeys/claim` on an `ACTIVE` (unused) ticket awards **0** Eco-Points; verified `USED` ticket awards base + EV/campaign bonuses and blocks duplicate claims.

## 4. GPS Simulator vs. Device GPS
- [ ] `scripts/dev_gps_simulator.py` telemetry displays explicit `SIMULATOR` / `dev_gps_simulator` badge.
- [ ] Driver role accounts attempting `is_simulated=true` receive `403 SIMULATED_DATA_FORBIDDEN_FOR_DRIVER`.

## 5. RouteVana Fleet & RouteVana City Dashboards
- [ ] **RouteVana Fleet** (`operator_dashboard`): Register bus, assign driver & route, add schedule, open/complete maintenance record, log passenger load, prioritize EV dispatch.
- [ ] **RouteVana City** (`city_dashboard`): View city-wide GPS provenance breakdown (`device_gps` vs `simulated_gps`), congestion table, demand hotspots, operator suspension toggle, and service alert broadcast.
- [ ] Both web dashboards clearly show `SAMPLE PREVIEW` when unauthenticated and switch to `LIVE BACKEND` only after successful `POST /api/v1/auth/session` role verification.
