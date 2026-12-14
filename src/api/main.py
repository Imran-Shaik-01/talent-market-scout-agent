"""The web API. Run with: uvicorn src.api.main:app --reload --port 8000."""
import csv
import hmac
import io
import json
import os

from dotenv import load_dotenv
from fastapi import Depends, FastAPI, Header, Query, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, PlainTextResponse, Response

from src.api.runs import DEFAULT_MAX_CONCURRENT, ApiError, Run, RunManager
from src.api.schemas import ResumeRequest, StartRequest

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


def _require_api_token(x_api_token: str | None = Header(default=None)) -> None:
    expected = os.getenv("API_ACCESS_TOKEN")
    if expected and not hmac.compare_digest(x_api_token or "", expected):
        raise ApiError(401, "A valid API access token is required.")


def _csv_value(value) -> str:
    text = "" if value is None else str(value)
    if text.lstrip(" \t\r\n").startswith(("=", "+", "-", "@")):
        return "'" + text
    return text


def create_app(max_concurrent_runs: int = DEFAULT_MAX_CONCURRENT) -> FastAPI:
    production = os.getenv("ENVIRONMENT", "").lower() == "production"
    access_token = os.getenv("API_ACCESS_TOKEN", "")
    if production and len(access_token) < 32:
        raise RuntimeError("Production requires an API_ACCESS_TOKEN of at least 32 characters.")
    app = FastAPI(
        title="Talent Market Scout API",
        version="0.7.0",
        docs_url=None if production else "/docs",
        openapi_url=None if production else "/openapi.json",
    )
    manager = RunManager(max_concurrent=max_concurrent_runs)
    app.state.manager = manager

    app.add_middleware(
        CORSMiddleware,
        allow_origins=allowed_origins(),
        allow_methods=["GET", "POST"],
        allow_headers=["Content-Type", "X-API-Token"],
    )

    @app.exception_handler(ApiError)
    async def api_error_handler(request: Request, error: ApiError):
        return JSONResponse({"detail": error.message}, status_code=error.status_code)

    @app.get("/")
    def root():
        return {
            "name": "Talent Market Scout API",
            "docs": None if production else "/docs",
            "health": "/api/health",
        }

    @app.get("/api/health")
    def health():
        return {
            "status": "ok",
            "llm_configured": bool(os.getenv("GOOGLE_API_KEY")),
            "jobs_api_configured": bool(
                os.getenv("ADZUNA_APP_ID") and os.getenv("ADZUNA_APP_KEY")
            ),
        }

    @app.post("/api/runs", status_code=201)
    def start_run(body: StartRequest, _: None = Depends(_require_api_token)):
        return manager.start(body.model_dump()).view()

    @app.get("/api/runs/{run_id}")
    def get_run(
        run_id: str,
        after: int = Query(default=0, ge=0),
        _: None = Depends(_require_api_token),
    ):
        return manager.get(run_id).view(after)

    @app.post("/api/runs/{run_id}/resume")
    def resume_run(
        run_id: str,
        body: ResumeRequest,
        _: None = Depends(_require_api_token),
    ):
        edits = body.plan_edits.model_dump(exclude_none=True) if body.plan_edits else None
        return manager.resume(run_id, body.answers, edits).view()

    @app.get("/api/runs/{run_id}/brief.json")
    def download_json(run_id: str, _: None = Depends(_require_api_token)):
        result = _finished(manager.get(run_id))
        return Response(
            json.dumps(result["brief"], indent=2, default=str),
            media_type="application/json",
            headers={"Content-Disposition": 'attachment; filename="talent-market-brief.json"'},
        )

    @app.get("/api/runs/{run_id}/brief.md")
    def download_markdown(run_id: str, _: None = Depends(_require_api_token)):
        result = _finished(manager.get(run_id))
        return PlainTextResponse(
            result["brief_markdown"],
            media_type="text/markdown",
            headers={"Content-Disposition": 'attachment; filename="talent-market-brief.md"'},
        )

    @app.get("/api/runs/{run_id}/postings.csv")
    def download_postings(run_id: str, _: None = Depends(_require_api_token)):
        result = _finished(manager.get(run_id))
        output = io.StringIO(newline="")
        writer = csv.writer(output)
        writer.writerow([
            "id", "title", "company", "location", "salary_min", "salary_max",
            "currency", "salary_is_predicted", "created", "url",
        ])
        for posting in result.get("postings", []):
            writer.writerow([
                _csv_value(posting.get(field))
                for field in (
                    "id", "title", "company", "location", "salary_min", "salary_max",
                    "currency", "salary_is_predicted", "created", "url",
                )
            ])
        return Response(
            output.getvalue(),
            media_type="text/csv",
            headers={"Content-Disposition": 'attachment; filename="talent-market-postings.csv"'},
        )

    return app


app = create_app()
