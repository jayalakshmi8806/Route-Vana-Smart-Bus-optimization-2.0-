# RouteVana 2.0 — System Architecture (`Target Specification`)

> [!NOTE]
> All components documented here represent the **Target Architecture** for RouteVana 2.0. Nothing in this architecture is implemented yet in `d:\PROJECTS\Routevana`.

---

## 1. Architectural Principles

1. **Strict Separation of Prediction vs. Optimization:** Time-series forecasting (LSTM arrival times, traffic estimates, passenger demand) runs in `ai_engine/` and feeds deterministic/constraint-based graph optimization (`Dijkstra`, `A*`, multi-objective cost weighting for time, capacity, EV priority, and emissions). The LSTM never performs route optimization directly.
2. **Clear Database Ownership (No Unnecessary Duplication):**
   - **PostgreSQL + PostGIS (Source of Truth for Core & Transactional Data):** Users/roles, fleets, vehicles/EV specs, routes, ordered `route_stops`, `bus_stops` (PostGIS geospatial points), schedules, tickets, payments, eco-points ledger, reward redemptions, trip history, maintenance records, historical telemetry (`arrival_predictions`, `traffic_observations`, `passenger_counts`).
   - **Firebase Firestore (Real-Time Operational State):** Live `vehicle_locations`, active trip live telemetry, real-time seat/crowd status snapshots, and push/in-app `notifications` stream for sub-second passenger & operator updates.
3. **Simulation vs. Production Separation:** Development GPS simulators, synthetic traffic/boarding datasets, and sandbox payments are isolated behind explicit configuration flags and clearly tagged in API responses (`is_simulated`, `is_experimental`, `data_source`).
4. **Security by Default:** Firebase Auth token verification on FastAPI (`Authorization: Bearer <id_token>`), backend-enforced RBAC (`passenger`, `driver`, `operator`, `admin`), HMAC/JWT-signed QR tickets with server-side single-use redemption, no card storage, and zero hardcoded secrets.

---

## 2. High-Level Ecosystem Diagram

```mermaid
flowchart TB
    subgraph Clients
        PA["RouteVana Passenger App (Flutter)"]
        FD["RouteVana Fleet Dashboard (Operator Web)"]
        CD["RouteVana City Dashboard (Admin Web)"]
        DR["Driver Location Client / Dev GPS Simulator"]
    end

    subgraph Edge["Auth & API Gateway"]
        FA["Firebase Authentication (Email, Google, Phone OTP)"]
        API["FastAPI Backend (/api/v1 + WebSockets)"]
    end

    subgraph Intelligence["AI & Optimization Engine (ai_engine/)"]
        LSTM["LSTM Arrival Predictor"]
        TRF["Traffic Estimator"]
        DEM["Demand Forecaster"]
        OPT["Graph & Constraint Optimizer (Dijkstra / A* / EV)"]
        ECO["Carbon & Eco-Points Calculator"]
    end

    subgraph Data["Persistence & Real-Time Stores"]
        PG[("PostgreSQL + PostGIS (Relational, Geospatial, Ledger)")]
        FS[("Firebase Firestore (Live Locations & Notifications)")]
        PGS["Payment Gateway Sandbox"]
        GM["Google Maps Platform APIs"]
    end

    PA & FD & CD & DR -->|HTTPS / WSS + Firebase ID Token| API
    PA & FD & CD -->|Sign-In| FA
    API -->|Verify Token & Roles| FA
    API --> PG
    API --> FS
    API --> PGS
    API --> GM
    API --> Intelligence
    Intelligence --> PG
```

---

## 3. Application Surfaces & RBAC

| Surface | Target Users | Primary Responsibilities |
|---|---|---|
| **RouteVana Passenger App** (`mobile/passenger_app`) | `passenger` | Route search, Google Maps live tracking, ETA & crowd status, QR ticket purchase/wallet, Eco-Points, Carbon dashboard, offline saved travel pack |
| **RouteVana Fleet** (`operator_dashboard`) | `operator`, `driver` (scoped) | Vehicle & EV registration, driver/route/schedule assignment, live GPS fleet board, load & maintenance tracking, route performance |
| **RouteVana City** (`city_dashboard`) | `admin` | City-wide map & utilization, congestion insights, demand hotspots, emission & EV adoption analytics, operator management, service alerts |

---

## 4. Brand & Design System Tokens (Phase 1 Target)

- **Brand Name:** RouteVana — *"Move Smarter. Move Greener."*
- **Logo Concept:** Abstract transit route forming the letter **R** (original vector assets; light/dark/icon/favicon variants).
- **Color Palette:**
  - Deep Forest: `#102D2B`
  - Eco Green: `#25B779`
  - Mobility Blue: `#173B65`
  - Cloud Mist: `#F2F6F4`
  - White: `#FFFFFF`
