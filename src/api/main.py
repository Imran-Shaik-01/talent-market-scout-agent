"""The web API. Run with: uvicorn src.api.main:app --reload --port 8000."""
import json
import os

from dotenv import load_dotenv
from fastapi import FastAPI, Query, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, PlainTextResponse, Response

from src.api.runs import DEFAULT_MAX_CONCURRENT, ApiError, Run, RunManager
from src.api.schemas import ResumeRequest, StartRequest
from src.scout import llm

load_dotenv()

DEFAULT_ORIGINS = "http://localhost:5173,http://127.0.0.1:5173"


def allowed_origins() -> list[str]:
    """Read allowed frontend origins from .env as a comma-separated list."""
    raw = os.getenv("ALLOWED_ORIGINS", DEFAULT_ORIGINS)
    return [origin.strip().rstrip("/") for origin in raw.split(",") if origin.strip()]


def _finished(run: Run) -> dict:
    if run.status != "done" or not run.result:
        raise ApiError(409, "The brief is not ready yet.")
    return run.result


def create_app(max_concurrent_runs: int = DEFAULT_MAX_CONCURRENT) -> FastAPI:
    app = FastAPI(title="Talent Market Scout API", version="0.6.0")
    manager = RunManager(max_concurrent=max_concurrent_runs)
    app.state.manager = manager

    app.add_middleware(
        CORSMiddleware,
        allow_origins=allowed_origins(),
        allow_methods=["GET", "POST"],
        allow_headers=["Content-Type"],
    )

    @app.exception_handler(ApiError)
    async def api_error_handler(request: Request, error: ApiError):
        return JSONResponse({"detail": error.message}, status_code=error.status_code)

    @app.get("/")
    def root():
        return {"name": "Talent Market Scout API", "docs": "/docs", "health": "/api/health"}

    @app.get("/api/health")
    def health():
        return {
            "status": "ok",
            "llm_configured": bool(os.getenv("GOOGLE_API_KEY")),
            "jobs_api_configured": bool(
                os.getenv("ADZUNA_APP_ID") and os.getenv("ADZUNA_APP_KEY")
            ),
            "llm_paused": llm.is_paused(),
        }

    @app.post("/api/runs", status_code=201)
    def start_run(body: StartRequest):
        return manager.start(body.model_dump()).view()

    @app.get("/api/runs/{run_id}")
    def get_run(run_id: str, after: int = Query(default=0, ge=0)):
        return manager.get(run_id).view(after)

    @app.post("/api/runs/{run_id}/resume")
    def resume_run(run_id: str, body: ResumeRequest):
        return manager.resume(run_id, body.answers, body.plan_edits).view()

    @app.get("/api/runs/{run_id}/brief.json")
    def download_json(run_id: str):
        result = _finished(manager.get(run_id))
        return Response(
            json.dumps(result["brief"], indent=2, default=str),
            media_type="application/json",
            headers={"Content-Disposition": 'attachment; filename="talent-market-brief.json"'},
        )

    @app.get("/api/runs/{run_id}/brief.md")
    def download_markdown(run_id: str):
        result = _finished(manager.get(run_id))
        return PlainTextResponse(
            result["brief_markdown"],
            media_type="text/markdown",
            headers={"Content-Disposition": 'attachment; filename="talent-market-brief.md"'},
        )

    return app


app = create_app()
