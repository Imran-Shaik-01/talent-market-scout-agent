"""Run the LangGraph agent in background threads and keep an event log per run."""
import logging
import threading
import time
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any

from langgraph.checkpoint.memory import MemorySaver
from langgraph.types import Command

from src.scout.graph import build_graph

log = logging.getLogger("scout.api")

DEFAULT_MAX_CONCURRENT = 3
MAX_RUNS_KEPT = 100
RUN_TTL_SECONDS = 2 * 60 * 60

NODE_TITLES = {
    "intake": "Reading your request",
    "check_clarity": "Checking the request is clear",
    "ask_user": "Got your answers",
    "plan_search": "Planning the search",
    "review_plan": "Search plan reviewed",
    "fetch_postings": "Fetching job postings",
    "broaden": "Broadening the search",
    "prepare_analysis": "Preparing the analysis",
    "analyse_batch": "Analysing a batch of postings",
    "merge_analysis": "Merging pay, demand and skills",
    "write_brief": "Writing the market brief",
}


class ApiError(Exception):
    """An error with an HTTP status code, returned as a JSON response."""

    def __init__(self, status_code: int, message: str):
        super().__init__(message)
        self.status_code = status_code
        self.message = message


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


@dataclass
class Run:
    id: str
    request: dict
    created: float = field(default_factory=time.time)
    status: str = "running"
    events: list[dict] = field(default_factory=list)
    pause: dict | None = None
    result: dict | None = None
    error: str | None = None
    lock: threading.RLock = field(default_factory=threading.RLock)

    def add_event(
        self,
        kind: str,
        title: str,
        node: str | None = None,
        notes: list | None = None,
    ) -> None:
        with self.lock:
            self.events.append({
                "id": len(self.events) + 1,
                "type": kind,
                "node": node,
                "title": title,
                "notes": list(notes or []),
                "at": now_iso(),
            })

    def view(self, after: int = 0) -> dict:
        """Return the public run state and events newer than `after`."""
        with self.lock:
            return {
                "run_id": self.id,
                "status": self.status,
                "request": self.request,
                "events": [event for event in self.events if event["id"] > after],
                "last_event_id": len(self.events),
                "pause": self.pause,
                "result": self.result,
                "error": self.error,
            }


class RunManager:
    def __init__(self, max_concurrent: int = DEFAULT_MAX_CONCURRENT):
        self.checkpointer = MemorySaver()
        self.graph = build_graph(self.checkpointer)
        self.runs: dict[str, Run] = {}
        self.max_concurrent = max_concurrent
        self._lock = threading.Lock()

    def start(self, request: dict) -> Run:
        with self._lock:
            self._cleanup()
            running = sum(1 for run in self.runs.values() if run.status == "running")
            if running >= self.max_concurrent:
                raise ApiError(
                    429,
                    "Too many runs at the same time. Please wait a moment and try again.",
                )
            run = Run(id=uuid.uuid4().hex, request=request)
            self.runs[run.id] = run
        run.add_event("info", "Run started")
        self._launch(run, {
            "role": request.get("role", ""),
            "location": request.get("location", ""),
            "seniority": request.get("seniority"),
            "work_mode": request.get("work_mode"),
            "currency": request.get("currency"),
            "require_plan_approval": bool(request.get("require_plan_approval")),
        })
        return run

    def get(self, run_id: str) -> Run:
        with self._lock:
            run = self.runs.get(run_id)
        if run is None:
            raise ApiError(404, "Run not found. It may have expired.")
        return run

    def resume(
        self,
        run_id: str,
        answers: list[str] | None,
        plan_edits: dict | None,
    ) -> Run:
        run = self.get(run_id)
        with run.lock:
            if run.status != "waiting":
                raise ApiError(409, "This run is not waiting for input.")
            kind = (run.pause or {}).get("type")
            if kind == "clarify":
                if not answers:
                    raise ApiError(422, "Please send your answers.")
                value: Any = list(answers)
            elif kind == "approve_plan":
                value = plan_edits if plan_edits else "approve"
            else:
                raise ApiError(409, "Unknown pause type.")
            run.status = "running"
            run.pause = None
            run.add_event("info", "Resuming with your reply")
        self._launch(run, Command(resume=value))
        return run

    def _launch(self, run: Run, graph_input: Any) -> None:
        threading.Thread(
            target=self._drive,
            args=(run, graph_input),
            daemon=True,
        ).start()

    def _drive(self, run: Run, graph_input: Any) -> None:
        config = {"configurable": {"thread_id": run.id}}
        try:
            for chunk in self.graph.stream(graph_input, config, stream_mode="updates"):
                for node, update in chunk.items():
                    if node.startswith("__"):
                        continue
                    notes = update.get("run_notes", []) if isinstance(update, dict) else []
                    run.add_event(
                        "step",
                        NODE_TITLES.get(node, node),
                        node=node,
                        notes=notes,
                    )

            snapshot = self.graph.get_state(config)
            if snapshot.next:
                payload = snapshot.tasks[0].interrupts[0].value
                with run.lock:
                    run.add_event("pause", "Waiting for you")
                    run.pause = payload
                    run.status = "waiting"
                return

            values = snapshot.values
            if not values.get("brief"):
                raise RuntimeError("The graph finished without a brief")
            with run.lock:
                run.add_event("done", "Market brief ready")
                run.result = {
                    "brief": values["brief"],
                    "brief_markdown": values.get("brief_markdown", ""),
                    "analysis": values.get("analysis"),
                    "postings": values.get("postings", []),
                    "run_notes": values.get("run_notes", []),
                }
                run.status = "done"
        except Exception as error:
            log.exception("Run %s failed", run.id)
            with run.lock:
                run.add_event("error", "The run stopped unexpectedly")
                run.error = (
                    f"The run stopped unexpectedly ({type(error).__name__}). Please try again."
                )
                run.status = "error"

    def _cleanup(self) -> None:
        """Forget old finished runs. Called with self._lock held."""
        now = time.time()
        old = [
            run.id
            for run in self.runs.values()
            if run.status != "running" and now - run.created > RUN_TTL_SECONDS
        ]
        extra = len(self.runs) - len(old) - MAX_RUNS_KEPT
        if extra > 0:
            by_age = sorted(
                (
                    run for run in self.runs.values()
                    if run.status != "running" and run.id not in old
                ),
                key=lambda run: run.created,
            )
            old += [run.id for run in by_age[:extra]]
        for run_id in old:
            self.runs.pop(run_id, None)
            delete_thread = getattr(self.checkpointer, "delete_thread", None)
            if delete_thread is not None:
                delete_thread(run_id)
