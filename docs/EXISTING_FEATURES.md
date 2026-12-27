# RouteVana 2.0 — Existing Features Inventory

**Last Verified:** 2026-12-13  
**Workspace:** `d:\PROJECTS\Routevana` (0 files observed)

> [!IMPORTANT]
> Classification definitions required by Phase 0:
> - **Fully implemented:** Code inspected, runnable, and verified with tests/execution.
> - **Partially implemented:** Code exists but lacks persistence, validation, UI integration, or tests.
> - **Simulated:** Uses mock/synthetic data or deterministic simulators instead of real telemetry/services.
> - **Not implemented:** No code or configuration found in the workspace.
> - **Requires verification:** Code exists but could not yet be executed/verified.

---

## 1. Existing Feature Classification

Because `d:\PROJECTS\Routevana` currently contains **zero files**, every feature from both the legacy SmartBus scope and the RouteVana 2.0 target scope is currently classified as **Not implemented** in this workspace.

| Domain | Feature | Status | Observed Evidence | Notes / Gap |
|---|---|---|---|---|
| **Core Platform** | Repository structure, `.gitignore`, `.env.example`, `README.md` | Not implemented | `0` files in `d:\PROJECTS\Routevana` | Workspace is empty |
| **Branding** | RouteVana visual identity, abstract-R logo assets, color tokens, typography | Not implemented | None found | Needs Phase 1 design system |
| **Passenger App (Flutter)** | 20 commuter screens (Splash through Help & Support), GoRouter, Riverpod/Provider, offline cache | Not implemented | None found; `flutter`/`dart` not found in PATH | Requires Flutter SDK & Phase 3 |
| **Operator Dashboard (Fleet)** | Fleet registration, driver/route assignment, GPS monitor, schedules, maintenance, load, EV fleet | Not implemented | None found | Needs Phase 11 |
| **City Dashboard (Admin)** | City-wide monitoring, congestion insights, demand analysis, sustainability, alerts, RBAC | Not implemented | None found | Needs Phase 11 |
| **Backend API (`/api/v1`)** | FastAPI app, Pydantic schemas, SQLAlchemy models, RBAC middleware, WebSockets | Not implemented | None found | Needs Phase 2 |
| **Auth & RBAC** | Firebase Auth (Email/Password, Google, Phone OTP) + backend role claims | Not implemented | None found | Needs Phase 2 |
| **Database Layer** | PostgreSQL/PostGIS relational schema + Firestore real-time collections & rules | Not implemented | None found | Needs Phase 2 |
| **AI/ML — Arrival Prediction** | Data cleaning, EDA, feature engineering, LSTM training, baseline comparison, inference API | Not implemented | None found | Needs Phase 6 |
| **AI/ML — Traffic Prediction** | Traffic state estimation (Low/Moderate/Heavy) + predicted delay | Not implemented | None found | Needs Phase 6 |
| **AI/ML — Route Optimization** | Graph-based optimization (Dijkstra/A*/demand & EV constraints) separate from LSTM | Not implemented | None found | Needs Phase 7 |
| **AI/ML — Demand Forecasting** | Boarding forecast, peak hours, high/low-demand stops & routes | Not implemented | None found | Needs Phase 6–7 |
| **Real-Time GPS Tracking** | Driver location ingest API, Google Maps SDK display, clearly separated dev simulator | Not implemented | None found | Needs Phase 5 |
| **Green Mobility** | EV prioritization, documented-factor carbon estimator, Eco-Points reward & fraud engine | Not implemented | None found | Needs Phase 8 & 10 |
| **Smart Ticketing & Pay** | Fare calculation, sandbox payment gateway, signed QR generation & single-use validation | Not implemented | None found | Needs Phase 9 |
| **Offline Support** | Cached routes/stops/schedules/tickets with sync-on-reconnect & staleness timestamps | Not implemented | None found | Needs Phase 3 & 9 |
| **Testing & CI/CD** | Unit, integration, AI evaluation, Flutter widget tests, GitHub Actions, deployment docs | Not implemented | None found | Needs Phase 12 |

---

## 2. Reusable Components

- **Currently reusable from `d:\PROJECTS\Routevana`:** **None** (directory is empty).
- **Pending check:** If the user provides the path to or copies the existing **SmartBus Optimization** codebase into this workspace, this section will be updated with concrete reusable modules, scripts, schemas, and datasets.