- **Typography:** Headings in `Space Grotesk`; body copy in `Inter`.

---

## 5. Proposed Updated Folder Structure

```text
routevana/
├── mobile/
│   └── passenger_app/
│       ├── lib/
│       │   ├── core/            # Theme tokens, network client, offline cache, error handling
│       │   ├── config/          # Env flavors, API base URLs, map & feature flags
│       │   ├── models/          # Freezed/JSON serializable domain models
│       │   ├── services/        # Auth, API, GPS/location, QR, local storage services
│       │   ├── providers/       # Riverpod/Provider state management
│       │   ├── routing/         # GoRouter declarative routes & auth guards
│       │   ├── features/
│       │   │   ├── authentication/
│       │   │   ├── home/
│       │   │   ├── maps/
│       │   │   ├── tracking/
│       │   │   ├── routes/
│       │   │   ├── predictions/
│       │   │   ├── ticketing/
│       │   │   ├── payments/
│       │   │   ├── rewards/
│       │   │   ├── sustainability/
│       │   │   └── profile/
│       │   └── main.dart
│       └── test/
├── backend/
│   ├── app/
│   │   ├── api/v1/              # Versioned REST & WebSocket routers
│   │   ├── core/                # Config, security, Firebase verification, rate limiting, logging
│   │   ├── models/              # SQLAlchemy ORM + PostGIS models
│   │   ├── schemas/             # Pydantic v2 request/response contracts
│   │   ├── services/            # Business logic (ticketing, QR signing, rewards, emissions)
│   │   ├── repositories/        # DB access & Firestore sync adapters
│   │   ├── middleware/          # Auth, RBAC, request ID, error handlers
│   │   └── main.py
│   ├── alembic/                 # Database migrations
│   ├── tests/
│   └── requirements.txt
├── ai_engine/
│   ├── data/                    # Sample/raw/processed datasets (clearly labelled)
│   ├── preprocessing/           # Cleaning, missing-value handling, validation
│   ├── feature_engineering/     # Time-series windows, lag/rolling features, normalization
│   ├── models/
│   │   ├── lstm/                # PyTorch/TensorFlow LSTM + baseline models
│   │   ├── traffic_prediction/
│   │   └── demand_forecasting/
│   ├── optimization/            # Dijkstra, A*, constraint & EV-aware route optimizer
│   ├── evaluation/              # Chronological split, MAE/RMSE/MAPE benchmarks
│   ├── inference/               # Model loader & prediction service wrappers
│   └── experiments/             # Reproducible training & ablation scripts
├── operator_dashboard/          # RouteVana Fleet web app
├── city_dashboard/              # RouteVana City admin analytics web app
├── assets/brand/                # SVG/PNG primary logo, light/dark, app icon, favicon
├── firebase/                    # firestore.rules, firestore.indexes.json, config
├── infrastructure/              # Docker Compose, FastAPI/EC2/Cloud Run deployment configs
├── docs/                        # Audit, architecture, API spec, roadmap, testing checklists
├── scripts/                     # Seed data, GPS simulator, migration helpers
├── .env.example
├── .gitignore
├── DEVELOPMENT_STATUS.md
└── README.md
```

---

## 6. Logical Database Design Overview

### PostgreSQL / PostGIS Tables
- **Identity & RBAC:** `users`, `passengers`, `drivers`, `operators`, `administrators`
- **Transit Network & Fleet:** `buses` / `vehicles` (fuel/EV type, battery/capacity, operator FK), `routes`, `bus_stops` (geography `Point`), `route_stops` (ordered stop sequence, cumulative distance), `schedules`, `maintenance_records`
- **Telemetry & AI Logs:** `arrival_predictions` (predicted vs. actual, model version, `is_experimental`), `traffic_observations` (observed vs. estimated flag), `passenger_counts`
- **Ticketing, Payments & Trips:** `tickets` (signed payload hash, status, expires_at, validated_at), `payments` (sandbox/gateway ref, status — **no card PAN/CVV**), `trip_history`
- **Green Mobility:** `eco_points` (immutable ledger entries), `reward_catalogue`, `reward_redemptions`

### Firebase Firestore Collections (Real-Time + Security Rules)
- `vehicle_locations/{vehicleId}` — live lat/lng, speed, heading, route_id, next_stop_id, occupancy_level, `is_simulated`, `updated_at` (TTL/retention policy applied).
- `notifications/{userId}/items/{notificationId}` — real-time service alerts, arrival alerts, ticket/reward confirmations.
