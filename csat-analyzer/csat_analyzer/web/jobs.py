import threading
import traceback
import uuid
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from pathlib import Path
from typing import Callable


class JobState(str, Enum):
    QUEUED = "queued"
    PARSING = "parsing"
    BUILDING_TIMELINE = "building_timeline"
    QUERYING_MODEL = "querying_model"
    RENDERING_PDF = "rendering_pdf"
    DONE = "done"
    FAILED = "failed"


@dataclass
class Job:
    id: str
    state: JobState = JobState.QUEUED
    message: str = "Job queued"
    pdf_path: Path | None = None
    error: str | None = None
    case_number: str | None = None
    created_at: datetime = field(default_factory=datetime.now)
    finished_at: datetime | None = None


class JobRegistry:
    def __init__(self) -> None:
        self._jobs: dict[str, Job] = {}
        self._lock = threading.Lock()

    def create(self) -> Job:
        with self._lock:
            job = Job(id=uuid.uuid4().hex[:12])
            self._jobs[job.id] = job
            return job

    def get(self, job_id: str) -> Job | None:
        with self._lock:
            return self._jobs.get(job_id)

    def update(self, job_id: str, **fields: object) -> None:
        with self._lock:
            job = self._jobs.get(job_id)
            if not job:
                return
            for k, v in fields.items():
                setattr(job, k, v)

    def run_async(self, job_id: str, target: Callable[[], None]) -> None:
        def runner() -> None:
            try:
                target()
            except Exception as exc:
                self.update(
                    job_id,
                    state=JobState.FAILED,
                    error=f"{exc}\n\n{traceback.format_exc()}",
                    finished_at=datetime.now(),
                )

        thread = threading.Thread(target=runner, daemon=True)
        thread.start()
