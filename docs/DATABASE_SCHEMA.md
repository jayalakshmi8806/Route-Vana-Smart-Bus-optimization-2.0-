# RouteVana 2.0 — Database Schema Documentation

**Last Updated:** 2026-12-13  
**Migration Tool:** Alembic (`backend/alembic/`)  
**ORM Base:** SQLAlchemy 2.0 (`backend/app/models/`)

---

## 1. Dual-Database Ownership & Retention Policy

| Store | Purpose | Retention & Indexing |
|---|---|---|
| **PostgreSQL + PostGIS** | Source of truth for identity/RBAC, fleet, transit routes/stops/schedules, ticketing, sandbox payments, trip history, Eco-Points ledger, and historical telemetry | Relational PKs/FKs + B-Tree indexes on `firebase_uid`, `route_code`, `stop_code`, `ticket_code`, `recorded_at`; PostGIS spatial indexes planned for Phase 4; telemetry archived/rolled up after 180 days |
| **Cloud Firestore** | Low-latency real-time operational state (`vehicle_locations`, `notifications`, `service_alerts`) | Protected by [firestore.rules](../firebase/firestore.rules); `vehicle_locations` documents overwritten in place per active vehicle (TTL cleanup recommended for stale offline vehicles > 24h) |

---

## 2. Relational Tables (24 Tables)

### Identity & RBAC (`backend/app/models/user.py`)
1. **`users`**: `id` (PK UUID), `firebase_uid` (unique indexed), `email` (unique indexed), `phone_number` (unique indexed), `full_name`, `auth_provider`, `role` (`CHECK IN ('passenger','driver','operator','admin')`), `is_active`, `avatar_url`, `created_at`, `updated_at`.
2. **`passengers`**: `id` (PK), `user_id` (FK -> `users.id`, unique, CASCADE), `preferred_language`, `accessibility_needs`, `eco_points_balance`.
3. **`operators`**: `id` (PK), `user_id` (FK -> `users.id`, unique, CASCADE), `agency_name`, `license_number` (unique), `region_code`.
4. **`drivers`**: `id` (PK), `user_id` (FK -> `users.id`, unique, CASCADE), `operator_id` (FK -> `operators.id`, SET NULL), `driver_license_no` (unique), `duty_status`.
5. **`administrators`**: `id` (PK), `user_id` (FK -> `users.id`, unique, CASCADE), `department`, `municipality`.

### Fleet (`backend/app/models/fleet.py`)
6. **`vehicles`**: `id` (PK), `operator_id` (FK -> `operators.id`, CASCADE), `registration_plate` (unique), `vehicle_type`, `fuel_type` (`CHECK IN ('diesel','cng','electric','hybrid')`), `is_ev` (indexed), `battery_capacity_kwh`, `battery_soc_percent`, `capacity` (`CHECK > 0`), `status` (indexed).
7. **`buses`**: `id` (PK), `vehicle_id` (FK -> `vehicles.id`, unique, CASCADE), `bus_code` (unique), `current_route_id` (FK -> `routes.id`), `current_driver_id` (FK -> `drivers.id`), `wheelchair_accessible`, `air_conditioned`.
8. **`maintenance_records`**: `id` (PK), `vehicle_id` (FK -> `vehicles.id`, CASCADE), `service_type`, `description`, `serviced_at`, `next_due_at`, `status`.
9. **`ev_energy_logs`**: `id` (PK), `vehicle_id` (FK -> `vehicles.id`, CASCADE), `route_id` (FK -> `routes.id`, SET NULL), `energy_consumed_kwh`, `distance_km`, `soc_start_percent`, `soc_end_percent`, `recorded_at` (indexed).

### Transit Network (`backend/app/models/transit.py`)
9. **`routes`**: `id` (PK), `route_code` (unique), `name`, `origin_name`, `destination_name`, `distance_km`, `estimated_duration_min`, `base_fare`, `ev_preferred`, `is_active`, `polyline_encoded`.
10. **`bus_stops`**: `id` (PK), `stop_code` (unique), `name` (indexed), `latitude` (indexed), `longitude` (indexed), `shelter_available`, `wheelchair_accessible`.
11. **`route_stops`**: `id` (PK), `route_id` (FK -> `routes.id`, CASCADE), `stop_id` (FK -> `bus_stops.id`, CASCADE), `stop_sequence` (`CHECK >= 1`, unique per `route_id`), `distance_from_start_km`, `scheduled_offset_min`.
12. **`schedules`**: `id` (PK), `route_id` (FK -> `routes.id`, CASCADE), `bus_id` (FK -> `buses.id`, SET NULL), `day_type`, `departure_time`, `headway_minutes`, `is_active`.

### Telemetry & AI Logs (`backend/app/models/telemetry.py`)
13. **`vehicle_locations`**: `id` (PK), `vehicle_id` (FK -> `vehicles.id`, CASCADE), `route_id` (FK -> `routes.id`), `latitude`, `longitude`, `speed_kmh`, `heading_deg`, `next_stop_id` (FK -> `bus_stops.id`), `is_simulated`, `recorded_at` (indexed).
14. **`arrival_predictions`**: `id` (PK), `route_id` (FK -> `routes.id`), `stop_id` (FK -> `bus_stops.id`), `vehicle_id` (FK -> `vehicles.id`), `predicted_eta_minutes`, `baseline_eta_minutes`, `actual_eta_minutes`, `model_version`, `is_experimental`, `predicted_for`.
15. **`traffic_observations`**: `id` (PK), `route_id` (FK -> `routes.id`), `congestion_level`, `average_speed_kmh`, `predicted_delay_minutes`, `data_source` (`observed` vs `estimated`), `observed_at`.
16. **`passenger_counts`**: `id` (PK), `vehicle_id` (FK -> `vehicles.id`), `route_id` (FK -> `routes.id`), `stop_id` (FK -> `bus_stops.id`), `boardings`, `alightings`, `occupancy_count`, `data_source`, `recorded_at`.

### Ticketing, Payments & Trips (`backend/app/models/ticketing.py`)
17. **`payments`**: `id` (PK), `user_id` (FK -> `users.id`), `gateway_provider`, `gateway_reference` (unique), `is_sandbox`, `amount`, `currency`, `status`, `refund_status`. **No card PAN/CVV fields.**
18. **`tickets`**: `id` (PK), `user_id` (FK -> `users.id`), `payment_id` (FK -> `payments.id`), `route_id` (FK -> `routes.id`), `origin_stop_id`, `destination_stop_id`, `ticket_code` (unique), `qr_payload_hash`, `fare_amount`, `status`, `expires_at`, `validated_at`.
19. **`trip_history`**: `id` (PK), `user_id` (FK -> `users.id`), `route_id`, `ticket_id`, `vehicle_id`, `distance_km`, `estimated_co2_saved_kg`, `boarded_at`, `completed_at`.

### Sustainability, Rewards & Notifications (`backend/app/models/sustainability.py`)
20. **`eco_points`**: `id` (PK), `user_id` (FK -> `users.id`), `trip_id` (FK -> `trip_history.id`), `points_delta`, `activity_type`, `is_verified_journey`, `notes`.
21. **`reward_catalogue`**: `id` (PK), `title`, `description`, `points_cost`, `partner_name`, `is_active`.
22. **`reward_redemptions`**: `id` (PK), `user_id` (FK -> `users.id`), `reward_id` (FK -> `reward_catalogue.id`), `points_spent`, `voucher_code` (unique), `status`, `redeemed_at`.
23. **`notifications`**: `id` (PK), `user_id` (FK -> `users.id`, nullable for broadcast), `category`, `title`, `body`, `is_read`.
