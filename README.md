# Indoor $\text{PM}_{2.5}$ Digital Twin — Project Documentation

<p align="center">
  <img src="./img/live_prediciton_page.png" alt="Main Page" width="60%">
  <br>
  <a href="./img">See more pictures</a>
</p>

## 1. Project Overview

The **Indoor $\text{PM}_{2.5}$ Digital Twin** is a full-stack web application designed to estimate, forecast, and simulate indoor fine particulate matter ($\text{PM}_{2.5}$) concentrations in real time—without requiring physical indoor air quality sensors.

By combining real-time and historical outdoor environmental data (from **OpenAQ v3** and **Open-Meteo**) with a calibrated **physics-based mass-balance model** and **machine learning (Random Forest) models**, the application enables both everyday residents and scientific researchers to understand how outdoor pollution, weather conditions, and indoor activities (such as cooking or running an air purifier) impact indoor air quality.

### Core Modeling Architecture
The Digital Twin inference engine integrates four complementary models:
- **Calibrated Mass-Balance Model (Physics-Only):** Simulates indoor PM<sub>2.5</sub> dynamics using outdoor infiltration, wind speed (<i>c</i><sub>w</sub>), relative humidity (<i>c</i><sub>h</sub>), baseline air exchange (<i>k</i><sub>base</sub>), internal emission sources (<i>α</i><sub>source</sub>), and air purification sinks (<i>β</i><sub>purifier</sub>).
- **Model A1 (Direct AI):** A Random Forest regressor trained to predict indoor PM<sub>2.5</sub> directly from outdoor PM<sub>2.5</sub>, meteorological features, and cyclical time-of-day encodings.
- **Model A2 (1-Hour Outdoor Forecaster):** A lag-based Random Forest model that forecasts outdoor PM<sub>2.5</sub> one hour ahead using 1h, 2h, and 3h lagged outdoor measurements and weather context.
- **Model A3 (Hybrid Residual AI):** Combines the calibrated physics-based estimate with a Random Forest residual correction model (Indoor<sub>A3</sub> = Indoor<sub>physics</sub> + Δ<sub>RF</sub>) for improved accuracy while preserving physical consistency.

> **Scientific Disclaimer:** In live and seasonal open-loop modes, all indoor $\text{PM}_{2.5}$ values are model-based estimates rather than direct physical sensor measurements. The application explicitly flags these outputs as unvalidated estimates.

### Quick Comparison Matrix

| Model | Paradigm | Target Variable | Key Inputs | Primary Role in the Application | Key Strength / Limitation |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **Physics-Only** | Calibrated Mass-Balance ODE | Indoor PM<sub>2.5</sub> | Outdoor PM<sub>2.5</sub>, wind speed, relative humidity, building/intervention parameters (<i>k</i><sub>base</sub>, <i>c</i><sub>w</sub>, <i>c</i><sub>h</sub>, <i>α</i><sub>source</sub>, <i>β</i><sub>purifier</sub>) | Baseline reference (UC 1, UC 4) & engine for **What-If Simulator (UC 2)** | Physically interpretable & supports counterfactual interventions (cooking, air purifier); simplifies unmodeled occupancy patterns |
| **Model A1 (Direct AI)** | Pure Machine Learning (Random Forest) | Indoor PM<sub>2.5</sub> | Outdoor PM<sub>2.5</sub>, meteorological context, cyclical time encodings (`hour_sin`, `hour_cos`) | Pure data-driven benchmark for Researchers (UC 1, UC 4, UC 7) | Captures nonlinear correlations and diurnal patterns automatically; lacks physical constraints and cannot simulate custom interventions |
| **Model A2 (Outdoor Forecaster)** | Lag-Based Machine Learning (Random Forest) | **Outdoor** PM<sub>2.5</sub> (<i>t</i> + 1h) | 1h, 2h, and 3h lagged outdoor PM<sub>2.5</sub> measurements + weather context | Generates the **1-hour-ahead outdoor forecast** boundary condition (UC 1, UC 7) | Extends live monitoring 1 hour into the future; predicts *outdoor* rather than *indoor* air quality |
| **Model A3 (Hybrid Residual AI)** | Physics-Guided Machine Learning (Physics + RF Residual) | Indoor PM<sub>2.5</sub> | Physics-Only indoor estimate + outdoor PM<sub>2.5</sub>, weather, and cyclical time features | **Primary indoor prediction model** for Live Monitoring (UC 1) & Seasonal Analysis (UC 4) | Combines physical consistency with ML accuracy by correcting systematic physics residuals |

