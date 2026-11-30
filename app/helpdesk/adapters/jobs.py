import json
import logging
import threading
import uuid
from concurrent.futures import ThreadPoolExecutor

from ..ports import JobRunner, JobWork, ModelUnavailableError
from ..schemas import Job

logger = logging.getLogger(__name__)


class InMemoryJobRunner(JobRunner):
    """Runs jobs in a local thread pool and keeps their state in memory.

    State does not survive an application restart (out of the challenge scope, see ADR 0007).
    """

    def __init__(self, max_workers: int):
        self._executor = ThreadPoolExecutor(max_workers=max_workers, thread_name_prefix="job")
        self._jobs: dict[str, Job] = {}
        self._lock = threading.Lock()

    def submit(self, work: JobWork) -> Job:
        job = Job(id=uuid.uuid4().hex[:12], state="pending")
        with self._lock:
            self._jobs[job.id] = job
        self._executor.submit(self._run, job.id, work)
        return job.model_copy()

    def get(self, job_id: str) -> Job | None:
        with self._lock:
            job = self._jobs.get(job_id)
            return job.model_copy() if job else None

    def _run(self, job_id: str, work: JobWork) -> None:
        self._update(job_id, state="running")
        try:
            result = work(lambda done, total: self._update(job_id, progress=f"{done}/{total}"))
        except ModelUnavailableError as error:
            self._fail(job_id, f"Nenhum modelo disponível para concluir a tarefa ({error})")
        except Exception as error:
            logger.exception(json.dumps({"event": "job_crashed", "job_id": job_id}))
            self._fail(job_id, f"Erro interno ao processar a tarefa ({type(error).__name__})")
        else:
            self._update(job_id, state="done", result=result)
            logger.info(json.dumps({"event": "job_done", "job_id": job_id}))

    def _fail(self, job_id: str, reason: str) -> None:
        self._update(job_id, state="failed", reason=reason)
        logger.warning(json.dumps({"event": "job_failed", "job_id": job_id, "reason": reason}))

    def _update(self, job_id: str, **changes) -> None:
        with self._lock:
            self._jobs[job_id] = self._jobs[job_id].model_copy(update=changes)
