# Andaaz Se — Future React + FastAPI Migration Blueprint

> **Status:** Planning blueprint only. The migration has **NOT** started yet — the Streamlit app remains the active frontend.

Because all business logic, schemas, video/audio processors, and AWS service wrappers already live outside `ui/`, migrating to **React (Vite/TypeScript) + FastAPI** requires **zero rewrites** of `config/`, `models/`, `processing/`, `services/`, `agents/`, or `utils/`.

---

## 1. Service-to-API Mapping

Every existing Python service maps cleanly to a stateless FastAPI endpoint returning existing Pydantic schemas from [models/schemas.py](models/schemas.py):

| Planned FastAPI Endpoint | HTTP | Existing Python Module / Method | Request / Response Model |
|---|---|---|---|
| `/api/health` | `GET` | `services.aws_session.inspect_local_aws_config()` | `AWSConnectionReport` |
| `/api/aws/verify` | `POST` | `verify_sts_identity()`, `S3Service.check_bucket_access()`, `BedrockService.check_model_availability()` | JSON status object (read-only) |
| `/api/recipes/analyze` | `POST` | `LocalPipelineOrchestrator.run()` or `AWSPipelineOrchestrator.run()` | `multipart/form-data` video + options → `LocalPipelineResult` / `AWSPipelineResult` (or job ID) |
| `/api/jobs/{job_id}` | `GET` | Future background worker / `AnalysisJob` store | `AnalysisJob` (`QUEUED`, `RUNNING`, `COMPLETED`, `FAILED`) |
| `/api/recipes` | `GET` | `CookbookStorageService.list_recipes()` | `List[StructuredRecipe]` (add `?q=`, `?lang=`, `?only_andaaz=`) |
| `/api/recipes/{recipe_id}` | `GET` | `CookbookStorageService.get_recipe(id)` | `StructuredRecipe` |
| `/api/recipes/{recipe_id}` | `PUT` | `CookbookStorageService.save_recipe(recipe)` | `StructuredRecipe` |
| `/api/recipes/{recipe_id}` | `DELETE` | `CookbookStorageService.delete_recipe(id)` | `{"deleted": bool}` |
| `/api/recipes/{recipe_id}/export/pdf` | `GET` | `utils.pdf_export.generate_recipe_pdf_bytes()` | `application/pdf` stream |
| `/api/recipes/{recipe_id}/export/json` | `GET` | `recipe.model_dump(mode="json")` | `application/json` attachment |
| `/api/cache/stats` & `/api/cache` | `GET`/`DELETE` | `LocalCacheService.stats()` / `clear()` | `{"entries": int, "size_kb": float}` |
| `/api/demo/seed` | `POST` | `_seed_demo_recipes()` (move to `services/` helper) | `{"created": int}` |

---

## 2. Recommended Target Folder Layout (When Migration Starts)

```text
andaaz-se/
├── backend/
│   ├── main.py              # FastAPI app, CORS, lifespan
│   ├── routers/
│   │   ├── analyze.py       # Upload & background analysis jobs
│   │   ├── recipes.py       # CRUD + PDF/JSON export
│   │   └── system.py        # Health, AWS verify, cache management
│   └── dependencies.py      # Shared Settings, S3/Bedrock/Storage injectors
├── frontend/
│   ├── src/
│   │   ├── pages/           # Home, UploadAnalyze, RecipeView, MyCookbook, SystemStatus
│   │   ├── components/      # StepComparisonCard, TransparencyBadge, ApproximateHighlight
│   │   └── api/client.ts    # Typed fetch client generated from FastAPI OpenAPI JSON
│   └── package.json
├── config/                  # Reused unchanged
├── models/                  # Reused unchanged (shared OpenAPI schema source!)
├── processing/              # Reused unchanged
├── services/                # Reused unchanged
├── agents/                  # Reused unchanged
└── utils/                   # Reused unchanged
```

---

## 3. Clean Separation Rules Already Satisfied (and Minor Future Prep)

- **Already clean:** `VideoProcessor`, `LocalMockAudioProcessor`, `S3Service`, `TranscribeService`, `BedrockService`, `AndaazAgentOrchestrator`, `CookbookStorageService`, `LocalCacheService`, and `generate_recipe_pdf_bytes()` have **zero `streamlit` imports**.
- **Move later during migration:**
  - Replace Streamlit `progress_callback` polling with FastAPI `BackgroundTasks` (or Celery/SQS if scaling) writing `AnalysisJob` status to SQLite/JSON/DynamoDB so long Transcribe jobs never block HTTP requests.
  - Serve extracted keyframe JPEGs via a signed S3 URL or authenticated FastAPI static route instead of local absolute file paths (`image_path`).
  - Move `_seed_demo_recipes()` out of `ui/pages/home.py` into `services/mock_recipe_pipeline.py` so both Streamlit and FastAPI reuse it.
  - Add `assets/fonts/NotoSansDevanagari-Regular.ttf` (SIL OFL) for consistent cross-platform Devanagari PDF rendering in Linux/Docker deployments.
  - Expose Pydantic OpenAPI schema from FastAPI to auto-generate TypeScript interfaces in React (`openapi-typescript`).