### How the Models Differ & Work Together

1. **Indoor vs. Outdoor Target:** **Model A2** predicts *outdoor* PM<sub>2.5</sub> (one step ahead), whereas **Physics-Only**, **Model A1**, and **Model A3** estimate *indoor* PM<sub>2.5</sub>.
2. **Data-Driven vs. Mechanistic:** **Model A1** is purely statistical, **Physics-Only** is purely mechanistic, and **Model A3** bridges both paradigms through residual learning.
3. **Forecasting vs. Counterfactual Simulation:**
   * In **Live Monitoring (UC 1)**, outdoor data is ingested (OpenAQ v3 with Open-Meteo fallback), **Model A2** forecasts the next hour outdoors, and **Physics-Only**, **A1**, and **A3** compute the corresponding indoor trajectories.
   * In **What-If Simulation (UC 2)**, only the **Physics-Only** engine is perturbed via <i>α</i><sub>source</sub>, <i>β</i><sub>purifier</sub>, and ventilation sliders to compare **Baseline** vs. **Scenario** indoor curves.
   * In **Seasonal Analysis (UC 4)**, **Physics-Only**, **A1**, and **A3** run side-by-side over historical multi-week/seasonal windows to compare Indoor/Outdoor (I/O) ratios and peak infiltration lag times.

---

## 2. System Architecture

The application follows a containerized three-tier architecture orchestrated via **Docker Compose**:

1. **Frontend (React + Nginx):** A Single-Page Application (SPA) built with React, TypeScript, and Vite, served by an Nginx web server. Nginx also acts as a reverse proxy, forwarding `/api/*` and `/health` requests over the internal Docker network to the FastAPI backend.
2. **Backend (FastAPI + ML Engine):** A Python REST API handling JWT authentication, role-based access control (RBAC), external API ingestion (OpenAQ & Open-Meteo), real-time and historical ML/physics inference, and CSV export generation.
3. **Database (PostgreSQL 16):** Stores user accounts, saved geographic locations, and persisted live/What-If simulation runs.

### Repository Structure

```text
DigitalTwin_Project_DE_IK/
├── docker-compose.yml              # Unified orchestration (Postgres, Backend, Frontend)
├── backend/
│   ├── Dockerfile                  # Python 3.12-slim container image
│   ├── .dockerignore
│   ├── .env.example                # Environment variable template
│   ├── requirements.txt            # Pinned Python & ML dependencies (scikit-learn==1.9.1)
│   └── app/
│       ├── main.py                 # FastAPI entrypoint & lifespan model loader
│       ├── config.py               # Settings management
│       ├── database.py             # SQLAlchemy engine & session setup
│       ├── models.py               # ORM models (User, Location, SimulationRun)
│       ├── schemas.py              # Pydantic request/response schemas
│       ├── auth.py                 # JWT token generation & password hashing
│       ├── ml/
│       │   ├── artifacts/          # Pre-trained .joblib models & evaluation_metrics.json
│       │   ├── physics.py          # Calibrated mass-balance simulator
│       │   ├── features.py         # Feature engineering for A1, A2, A3
│       │   ├── predictor.py        # DigitalTwinPredictor inference engine
│       │   ├── seasonal.py         # Stateless seasonal/historical impact analyzer (UC4)
│       │   └── external_apis.py    # OpenAQ v3 & Open-Meteo API clients
│       └── routers/
│           ├── auth.py             # Registration & login endpoints
│           ├── locations.py        # Location search & CRUD endpoints
│           ├── simulations.py      # Live predictions, What-If, History, CSV export
│           └── seasonal.py         # Researcher-only seasonal analysis endpoint
└── frontend/
    ├── Dockerfile                  # Multi-stage Node 20 build -> Nginx Alpine runtime
    ├── .dockerignore
    ├── nginx.conf                  # SPA routing & /api/ reverse proxy config
    └── src/
        ├── App.tsx                 # Main application shell & tab navigation
        ├── context/AuthContext.tsx # JWT auth state & role management
        ├── lib/api.ts              # Typed REST API client
        └── components/             # Live Monitoring, What-If, Seasonal Analysis, History, Analytics
```

