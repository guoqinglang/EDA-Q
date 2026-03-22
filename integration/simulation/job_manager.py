# -*- coding: utf-8 -*-
"""
Simulation Job Manager
=======================
Asynchronous simulation job queue with status tracking.
"""

import uuid
import time
import logging
from concurrent.futures import ThreadPoolExecutor, Future
from dataclasses import dataclass, field
from enum import Enum, auto
from typing import Dict, Any, List, Optional, Callable

from integration.simulation.config import SimulationConfig, SimulationType
from integration.simulation.engine import ANSYSSimulationEngine

logger = logging.getLogger(__name__)


class JobStatus(Enum):
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


@dataclass
class SimulationJob:
    """Represents one simulation task."""
    job_id: str = field(default_factory=lambda: uuid.uuid4().hex[:10])
    config: SimulationConfig = field(default_factory=SimulationConfig)
    status: JobStatus = JobStatus.PENDING
    progress: float = 0.0          # 0..1
    result: Dict[str, Any] = field(default_factory=dict)
    error: str = ""
    created_at: float = field(default_factory=time.time)
    started_at: float = 0.0
    finished_at: float = 0.0


class SimulationService:
    """
    Manages a pool of simulation jobs.

    Provides:
        - submit_simulation(config) → job_id
        - get_job_status(job_id) → SimulationJob
        - cancel_job(job_id)
        - list_jobs() → [SimulationJob]
    """

    def __init__(self, max_workers: int = 2):
        self._engine = ANSYSSimulationEngine()
        self._pool = ThreadPoolExecutor(max_workers=max_workers, thread_name_prefix="sim")
        self._jobs: Dict[str, SimulationJob] = {}
        self._futures: Dict[str, Future] = {}
        self._on_complete: Optional[Callable] = None

    def set_on_complete(self, callback: Callable):
        """Set a callback(SimulationJob) invoked when a job finishes."""
        self._on_complete = callback

    # ── submit ───────────────────────────────────────────────

    def submit_simulation(self, config: SimulationConfig,
                          gds_path: str = "") -> str:
        job = SimulationJob(config=config)
        self._jobs[job.job_id] = job

        future = self._pool.submit(self._run_job, job, gds_path)
        self._futures[job.job_id] = future
        future.add_done_callback(lambda f, jid=job.job_id: self._on_future_done(jid, f))

        logger.info("Submitted simulation job %s (%s)", job.job_id, config.sim_type.value)
        return job.job_id

    # ── query ────────────────────────────────────────────────

    def get_job_status(self, job_id: str) -> Optional[SimulationJob]:
        return self._jobs.get(job_id)

    def list_jobs(self) -> List[SimulationJob]:
        return sorted(self._jobs.values(), key=lambda j: j.created_at, reverse=True)

    # ── cancel ───────────────────────────────────────────────

    def cancel_job(self, job_id: str) -> bool:
        future = self._futures.get(job_id)
        if future and not future.done():
            future.cancel()
            job = self._jobs.get(job_id)
            if job:
                job.status = JobStatus.CANCELLED
            return True
        return False

    # ── internal ─────────────────────────────────────────────

    def _run_job(self, job: SimulationJob, gds_path: str):
        """Executed in a worker thread."""
        job.status = JobStatus.RUNNING
        job.started_at = time.time()
        job.progress = 0.1

        try:
            cfg = job.config
            # Build model
            self._engine.build_model(gds_path, cfg)
            job.progress = 0.3

            # Setup analysis
            if cfg.sim_type == SimulationType.EIGENMODE:
                self._engine.setup_eigenmode_analysis(cfg)
            elif cfg.sim_type == SimulationType.DRIVEN_MODAL:
                self._engine.setup_driven_modal_analysis(cfg)
            job.progress = 0.5

            # Run
            result = self._engine.run_simulation(cfg)
            job.progress = 1.0
            job.result = result
            job.status = JobStatus.COMPLETED

        except Exception as exc:
            job.status = JobStatus.FAILED
            job.error = str(exc)
            logger.error("Job %s failed: %s", job.job_id, exc)

        job.finished_at = time.time()

    def _on_future_done(self, job_id: str, future: Future):
        job = self._jobs.get(job_id)
        if job and job.status == JobStatus.RUNNING:
            # Handle unexpected cancellation
            if future.cancelled():
                job.status = JobStatus.CANCELLED
            elif future.exception():
                job.status = JobStatus.FAILED
                job.error = str(future.exception())
        if self._on_complete and job:
            try:
                self._on_complete(job)
            except Exception:
                pass

    def shutdown(self):
        self._pool.shutdown(wait=False)
        self._engine.disconnect()
