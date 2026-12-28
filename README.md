# NetPredict

NetPredict is a network congestion detection prototype built around simulated PLCauses-NS3 telemetry. The dashboard defaults to classifying congestion on the current telemetry row. It also retains experimental row-offset models, but those are not seconds-ahead forecasts: the source has repeated minute-level timestamps, so row offsets do not represent elapsed seconds. The app is observe-only and does not change network traffic.

## Requirements

- Python 3.10 or newer (Python 3.13 is used by the checked-in model artifacts)
- Node.js 20 or newer
- Docker Desktop with Docker Compose (optional)

The checked-in training dataset, processed telemetry, evaluation reports, and model files are in `data/`, `reports/`, and `models/`.

## Run locally on Windows PowerShell

Open two terminals at the repository root.

### Backend

```powershell
py -3.13 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python -m uvicorn backend.main:app --reload --host 127.0.0.1 --port 8000
```

The API is at <http://localhost:8000>, its interactive docs are at <http://localhost:8000/docs>, and health status is at <http://localhost:8000/health>. SQLite is the default database (`netpredict.db`).

### Dashboard

```powershell
cd frontend
npm ci
npm run dev
```

Open the Vite URL printed in the terminal (normally <http://localhost:5173>). Vite proxies `/api` and `/ws` to the backend on port 8000. Start **Live Replay** in the dashboard to stream the bundled processed telemetry; this is a recorded simulation replay, not a live router collector.

## Rebuild the data and models

Run these commands from the repository root. Training dependencies include plotting, XGBoost, and Parquet support.

```powershell
python -m pip install -r requirements-training.txt
python src/phase1_profile.py
python src/phase2_prepare.py
python src/phase3_models.py
python src/export_confusion_matrices.py
python src/create_healthy_demo.py
```

Phase 3 produces experimental row-offset models. Train the current-state model used by the dashboard with:

```powershell
python src/train_current_model.py
python src/create_healthy_demo.py
```

The current classifier uses the highest validation threshold that maintains at least 0.90 recall. Its held-out results, threshold, and exact TN/FP/FN/TP counts are in `reports/current_model.md` and `reports/experiments/current_model.csv`. The row-offset model results in `reports/results.md` are experimental and are not valid seconds-ahead forecast metrics for this source data.

`data/samples/healthy_examples_current.csv` is a labeled, preprocessed healthy test sample for the dashboard's current-state model. In the dashboard, choose **Upload CSV**, leave **Current State** selected, and upload that file.

## Run with Docker Compose

From the repository root:

```powershell
docker compose up --build
```

Open <http://localhost:8080>. The same address serves the dashboard and proxies API, WebSocket, health, and API documentation routes. Stop the stack with `Ctrl+C`, then run `docker compose down`. The SQLite database is stored in a named Docker volume and remains between restarts.

## Evaluation note

Use `reports/current_model.md` for the model selected by default. `reports/results.md` records the legacy future-row experiments; repeated source timestamps make their row offsets unsuitable as seconds-ahead forecasts. These are simulated-data results, not evidence of production-network accuracy. The dashboard's `/models` endpoint reads the loaded model artifact metadata.

## GitHub and deployment

The GitHub Actions workflow builds the frontend and Docker Compose images on pushes and pull requests to `main` or `master`. GitHub Pages only hosts static files and cannot run this API or its WebSocket replay; use the included Docker Compose deployment on a Docker-capable host instead.

To publish this directory to a new GitHub repository:

```powershell
git init
git add .
git commit -m "Prepare NetPredict for deployment"
git branch -M main
git remote add origin https://github.com/<your-account>/<your-repository>.git
git push -u origin main
```

The `.gitignore` excludes virtual environments, frontend dependencies, local environment files, and SQLite databases. Review dataset provenance and licensing in `data/raw/SOURCE.md` before redistributing the dataset.

## Project layout

- `backend/` — FastAPI endpoints, inference, SQLite persistence, and replay
- `frontend/` — React and Vite dashboard
- `src/` — profiling, preprocessing, and training pipelines
- `models/` — current-state detector plus experimental row-offset models
- `data/` — source and processed telemetry used by replay/training
- `reports/` — dataset, evaluation, experiment tables, and plots

## Contributors

- [Kanishka](https://github.com/kanishka-1505)