---

## 3. Technology Stack

| Layer | Technologies & Libraries |
| :--- | :--- |
| **Frontend** | React, TypeScript, Vite, Tailwind CSS, Recharts (interactive time-series & comparison charts), Lucide React (icons), Nginx (production serving & reverse proxy) |
| **Backend** | Python 3.12, FastAPI, Uvicorn, SQLAlchemy ORM, Pydantic, Python-JOSE / JWT, Passlib (bcrypt) |
| **Machine Learning & Data** | Scikit-Learn, NumPy, Pandas, Joblib (model serialization) |
| **Database** | PostgreSQL 16 (Alpine) with persistent Docker volume (`postgres_data`) |
| **External Data APIs** | OpenAQ v3 API (ground-level PM<sub>2.5</sub> stations), Open-Meteo Forecast API, Open-Meteo Archive API (historical weather), Open-Meteo Air Quality API (automatic PM<sub>2.5</sub> fallback), Open-Meteo Geocoding API |
| **DevOps & Containerization** | Docker, Docker Compose, Git |

---

## 4. Project Actors & Role-Based Access Control (RBAC)

The application supports two distinct user roles enforced at both the API level (via JWT claims) and the UI level:

### Actor 1: Resident / Homeowner (`resident`)
* **Profile:** An everyday end-user with no specialized background in physical modeling or data science.
* **Goal:** Monitor estimated indoor air quality at their home location in real time, evaluate simple daily interventions (e.g., cooking, turning on an air purifier), and export personal exposure logs.

### Actor 2: Air Quality Analyst / Researcher (`researcher`)
* **Profile:** A technical or scientific user (environmental engineer, data scientist, or Digital Twin developer) analyzing model behavior, transferability, and seasonal infiltration dynamics.
* **Goal:** Test the Digital Twin across diverse geographic locations and seasons, manipulate physical mass-balance parameters directly, inspect benchmark validation metrics, and export structured time-series data for offline statistical analysis.

| Capability / Feature | Resident (`resident`) | Researcher (`researcher`) |
| :--- | :---: | :---: |
| Live Indoor $\text{PM}_{2.5}$ Monitoring & 1h Forecast (UC1) | Yes | Yes |
| What-If Simulator — Everyday Presets (UC2) | Yes | Yes |
| What-If Simulator — Custom Physical Sliders ($\alpha_{\text{source}}$, $\beta_{\text{purifier}}$, $k_{\text{base}}$, $c_w$, $c_h$) | No | Yes |
| Custom Location Search & Management (UC3) | Yes | Yes |
| Seasonal / Historical Date Range Impact Analysis (Researcher UC4) | No (`403 Forbidden`) | Yes |
| CSV Export of Simulation & Seasonal Results | Yes | Yes |
| Saved Simulation History & Reloading | Yes | Yes |
| Model Validation Metrics Dashboard (RMSE, MAE, $R^2$) | No (`403 Forbidden`) | Yes |

---

## Use Cases

### Overview Matrix

