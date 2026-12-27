# RouteVana 2.0

**Move Smarter. Move Greener.**

RouteVana is an AI-powered intelligent public transportation and sustainable mobility platform combining predictive arrival analytics, constraint-based route optimization, GPS live tracking, smart QR ticketing, EV prioritization, carbon estimation, and commuter Eco-Points.

> [!NOTE]
> **Current Project Stage:** Phases 0–12 Implemented & Automated Suites Verified (Ready for Staging Deployment upon Approval).  
> See [DEVELOPMENT_STATUS.md](./DEVELOPMENT_STATUS.md) for verified module statuses, test evidence, and explicit disclosures distinguishing live vs. sandbox/sample workflows.

---

## Brand Identity

- **Primary Palette:**
  - Deep Forest `#102D2B`
  - Eco Green `#25B779`
  - Mobility Blue `#173B65`
  - Cloud Mist `#F2F6F4`
  - White `#FFFFFF`
- **Typography:** `Space Grotesk` (Headings) & `Inter` (Body)
- **Brand Assets & Tokens:** See [assets/brand/](./assets/brand/), [design_system/](./design_system/), and [docs/BRAND_GUIDELINES.md](./docs/BRAND_GUIDELINES.md).

---

## Ecosystem Structure

| Directory | Purpose | Phase |
|---|---|---|
| `mobile/passenger_app/` | RouteVana Passenger Flutter App (20 screens, GoRouter, offline cache) | Phase 3+ |
| `operator_dashboard/` | RouteVana Fleet — Operator fleet, EV, driver & schedule dashboard | Phase 11 |
| `city_dashboard/` | RouteVana City — Smart-city congestion, demand & emissions analytics | Phase 11 |
| `backend/` | FastAPI `/api/v1` REST + WebSockets, SQLAlchemy/PostGIS, RBAC | Phase 2+ |
| `ai_engine/` | LSTM arrival prediction, traffic & demand models, Dijkstra/A* optimizer | Phase 6–8 |
| `firebase/` | Firestore security rules, indexes, and Firebase config | Phase 2+ |
| `infrastructure/` | Docker, FastAPI deployment, CI/CD, and cloud provisioning guides | Phase 12 |
| `assets/brand/` & `design_system/` | Logos, icons, favicons, JSON/CSS/Dart design tokens | Phase 1 |
| `docs/` | Audit, architecture, API spec, brand guidelines, roadmap | Phase 0–12 |
| `scripts/` | Deterministic asset generators, seed scripts, dev GPS simulator | Phase 1+ |

---

## Documentation

- [Project Audit (Phase 0)](./docs/PROJECT_AUDIT.md)
- [Existing Features Inventory](./docs/EXISTING_FEATURES.md)
- [System Architecture](./docs/ROUTEVANA_ARCHITECTURE.md)
- [API Specification (`/api/v1`)](./docs/API_DOCUMENTATION.md)
- [Database Schema](./docs/DATABASE_SCHEMA.md)
- [Brand & Design System Guidelines](./docs/BRAND_GUIDELINES.md)
- [Deployment Guide (Docker, AWS, Firebase, Flutter)](./docs/DEPLOYMENT_GUIDE.md)
- [Security Audit & Firestore Rules Assessment](./docs/SECURITY_AUDIT.md)
- [Manual QA & Testing Checklist](./docs/MANUAL_TESTING_CHECKLIST.md)
- [Implementation Roadmap](./docs/IMPLEMENTATION_ROADMAP.md)
- [Development Status Tracker](./DEVELOPMENT_STATUS.md)
