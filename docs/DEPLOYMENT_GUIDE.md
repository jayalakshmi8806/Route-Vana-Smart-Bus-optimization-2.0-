# RouteVana 2.0 — Deployment Guide

> [!IMPORTANT]
> No cloud infrastructure has been provisioned, published, or billed. All Docker, Firebase, AWS, and CI configurations are prepared cleanly for deployment when you are ready.

---

## 1. Environment Configuration

Copy the template and supply real secrets outside Git:

```bash
cp .env.example .env
python -c "import secrets; print(secrets.token_urlsafe(48))"
```

Mandatory variables in staging/production (enforced by `Settings.assert_production_safety()` in [config.py](file:///d:/PROJECTS/Routevana/backend/app/core/config.py)):
- `APP_ENV=production` (`sqlite` and dev default secrets fail fast on startup).
- `DATABASE_URL=postgresql+psycopg://<user>:<password>@<host>:5432/routevana`
- `QR_SIGNING_SECRET=<48+-char-random-secret>`
- `FIREBASE_PROJECT_ID` and `FIREBASE_CREDENTIALS_PATH` (or ADC on GCP/AWS)
- `GOOGLE_MAPS_API_KEY` (never commit keys into Git)
- `PAYMENT_SANDBOX_MODE=true` for sandbox testing (`false` only after server-side webhook integration).

---

## 2. Database Setup (PostgreSQL + PostGIS & Alembic)

1. Provision PostgreSQL 16 with PostGIS enabled (`CREATE EXTENSION IF NOT EXISTS postgis;`).
2. Run migrations from `backend/`:
   ```bash
   cd backend
   alembic upgrade head
   ```
3. Optional development sample data seed:
   ```bash
   python ../scripts/seed_transit_data.py
   ```

---

## 3. FastAPI & Web Dashboards (Docker Compose / AWS EC2)

### Local / Staging Container Stack

```bash
docker compose -f infrastructure/docker-compose.yml up --build
```

Services started:
- `postgis`: PostGIS 16 database on port `5432`.
- `api`: FastAPI + `ai_engine/` on port `8000` (runs `alembic upgrade head` then `uvicorn`).
- `dashboards`: Nginx serving **RouteVana Fleet** (`/fleet/`), **RouteVana City** (`/city/`), and `/assets/` on port `4173`.

### AWS EC2 Production Deployment

1. Launch an Ubuntu LTS EC2 instance (`t3.medium` or larger for PyTorch inference) behind an AWS Security Group allowing `80/tcp`, `443/tcp`, and restricting `5432/tcp` to private VPC/RDS security groups.
2. Install Docker Engine & Docker Compose plugin; configure AWS RDS PostgreSQL/PostGIS and AWS Secrets Manager / Parameter Store for `.env` injection.
3. Clone repository, generate `.env`, run `docker compose -f infrastructure/docker-compose.yml up -d --build`.
4. Terminate TLS with Nginx + Certbot (`certbot --nginx`) or an AWS Application Load Balancer with ACM certificates.
5. Configure FastAPI structured JSON logging ([logging.py](file:///d:/PROJECTS/Routevana/backend/app/core/logging.py)) to forward stdout logs to CloudWatch / OpenTelemetry.

---

## 4. Firebase Auth, Firestore Rules & Hosting

Configuration files live in [firebase/](file:///d:/PROJECTS/Routevana/firebase/firebase.json):
- Security rules: [firestore.rules](file:///d:/PROJECTS/Routevana/firebase/firestore.rules)
- Composite indexes: [firestore.indexes.json](file:///d:/PROJECTS/Routevana/firebase/firestore.indexes.json)

Setup steps when ready to deploy:
1. Enable **Email/Password**, **Google**, and **Phone OTP** providers in Firebase Authentication.
2. Assign trusted custom claims (`role`: `driver`, `operator`, `admin`) via Firebase Admin SDK for non-passenger accounts.
3. Deploy rules and indexes explicitly when approved:
   ```bash
   firebase deploy --only firestore:rules,firestore:indexes --project <your-project-id>
   ```
4. If deploying dashboards to separate Firebase Hosting targets rather than Nginx, copy `assets/brand/favicon.svg` into each dashboard's static folder.

---

## 5. Flutter Passenger App (Android & iOS)

Location: [mobile/passenger_app/](file:///d:/PROJECTS/Routevana/mobile/passenger_app/pubspec.yaml)

1. Verify dependencies and static checks:
   ```bash
   cd mobile/passenger_app
   flutter pub get
   flutter analyze --no-fatal-infos
   flutter test
   ```
2. **Android Build Setup:**
   - [AndroidManifest.xml](file:///d:/PROJECTS/Routevana/mobile/passenger_app/android/app/src/main/AndroidManifest.xml) reads `${GOOGLE_MAPS_API_KEY}` from Gradle `manifestPlaceholders`.
   - Before producing signed APK/AAB release binaries on a build machine with Android SDK installed, initialize the Gradle wrapper (`flutter create --platforms=android .` in a staging copy, preserving `AndroidManifest.xml`, `lib/`, `test/`, and `pubspec.yaml`) and run:
     ```bash
     flutter build appbundle --release \
       --dart-define=ROUTEVANA_API_URL=https://api.yourdomain.com \
       -PGOOGLE_MAPS_API_KEY=$GOOGLE_MAPS_API_KEY
     ```
3. **iOS Build Setup:**
   - [Info.plist](file:///d:/PROJECTS/Routevana/mobile/passenger_app/ios/Runner/Info.plist) declares `NSLocationWhenInUseUsageDescription`.
   - Configure `GMSServices.provideAPIKey` via Xcode `.xcconfig` / environment (never committed) in `AppDelegate.swift`, then archive via Xcode / `flutter build ipa --release --dart-define=ROUTEVANA_API_URL=https://api.yourdomain.com`.

---

## 6. Monitoring & Rollback Checklist

- Probe `GET /health` continuously for DB connectivity and request-ID tracing (`X-Request-ID`).
- Keep `GPS_SIMULATOR_ENABLED=false` and `PAYMENT_SANDBOX_MODE=false` once real GPS devices and live payment gateway webhooks are verified.
- Maintain PostgreSQL automated snapshots before running Alembic schema upgrades (`alembic downgrade -1` supported).