| ID | Use Case | Actors | Key Capabilities & Outputs |
| :--- | :--- | :--- | :--- |
| **UC 1** | Live Indoor PM2.5 Monitoring & 1-Hour Forecasting | Resident, Researcher | Real-time OpenAQ / Open-Meteo ingestion, WHO health status card, 1h forecast, Researcher-only **Hide Physics** model toggle |
| **UC 2** | "What-If" Scenario Simulator | Resident, Researcher | Preset & custom indoor intervention modeling ($\alpha_{\text{source}}$, $\beta_{\text{purifier}}$), Baseline vs. Scenario chart & 4 comparison KPIs |
| **UC 3** | Custom Location Search & Management | Resident, Researcher | City geocoding & coordinate search, timezone resolution, saved personal locations & default location switching |
| **UC 4** | Indoor vs. Outdoor Impact Analysis Across Seasons | Researcher only | Season presets & custom historical date range (Open-Meteo Archive + OpenAQ), Physics + A1 + A3 comparison, 4 seasonal KPIs, stateless CSV export |
| **UC 5** | Exporting Simulation Results & Run History | Resident, Researcher | One-click CSV export of synchronized time series, persistent history of past live & what-if simulation runs |
| **UC 6** | User Authentication, Role-Based Access & Data Persistence | Resident, Researcher | User registration, JWT-based login, role enforcement (`resident` vs. `researcher`), PostgreSQL persistence of user locations & runs |
| **UC 7** | Model Validation Metrics Dashboard | Researcher only | Offline test-set benchmark comparing A1, A2, and A3 models via **RMSE**, **MAE**, and **$R^2$** tables and charts |

---

### UC 1: Live Indoor Air Quality Estimation & 1-Hour Forecasting (Live Monitoring)

* **Actors:** Resident / Homeowner, Air Quality Analyst / Researcher
* **User Stories:**
  * *Resident:* "As a resident, I want to check the estimated current indoor PM2.5 level of my home with a single click using nearby outdoor air quality and weather data, so that I know whether my indoor air is safe to breathe even without owning a physical indoor sensor."
  * *Researcher:* "As a researcher, I want to fetch live outdoor PM2.5 and meteorological boundary conditions on demand and run the calibrated Digital Twin in open-loop mode, so that I can observe real-time model behavior and compare baseline physics against AI models without physical indoor sensor feedback."
* **Implementation & Features:**
  * Fetches recent hourly outdoor PM2.5 from **OpenAQ v3** (with automatic fallback to the **Open-Meteo Air Quality API**) and meteorological context (relative humidity, wind speed) from the **Open-Meteo API**.
  * Runs the full inference pipeline (`POST /api/predictions/live`): **Calibrated Mass-Balance (Physics-Only)**, **Direct AI (A1)**, **1-Hour Outdoor Forecast (A2)**, and **Hybrid Residual AI (A3)**.
  * Displays interactive Recharts time-series plots, color-coded WHO air quality status cards, and a transparent *"Unvalidated Model Estimate"* disclaimer.
  * **Role-Specific Visualization Controls:**
    * **Resident view:** Displays only the streamlined core/default prediction curves to keep the interface intuitive and focused on actionable indoor air quality.
    * **Researcher view (`Hide Physics` button):** Provides a dedicated **`Hide Physics`** toggle button exclusive to researchers. Clicking it hides the **Direct AI (A1)** and **Physics-Only Baseline** curves from the chart so researchers can toggle between full multi-model comparison and a cleaner view of the primary Hybrid (A3) / Outdoor trajectories.

---

### UC 2: "What-If" Simulator — Impact of Indoor Sources & Air Purifiers

* **Actors:** Resident / Homeowner, Air Quality Analyst / Researcher
* **User Stories:**
  * *Resident:* "As a resident, I want to simulate how my room's air quality changes when I cook or turn on an air purifier, so that I can decide when to ventilate or how long to run my purifier to keep my family safe."
  * *Researcher:* "As a researcher, I want to adjust internal emission ($\alpha_{\text{source}}$) and removal ($\beta_{\text{purifier}}$) rates and ventilation parameters in the mass-balance equation, so that I can analyze indoor pollutant decay curves and quantify the effectiveness of different mitigation interventions."
* **Implementation & Features:**
  * Exposes `GET /api/simulations/presets` and `POST /api/simulations/what-if` powered by the calibrated `simulate_advanced_indoor_aq` physics engine.
  * **Resident view:** Offers intuitive one-click intervention presets (e.g., *Cooking*, *Air Purifier On*, *Open Window*).
  * **Researcher view:** Unlocks granular parameter sliders (`k_base`, `c_w`, `c_h`, `alpha_source`, `beta_purifier`) for custom sensitivity experiments.
  * Plots the **Baseline** vs. **Scenario** indoor PM2.5 curves together and renders **four summary KPI cards** to quantify intervention impact at a glance:
    * **Baseline Mean** (µg/m³)
    * **Scenario Mean** (µg/m³)
    * **Baseline Peak** (µg/m³)
    * **Scenario Peak** (µg/m³)

