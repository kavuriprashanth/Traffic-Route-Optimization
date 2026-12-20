# Meridian Design Specification

Authoritative visual and page-behaviour specification derived from the project design requirements and the attached **Traffic Intelligence** concept board. If a concept image and behavioural requirements disagree, the image wins on layout and the behavioural spec wins on functionality.

## 1. Honesty Rules (UI Copy & Badges)

1. Traffic is **simulated** (BPR model) unless a real feed is connected. Label it **"Simulated"** / **"Simulated BPR model"** wherever traffic state appears. Never say "live traffic".
2. **QIGA** and **QUBO** are classical algorithms executed on a normal CPU. Label them **"quantum-inspired (classical CPU)"**. Never imply quantum hardware.
3. No fake buttons, no placeholder controls presented as working, and no hardcoded numbers dressed up as measurements. Unimplemented features are hidden or explicitly labeled **"Planned"**.
4. Every displayed metric traces to a real computation, with formula documentation or tooltip.

## 2. Visual Language

- **Style:** Minimal, realistic, light, product-grade. No gradients, glows, emoji, confetti, or decorative effects.
- **Font:** `Inter` only (`font-sans`).
  - Page title: `22px`, weight `600` (`text-[22px] font-semibold leading-tight`)
  - Section title: `14px–16px`, weight `600`
  - Body text: `14px`, weight `400–500`
  - Labels / table headers / metadata: `12px`, weight `500`
- **Shape & Elevation:**
  - Panels / cards: `8px` radius (`rounded-lg`), `1px solid #E3E8EE`, **no shadow**.
  - Controls (buttons, inputs, selects): `6px` radius (`rounded-md`).
  - Floating map overlays only: subtle shadow (`shadow-sm` / `0 2px 8px rgba(15, 23, 42, 0.08)`).

## 3. Color Tokens (Tailwind v4 `@theme` in `src/index.css`)

| Token | Hex | Role |
| :--- | :--- | :--- |
| `--color-page` | `#F4F6F8` | App content background |
| `--color-surface` | `#FFFFFF` | Sidebar, cards, floating panels |
| `--color-border` | `#E3E8EE` | 1px panel borders, dividers, table rules |
| `--color-ink` | `#1F2937` | Primary text |
| `--color-muted` | `#5B6675` | Secondary text, subtitles, labels (>= 4.5:1 on white) |
| `--color-accent` | `#1A73E8` | Only brand accent (active nav text/tint, primary action, selected route) |
| `--color-accent-soft` | `#EBF3FE` | Active sidebar item background |
| `--color-status-free` | `#16A34A` | Free flow / healthy status |
| `--color-status-moderate` | `#D97706` | Moderate congestion / warning |
| `--color-status-heavy` | `#EA580C` | Heavy congestion |
| `--color-status-severe` | `#DC2626` | Severe congestion / incidents / errors |
| `--color-chart-slate` | `#64748B` | Secondary chart series |
| `--color-chart-teal` | `#0F766E` | Tertiary chart series |

## 4. App Shell & Navigation

- **Left Sidebar:** Fixed `208px` width on desktop (`w-52`), white background (`#FFFFFF`), `1px` right border (`#E3E8EE`). Collapses cleanly at tablet/mobile widths.
- **Brand wordmark:** `Meridian` (top of sidebar).
- **Primary links (6, exact order):**
  1. `Overview` (`/`)
  2. `Route Planner` (`/planner`)
  3. `Traffic Intelligence` (`/traffic`)
  4. `Algorithm Comparison` (`/compare`)
  5. `Benchmark Arena` (`/benchmark`)
  6. `Analytics` (`/analytics`)
- **Sidebar footer:** Honest data-mode note (e.g., `Simulated BPR model — not a live feed.`).
- **Content area:** `#F4F6F8` background, top header row with page title (`22px / 600`), concise subtitle (`14px`, `#5B6675`), and right-aligned data-source badge.

## 5. Maps

- Standard OpenStreetMap raster tiles (`https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png`) with `© OpenStreetMap contributors` attribution always visible.
- Never plot **schematic** graphs (such as Sioux Falls TNTP, `coordinate_system = "schematic"`) on a geographic Leaflet map; render schematic graphs on a dedicated SVG/Canvas diagram instead.
- Route Planner map fills the content area with floating white control/result panels over it (subtle shadow allowed).
- Semantics:
  - Selected route: `#1A73E8` (blue)
  - Alternative routes: `#64748B` (grey)
  - Congestion segments: Free `#16A34A`, Moderate `#D97706`, Heavy `#EA580C`, Severe `#DC2626`
  - Incidents: circular `#DC2626` markers with `!` glyph and crisp white border

## 6. Accessibility & Responsiveness

- Text contrast at least `4.5:1`.
- Semantic HTML buttons, labels, landmarks, tables, and visible keyboard focus outlines.
- Responsive down to tablet width (`768px`) without horizontal page overflow.

## 7. Required Pages & Layout Blueprints

### 7.1 Overview (`/`)
- Top row: KPI summary cards computed from the active simulation and stored runs (no hardcoded placeholders).
- Main grid: Corridor map preview (Hyderabad `wgs84` road network) + activity-by-hour chart + traffic-condition split chart.
- Bottom section: Recent requests / runs table.

### 7.2 Route Planner (`/planner`)
- Full-bleed Leaflet map filling the content area.
- Floating panels for origin/destination search (backend geocoding proxy), vehicle mode selector (`car`, `motorcycle`, `truck` using backend Valhalla costing), route comparison table (time, distance, delay, CO2, data source label per route), and collapsible turn-by-turn directions with optional GPS follow.
- 2–3 distinct alternative routes with per-segment congestion coloring (BPR on the shared graph).

### 7.3 Traffic Intelligence (`/traffic`)
- Header with top-right data-source pill (e.g., `Simulated BPR model`).
- Two-column desktop layout matching the attached concept board:
  - **Left (~65%):** Large OSM map with top-left floating pill `Simulated BPR model - not a live feed`, congestion-colored road segments, red `!` incident markers, and bottom-left floating legend (`Free`, `Moderate`, `Heavy`, `Severe`, `Incident`).
  - **Right stack (~35%):**
    1. `Congestion index, 24 h` line chart card (with peak hour indicator).
    2. `Road conditions` table card (`Road`, `State`, `V/C`).
    3. `Incidents` list card (numbered list with capacity multiplier / spillback impact + add/clear controls).
- Time-of-day and weather controls that recompute segment BPR state and trigger re-routing.

### 7.4 Algorithm Comparison (`/compare`)
- Scenario selector + prominent notice: **"Quantum-inspired algorithms run classically on a CPU."**
- Run all 5 solvers (`Dijkstra`, `A*`, `Classical GA`, `QIGA`, `QUBO`) on one shared scenario against the Frank-Wolfe reference bound.
- Results table (`runtime`, `cost index / TSTT`, `gap to bound`), convergence chart, and runtime bar chart.

### 7.5 Benchmark Arena (`/benchmark`)
- Controls: network (`Sioux Falls TNTP [schematic]` or `Hyderabad [WGS84]`), solvers, fleet size, demand scale, seed, and repeat count.
- Reproducible execution via backend API (identical seed produces identical output).
- Leaderboard table with mean and 95% CI, live/updated convergence chart, run log, and export to JSON / CSV.

### 7.6 Analytics (`/analytics`)
- Aggregated statistics from stored runs and simulated demand.
- Every metric explicitly documents its formula (tooltip or inline reference link).
