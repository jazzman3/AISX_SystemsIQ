# AISX SystemsIQ v1.0.0
Enterprise Scientific Machine Learning, Systems Reliability & Safety Intelligence Platform

Production-oriented single-organization reference application. **Not a safety-certified controller, physical simulation replacement, or deployment authorization.** All trained models use generated data; predictions accept only synthetic normalized inputs. No equipment commands or automatic safety decisions.

SystemsIQ would help AISX establish technical capabilities applicable to aerospace, manufacturing, energy, engineering consulting, industrial automation and infrastructure reliability.

It would also address several gaps identified in this particular job description, although portfolio development would not substitute for professional safety-critical engineering experience.

## Quick start (Windows PowerShell, Python 3.13)
```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements-dev.txt
python -m pytest -q
python scripts/init_env.py
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --env-file .env --no-access-log
```
In a second activated terminal run `python scripts/demo.py` against a fresh demo database. Open http://127.0.0.1:8000 and enter SYSTEMSIQ_VIEWER_TOKEN from .env. Swagger: /docs; health: /health; database check: /ready. Keep credentials private. Demo reruns create additional model and review records; event IDs are idempotent.

## Architecture and implemented scope
See docs/architecture.md, docs/synthetic-benchmark.json, docs/test-results.txt and the PDF manual. Five surrogate models train and compare via 3-fold CV; model selection uses training CV, promotion gate uses validation R² >= 0.8, test remains descriptive. Split 70% training, 15% calibration/validation, 15% held-out. Approximate 90% split-conformal intervals use calibration residuals. Fixed-parameter Gaussian HMM uses Viterbi decoding, not learned transitions. ARIMA/SARIMA/SARIMAX and seasonal naive evaluated on 24 chronological holdout periods. Maintenance classifier and Isolation Forest evaluated on synthetic data; only surrogate winner persisted for serving. Graph analysis provides connectivity, articulation points and great-circle edge distances, not learned geospatial prediction. No physical simulator speedup, actual downtime or cost reduction measured.

## API
Bearer token required except home, health, ready and OpenAPI docs. POST /api/events: {events:[{event_id,asset,timestamp,temperature,vibration,pressure}]}; max 1000 events. POST /api/train: {seed:42}; synchronous bounded synthetic training. POST /api/models/{id}/promote (admin), including rollback to prior passing version. POST /api/predict: {features:[0.4,0.5,0.6]} (synthetic normalized coordinates). POST /api/hazards: {requirement,hazard,severity,evidence}; POST /api/hazards/{id}/review: {status:"needs_work",rationale} (reviewer only). POST /api/releases: {version,pre_release_defects,escaped_defects,tests_passed,tests_total}. POST /api/topology: {nodes:[{id,lat,lon}],edges:[[id,id]]}. GET /api/dashboard and /api/audit/verify (admin only for audit).

Admin: ingest, train, promote, predict, hazards, releases, dashboard, topology, audit. Engineer: same except promotion/audit. Reviewer: hazard review and read access. Viewer: dashboard/topology only. Roles are static shared credentials, not named identities. Dashboard includes hazard details; use synthetic/non-sensitive records only. Single organization, no tenant separation. Do not expose directly to internet.

## Deployment and integrations
`docker compose up --build` after generating .env; bind localhost, persistent volume. Docker runtime not verified. `pip install -r requirements-integrations.txt` optionally (separate environment recommended); `spark-submit scripts/spark_pipeline.py input.csv output.parquet` or use Databricks Python job with authorized input/output paths and same arguments. Spark schema mirrors telemetry fields. Invalid rows and conflicting IDs are excluded; production quarantine and reconciliation still needed. Repartition by asset, cache and aggregate; actual cluster cost not benchmarked. `python scripts/export_mlflow.py docs/synthetic-benchmark.json` exports metrics to configured MLflow tracking. `python -m app.mcp_gateway` exposes a read-only dashboard via stdio; set viewer token in environment. Optional integrations not runtime tested.

## Operations
Backup: `python scripts/backup.py data/systemsiq.db backups/demo.db` (create backups directory first); keep database and artifact key securely together. Restore offline to a new path and verify audit; key loss prevents model loading. Never load untrusted pickles; HMAC is verified before deserialization. Key compromise requires incident response and retraining. Audit chain detects edits but not truncation or complete malicious recomputation; anchor externally. Rotate credentials via secret manager and restart; do not reuse tokens between roles. Training is synchronous, process-local lock; deploy one worker. SQLite writes serialize; use managed PostgreSQL, queue, named identity, TLS, rate limits, encrypted storage, external audit and independent testing before production. No actual drift threshold alert or automated safety actuation. Mean temperature shift compares ingestion-order halves, not a calibrated drift statistic.

## Validation
27 local tests passed. Live HTTP synthetic demo produced 120 events, 3 assets, 1 prediction and audit verification. Dashboard HTML included; browser visual verification not performed. Databricks/Spark/MLflow/MCP, cloud, container, large load and safety certification remain unverified. See manual for detailed acceptance checklist.