---

### UC 3: Custom Location Selection & Management (Location Selector)

* **Actors:** Resident / Homeowner, Air Quality Analyst / Researcher
* **User Stories:**
  * *Resident:* "As a resident, I want to select my own city or enter my home's coordinates, so that the simulation reflects the real outdoor pollution and weather conditions of my neighborhood rather than only Weslaco."
  * *Researcher:* "As a researcher, I want to test the calibrated Digital Twin across different geographic locations and climate regimes, so that I can evaluate how regional outdoor pollution and weather patterns influence indoor infiltration."
* **Implementation & Features:**
  * Integrates city geocoding (`GET /api/locations/search`) and full CRUD location management (`GET`, `POST`, `DELETE /api/locations`).
  * Automatically resolves latitude, longitude, and local IANA timezone for accurate cyclical hour features (`hour_sin`, `hour_cos`) and local timestamp display.
  * Allows users to save multiple locations to their profile and switch their active default location directly from the navigation header.

---

### UC 4: Indoor vs. Outdoor Impact Analysis Across Seasons

* **Actor:** Air Quality Analyst / Researcher *(restricted via RBAC; returns `403 Forbidden` for Residents)*
* **User Story:** "As a researcher, I want to compare how outdoor PM2.5 and weather conditions affect indoor air quality across different seasons (e.g., winter vs. summer), so that I can evaluate seasonal infiltration patterns and provide data-driven guidance to residents."
* **Implementation & Features:**
  * Integrated as a Researcher-only mode toggle (*Live Prediction (72h)* $\leftrightarrow$ *Seasonal / Date Range (UC4)*) backed by `POST /api/predictions/seasonal`.
  * Provides 4 quick **Season Presets** (*Winter*, *Spring*, *Summer*, *Autumn*) alongside two custom date pickers (`start_date`, `end_date`, up to a 92-day window).
  * Retrieves historical hourly weather from the **Open-Meteo Archive API** and historical outdoor PM2.5 from **OpenAQ v3** (with **Open-Meteo Air Quality Archive** fallback).
  * Executes all three indoor estimation models simultaneously—**Calibrated Mass-Balance (Physics)**, **Direct AI (A1)**, and **Hybrid Residual AI (A3)**—plotting Outdoor vs. Estimated Indoor PM2.5 with individual curve visibility toggles.
  * Displays **four seasonal summary KPI cards**:
    * **Avg Indoor / Outdoor (I/O) Ratio** (comparing Hybrid A3, Direct AI A1, and Physics infiltration factors)
    * **Peak Lag Time (hours)** (cross-correlation infiltration delay across A3, A1, and Physics)
    * **Avg PM2.5 (µg/m³)** (mean & peak Outdoor PM2.5 alongside mean Indoor PM2.5 for A3, A1, and Physics)
    * **Seasonal Weather Avg** (mean temperature in °C, mean relative humidity in %, mean wind speed in m/s, and total hourly record count)
  * **Stateless Execution & Export:** Historical queries are intentionally **not persisted** to the PostgreSQL database (`persisted: false`), keeping the run history clean while enabling immediate client-side **CSV download** of all hourly series and model outputs.

---

### UC 5: Exporting Simulation Results & Persistent Run History (CSV Download)

* **Actors:** Resident / Homeowner, Air Quality Analyst / Researcher
* **User Stories:**
  * *Resident:* "As a resident, I want to download my home's estimated indoor PM2.5 timeline as a CSV file with one click, so that I can keep a personal exposure log or share it with a healthcare professional."
  * *Researcher:* "As a researcher, I want to export the complete simulated, synchronized, and one-step-ahead predicted time series as a CSV file, so that I can perform further statistical error analysis (MAE/RMSE) or generate reports in external tools."
