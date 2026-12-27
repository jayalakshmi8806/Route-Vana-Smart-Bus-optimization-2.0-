# RouteVana Brand & Design System Guidelines

**Brand Name:** RouteVana  
**Tagline:** *Move Smarter. Move Greener.*  
**Positioning:** Global AI-powered intelligent mobility and sustainable public transportation platform.

---

## 1. Logo System

The RouteVana emblem is an **abstract transit route forming the letter R**:
- **Origin Node (Bottom-Left):** Represents departure and commuter accessibility.
- **Transit Spine & Upper Loop:** Transitions from Mobility Blue (`#173B65`) to Eco Green (`#25B779`), expressing intelligent routing and clean energy momentum.
- **Junction Node:** Represents real-time AI synchronization and network transfer points.
- **Express Diagonal Leg & Destination Node:** Anchors the letter **R** in Eco Green (`#25B779`), symbolizing sustainable arrival.

### Brand Asset Inventory (`assets/brand/`)
| Asset | Purpose | File |
|---|---|---|
| Standalone Mark (Vector) | Compact emblem, splash animations | [routevana-mark.svg](../assets/brand/routevana-mark.svg) |
| Standalone Mark (PNG) | Raster icon export (512×512) | [routevana-mark-512.png](../assets/brand/routevana-mark-512.png) |
| Primary Logo (Vector) | Default light-surface lockup + tagline | [routevana-logo-primary.svg](../assets/brand/routevana-logo-primary.svg) |
| Light-Mode Logo (Vector) | Cloud Mist (`#F2F6F4`) framed lockup | [routevana-logo-light.svg](../assets/brand/routevana-logo-light.svg) |
| Dark-Mode Logo (Vector) | Deep Forest (`#102D2B`) framed lockup | [routevana-logo-dark.svg](../assets/brand/routevana-logo-dark.svg) |
| App Icon (Vector & PNGs) | Mobile launcher & store icons (1024/512/192) | [routevana-app-icon.svg](../assets/brand/routevana-app-icon.svg) |
| Website Favicon (SVG/PNG/ICO) | Browser tabs for Fleet & City dashboards | [favicon.svg](../assets/brand/favicon.svg) |

---

## 2. Color Palette

| Token | Hex | Role |
|---|---|---|
| `deepForest` | `#102D2B` | Primary dark surfaces, headings on light UI, dark-mode canvas |
| `ecoGreen` | `#25B779` | Primary CTA, EV badges, Eco-Points, low-congestion/sustainable states |
| `mobilityBlue` | `#173B65` | Secondary brand accent, transit routes, informational panels |
| `cloudMist` | `#F2F6F4` | Light-mode app background, subtle card containers |
| `white` | `#FFFFFF` | Elevated cards, inputs, dark-mode primary typography |

### Semantic Status Colors
- **Low Traffic / EV Active / Verified:** `#25B779` (Eco Green)
- **Moderate Traffic / Experimental Prediction:** `#F59E0B` (Amber)
- **Heavy Traffic / Alert / Expired Ticket:** `#DC2626` (Crimson)
- **Offline / Cached Banner:** `#173B65` (Mobility Blue)

---

## 3. Typography

- **Headings:** `Space Grotesk` (`600` SemiBold, `700` Bold) — crisp geometric authority for KPIs, route numbers, ETAs, and page titles.
- **Body & UI Controls:** `Inter` (`400` Regular, `500` Medium, `600` SemiBold) — high-legibility tabular clarity for schedules, fares, and maps.

---

## 4. Layout & Accessibility Standards

- **Corner Radii:** Cards `16px`, interactive buttons/pills `12px`, modal sheets `24px`.
- **Spacing Scale:** `4px` base grid (`4`, `8`, `12`, `16`, `24`, `32`, `48`).
- **Contrast:** Minimum WCAG AA `4.5:1` for body text and `3:1` for large text and interactive icons.
- **Passenger Home Screen Priority (Uncluttered):**
  1. Welcome & current location
  2. Search destination
  3. Nearby buses
  4. Live tracking shortcut
  5. Estimated arrival times
  6. Quick ticket access
  7. Eco-points balance
