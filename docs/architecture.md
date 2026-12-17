# Architecture
```mermaid
flowchart TD
 A[Telemetry CSV/API] --> B[Validation and SQLite event store]
 A -. optional .-> S[PySpark / Databricks batch]
 C[Synthetic dataset generator] --> D[Surrogate CV and calibration]
 C --> E[SARIMAX / HMM / maintenance research]
 D --> F[Validation gate and signed artifact registry]
 F --> G[Admin promotion or rollback]
 G --> H[Synthetic inference API]
 B --> I[Dashboard and monitoring]
 E --> I
 H --> I
 J[Hazard and requirements records] --> K[Independent reviewer role]
 K --> I
 L[Release metrics] --> I
 M[NetworkX spatial topology] --> N[Read-only analysis API]
 I -. optional .-> O[MCP dashboard tool]
 F -. optional .-> P[MLflow export]
```
Safety workspace is independent of predictions. No equipment control or release authorization. Shared AISX Core integration remains planned. All mutation APIs append audit records except failures; read endpoints do not audit.