* **Implementation & Features:**
  * Every Live Prediction (UC 1) and What-If Simulation (UC 2) is saved to the user's personal **History** tab (`GET /api/simulations`) so previous experiments can be revisited and reloaded.
  * Provides one-click CSV export (`GET /api/simulations/{run_id}/export`) directly from active results and from the History view, outputting synchronized timestamps, outdoor boundary conditions, and model predictions.

---

### UC 6: User Authentication, Role-Based Access Control (JWT) & Data Persistence

* **Actors:** Resident / Homeowner, Air Quality Analyst / Researcher
* **User Story:** "As a user, I want to register an account with my role and securely sign in, so that my saved locations and simulation history persist across sessions and the interface exposes tools appropriate to my role."
* **Implementation & Features:**
  * **Registration & Login (`POST /api/auth/register`, `POST /api/auth/login`):** Users create an account selecting either the `resident` or `researcher` role; passwords are securely hashed before storage in PostgreSQL.
  * **Stateless JWT Session Management:** Upon login, FastAPI issues a signed JSON Web Token (JWT) with configurable expiration (`ACCESS_TOKEN_EXPIRE_MINUTES`), validated on all protected routes via `get_current_user`.
  * **Role-Based Access Control (RBAC):** Enforces strict separation between roles on both backend and frontend—researcher-exclusive endpoints (`/api/predictions/seasonal`, `/api/analytics/metrics`) reject `resident` tokens with HTTP `403 Forbidden`, while the React UI dynamically hides researcher-only tabs, sliders, and toggles for residents.
  * **User-Scoped Data Persistence:** All saved locations (UC 3) and Live/What-If simulation runs (UC 1, UC 2, UC 5) are linked to the authenticated `user_id` in PostgreSQL, ensuring data isolation and persistence across browser sessions and container restarts.

---

### UC 7: Model Validation Metrics Dashboard (RMSE, MAE, $R^2$)

* **Actor:** Air Quality Analyst / Researcher *(restricted via RBAC; returns `403 Forbidden` for Residents)*
* **User Story:** "As a researcher, I want to inspect standardized validation metrics (RMSE, MAE, and $R^2$) for the trained Digital Twin models on the held-out test dataset, so that I can quantitatively compare Physics-Only, Direct AI (A1), Outdoor Forecasting (A2), and Hybrid Residual (A3) performance."
* **Implementation & Features:**
  * Exposed via a dedicated Researcher-only endpoint (`GET /api/analytics/metrics`) reading the precomputed test-set evaluation results (`evaluation_metrics.json` generated from the held-out June 2024 validation dataset).
  * Rendered in a dedicated **Model Validation** tab in the React frontend featuring both a structured metrics comparison table and visual bar charts comparing **RMSE** (Root Mean Squared Error), **MAE** (Mean Absolute Error), and **$R^2$** (Coefficient of Determination) across models.
  * Enables researchers to demonstrate scientifically why the **Hybrid Residual (A3)** architecture improves upon pure physics or standalone direct ML baselines before deploying predictions to residents.

### 5.2 Additional Application Features

Beyond the core Use Cases, the web application includes several production-oriented features:

1. **JWT Authentication & Secure Multi-User Support:**
   * Full user registration and login workflow with bcrypt password hashing and signed JWT Bearer tokens.
   * Each user's saved locations and simulation history are isolated per account.
2. **Persistent Simulation History:**
   * Live Prediction and What-If runs are automatically persisted to PostgreSQL.
   * Users can browse past runs in the **History** tab, reload previous charts/parameters, or export any historical run as CSV.
3. **Researcher Model Validation Dashboard:**
   * A dedicated **Model Validation** view (restricted to `researcher` accounts) displaying pre-computed benchmark metrics (**RMSE**, **MAE**, and **$R^2$**) comparing Physics-Only, A1, A2, and A3 models on held-out test data.
4. **Resilient External Data Fallback:**
   * Whenever nearby OpenAQ v3 monitoring stations lack sufficient hourly coverage for a requested location or date range, the backend seamlessly falls back to the **Open-Meteo Air Quality API** and clearly annotates the data source in the UI.

---

## 6. Key API Endpoints

