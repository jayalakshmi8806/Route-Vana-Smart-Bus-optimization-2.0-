# RouteVana 2.0 — Implementation Roadmap & Dependencies

**Current Phase:** `PHASE 0` (Audit & Planning — Awaiting User Confirmation on Existing Codebase Location)

---

## 1. Phase Sequence & Dependency Graph

```mermaid
flowchart LR
    P0["Phase 0: Repo Audit"] --> P1["Phase 1: Branding & Architecture"]
    P1 --> P2["Phase 2: Backend, DB & RBAC"]
    P2 --> P3["Phase 3: Flutter Passenger Shell"]
    P2 --> P4["Phase 4: Bus, Route, Stop & Schedules"]
    P3 --> P4
    P4 --> P5["Phase 5: Live GPS & Google Maps"]
    P4 --> P6["Phase 6: LSTM & Traffic AI"]
    P5 --> P6
    P4 --> P7["Phase 7: Route & Fleet Optimization"]
    P6 --> P7
    P7 --> P8["Phase 8: EV Priority & Carbon Estimator"]
    P2 --> P9["Phase 9: QR Ticketing & Payment Sandbox"]
    P4 --> P9
    P8 --> P10["Phase 10: Eco-Points & Rewards"]
    P9 --> P10
    P5 --> P11["Phase 11: Fleet & City Dashboards"]
    P7 --> P11
    P8 --> P11
    P10 --> P11
    P11 --> P12["Phase 12: E2E QA, Security & Deployment"]
```

---

## 2. Detailed Phase Breakdown

| Phase | Scope & Deliverables | Hard Prerequisites / Dependencies | Verification Gate |
|---|---|---|---|
| **Phase 0** | Audit existing repo, produce 5 `docs/*.md` files + `DEVELOPMENT_STATUS.md`, identify gaps/risks | User confirmation on whether legacy SmartBus code exists elsewhere or greenfield start is approved | Audit docs complete; user sign-off |
| **Phase 1** | RouteVana brand assets (abstract-R SVG/PNG logos, light/dark, favicon, app icon), Flutter/Web design tokens (`Space Grotesk`, `Inter`, brand palette), repo skeleton | Phase 0 sign-off | Asset inspection & theme token compilation |
| **Phase 2** | FastAPI core (`/api/v1`), Pydantic v2 schemas, SQLAlchemy + Alembic migrations (PostgreSQL/PostGIS), Firebase Auth verification + RBAC, Firestore security rules (via `firestore-rules-author`), rate limiting & logging | Phase 1; Python 3.11/3.12 env (`uv`), PostgreSQL/PostGIS & Firebase project config | `pytest` unit/integration tests for auth, RBAC, DB CRUD |
| **Phase 3** | Flutter Passenger App scaffold (`mobile/passenger_app`), GoRouter navigation across all 20 screens, Riverpod/Provider, Firebase Auth UI, light/dark theme, loading/empty/error states, offline cache foundation | Phase 1, Phase 2 auth endpoints; **Flutter SDK installed** | `flutter analyze`, `flutter test` widget/routing tests |
| **Phase 4** | Bus, vehicle, route, ordered stop, and schedule CRUD APIs + seed scripts + Passenger search/route details/nearby stops/offline route storage | Phase 2, Phase 3 | Backend API tests + Flutter route search & offline cache tests |
| **Phase 5** | Driver/device GPS location ingestion API, Firestore live location stream + WebSocket fallback, Google Maps SDK rendering in Passenger App, clearly labelled Dev GPS Simulator | Phase 4; Google Maps API key | Simulated vs. device-flagged location tests + map integration test |
| **Phase 6** | `ai_engine/` EDA, preprocessing, chronological split, LSTM arrival model vs. baseline (MAE/RMSE), traffic state estimator, demand forecaster, FastAPI `/predictions` & `/traffic` inference | Phase 4, Phase 5 (historical/sample telemetry pipeline) | Reproducible training script, baseline comparison report, inference tests |
| **Phase 7** | Graph optimization engine (`Dijkstra`, `A*`, congestion/demand/capacity/cost constraints) separated from LSTM; `/optimization` API returning ranked alternatives + explanations | Phase 4, Phase 6 | Unit tests on deterministic graphs, constraint satisfaction tests |
| **Phase 8** | EV registry, battery/availability tracking, EV route prioritization constraints, documented-factor Carbon Emission Estimator (`/emissions`) with explicit assumption disclosures | Phase 7 | Calculation accuracy tests & constraint-priority tests |
| **Phase 9** | RouteVana Pay: fare engine, payment gateway sandbox integration, HMAC/JWT signed QR ticket generation, single-use server-side validation, refund/payment status, offline ticket wallet | Phase 2, Phase 4 | Duplicate redemption prevention tests, signature tamper tests, sandbox flow tests |
| **Phase 10** | Eco-Points engine: eligible journey validation (anti-fraud, never on app open), ledger, reward catalogue, redemption workflow | Phase 8, Phase 9 | Fraud/eligibility unit tests + end-to-end reward redemption test |
| **Phase 11** | RouteVana Fleet (`operator_dashboard`) and RouteVana City (`city_dashboard`) web UIs with role-scoped analytics, live fleet map, maintenance, alerts, and sustainability metrics | Phase 5–10; Node/Web toolchain | UI build + RBAC & API integration verification |
| **Phase 12** | Full security audit, Firestore rules audit, E2E workflows, Android/iOS build configs, FastAPI/AWS/Docker deployment guides, CI/CD pipelines, `MANUAL_TESTING_CHECKLIST.md` | Phases 1–11 | All automated suites passing; deployment dry-run (no unapproved cloud spend) |

---

## 3. Immediate Blockers to Resolve Before Phase 1

1. **Confirm Source Code Location:** Clarify whether an existing SmartBus Optimization directory should be imported into `d:\PROJECTS\Routevana`, or if Phase 1 should start greenfield here.
2. **Confirm Toolchain Availability:** Confirm whether Flutter SDK, Node.js, Docker, and Firebase CLI are installed on the machine (outside the restricted PATH entries observed in the sandbox) so Phase 3 and Phase 11 can run cleanly.