| Method | Endpoint | Access | Description |
| :--- | :--- | :--- | :--- |
| `POST` | `/api/auth/register` | Public | Register a new `resident` or `researcher` account |
| `POST` | `/api/auth/login` | Public | Authenticate and receive a JWT access token |
| `GET` | `/api/locations/search` | Auth | Search cities and retrieve coordinates/timezone |
| `GET/POST/DELETE` | `/api/locations` | Auth | Manage user's saved locations |
| `POST` | `/api/predictions/live` | Auth | Run live 72h estimation & 1h forecast (persisted) |
| `POST` | `/api/predictions/seasonal` | Researcher | Run stateless historical/seasonal analysis (Physics, A1, A3) |
| `GET` | `/api/simulations/presets` | Auth | Retrieve What-If scenario presets |
| `POST` | `/api/simulations/what-if` | Auth | Run What-If baseline vs. scenario simulation |
| `GET` | `/api/simulations` | Auth | List user's persisted simulation runs |
| `GET` | `/api/simulations/{id}/export` | Auth | Download a persisted run as CSV |
| `GET` | `/api/analytics/metrics` | Researcher | Retrieve model validation metrics (RMSE, MAE, $R^2$) |
| `GET` | `/health` | Public | Backend health check endpoint |

---

## 7. Running the Application with Docker

The entire stack (PostgreSQL, FastAPI Backend, and React/Nginx Frontend) can be built and launched with a single Docker Compose command—no local Python, Node.js, or PostgreSQL installation is required.

### Prerequisites
* [Git](https://git-scm.com/)
* [Docker Desktop](https://www.docker.com/products/docker-desktop/) (running)

### Step-by-Step Setup

1. **Clone the repository:**
   ```bash
   git clone <REPOSITORY_URL>
   cd DigitalTwin_Project_DE_IK
   ```

2. **Create the backend environment file:**
   Copy the provided template `backend/.env.example` to `backend/.env`:
   ```bash
   # Linux / macOS
   cp backend/.env.example backend/.env

   # Windows (PowerShell)
   Copy-Item backend\.env.example backend\.env
   ```
   Open `backend/.env` and set your `SECRET_KEY` (any strong random string) and optionally your `OPENAQ_API_KEY`:
   ```env
   DATABASE_URL=postgresql://dt_user:dt_password@localhost:5432/digital_twin
   SECRET_KEY=replace-with-a-strong-random-secret-key
   ACCESS_TOKEN_EXPIRE_MINUTES=1440
   OPENAQ_API_KEY=
   ```
   *(Note: `docker-compose.yml` automatically overrides `DATABASE_URL` inside the container to connect to the `postgres` service.)*

3. **Build and start all containers:**
   ```bash
   docker compose up --build -d
   ```
   *(The first build takes approximately 1–2 minutes to download base images, install dependencies, and compile the React frontend.)*

4. **Verify that all services are running:**
   ```bash
   docker compose ps
   ```
   All three containers (`digital_twin_db`, `digital_twin_backend`, and `digital_twin_frontend`) should show status `Up` (with `digital_twin_db` marked as `healthy`).

5. **Access the application:**
   * **Web Application (Frontend):** [http://localhost:5173](http://localhost:5173)
   * **Interactive API Documentation (Swagger UI):** [http://localhost:8000/docs](http://localhost:8000/docs)
   * **Health Check:** [http://localhost:8000/health](http://localhost:8000/health)

6. **First-Time Login:**
   A fresh Docker deployment starts with an empty PostgreSQL database. Click **Register** on the login page (`http://localhost:5173`) to create your first account (choose either **Resident** or **Researcher** to explore the respective features).

### Useful Docker Commands

| Action | Command |
| :--- | :--- |
| **Start existing containers** (fast, no rebuild) | `docker compose up -d` |
| **Rebuild after code changes** | `docker compose up --build -d` |
| **View live container logs** | `docker compose logs -f` |
| **View backend logs only** | `docker compose logs -f backend` |
| **Stop all containers** (keeps database data) | `docker compose down` |
| **Stop and reset database volume** (clean wipe) | `docker compose down -v` |