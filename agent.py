"""Contract-Net-Protocol (CNP) – Manager und Contractor-Agenten.

Architektur:
1. Manager sendet einen *Call-for-Proposals* (CFP) an alle Agenten.
2. Jeder Agent bewertet die Aufgabe und gibt ein *Bid* ab
   (Score = Rollenpassung + freie Kapazitaet + Geschwindigkeit).
3. Manager waehlt das beste Bid und erteilt den *Award*.
4. Der Gewinner fuehrt die Aufgabe aus und meldet das Ergebnis.
5. Die anderen erhalten eine *Reject*-Nachricht.

Alle Schritte erzeugen Nachrichten -> hoehere Nachrichtenanzahl als
hierarchisch, aber dezentrale Entscheidungsfindung.
"""

from __future__ import annotations

import logging
import random
import threading
import time
from dataclasses import dataclass
from typing import Dict, List, Optional

from concurrent.futures import Future, ThreadPoolExecutor

from models import (
    AgentMetrics,
    DependencyStatus,
    SystemMetrics,
    Task,
    TaskStatus,
)

logger = logging.getLogger(__name__)

_POLL_INTERVAL = 0.05


# ============================================================
# Bid-Datenklasse
# ============================================================

@dataclass
class Bid:
    agent_id: str
    score: float          # hoeher = besser
    can_execute: bool


# ============================================================
# CNP-Agent (Contractor)
# ============================================================

class ContractorAgent:
    """Ein Agent, der auf CFPs antwortet und Aufgaben ausfuehrt."""

    def __init__(
        self,
        agent_id: str,
        role: str = "worker",
        capacity: float = 1.0,
        failure_rate: float = 0.0,
        processing_speed: float = 1.0,
    ) -> None:
        self.agent_id = agent_id
        self.role = role
        self.capacity = capacity
        self.current_load: float = 0.0
        self.failure_rate = failure_rate
        self.processing_speed = processing_speed
        self.metrics = AgentMetrics()
        self._lock = threading.Lock()

    def __repr__(self) -> str:
        return (
            f"ContractorAgent({self.agent_id!r}, role={self.role!r}, "
            f"load={self.current_load:.2f}/{self.capacity:.2f})"
        )

    def can_accept_task(self, task: Task) -> bool:
        with self._lock:
            return (self.current_load + task.capacity_cost) <= self.capacity

    def submit_bid(self, task: Task) -> Bid:
        """Bewertet die Aufgabe und gibt ein Bid ab (CFP-Antwort).

        Score-Berechnung:
        - Rollenpassung: +2.0 bei Match
        - Freie Kapazitaet: anteilig 0-1
        - Geschwindigkeit: normalisiert
        """
        self.metrics.messages_received += 1  # CFP empfangen
        self.metrics.messages_sent += 1      # Bid senden

        can_exec = self.can_accept_task(task)
        if not can_exec:
            return Bid(agent_id=self.agent_id, score=-1.0, can_execute=False)

        score = 0.0
        # Rollenbonus
        if task.required_role and self.role == task.required_role:
            score += 2.0
        elif task.required_role and self.role != task.required_role:
            score -= 5.0  # Starke Strafe bei Rollen-Mismatch

        # Freie Kapazitaet (mehr frei = besser)
        with self._lock:
            free = (self.capacity - self.current_load) / self.capacity if self.capacity > 0 else 0
        score += free

        # Geschwindigkeit
        score += self.processing_speed * 0.5

        return Bid(agent_id=self.agent_id, score=score, can_execute=True)

    def execute_task(self, task: Task) -> Task:
        """Fuehrt die Aufgabe nach Award aus."""
        with self._lock:
            self.current_load += task.capacity_cost

        task.status = TaskStatus.IN_PROGRESS
        task.assigned_to = self.agent_id
        self.metrics.messages_received += 1  # Award empfangen

        try:
            proc_time = task.complexity / self.processing_speed
            proc_time *= random.uniform(0.8, 1.2)
            time.sleep(proc_time)

            if random.random() < self.failure_rate:
                raise RuntimeError(
                    f"Agent {self.agent_id} failed on task {task.task_id}"
                )

            task.status = TaskStatus.COMPLETED
            task.result = f"Result from {self.agent_id} (CNP) for {task.name}"
            task.completed_at = time.time()
            self.metrics.tasks_completed += 1
            self.metrics.total_processing_time += proc_time

        except Exception as exc:
            task.status = TaskStatus.FAILED
            task.result = str(exc)
            task.completed_at = time.time()
            self.metrics.tasks_failed += 1
            logger.warning("Task %s failed: %s", task.task_id, exc)

        finally:
            with self._lock:
                self.current_load -= task.capacity_cost
            self.metrics.messages_sent += 1  # Ergebnis zurueck

        return task

    def receive_reject(self) -> None:
        """Erhaelt eine Reject-Nachricht (kein Award)."""
        self.metrics.messages_received += 1


# ============================================================
# CNP-Manager (zentral, aber Entscheidung per Bidding)
# ============================================================

class CNPManager:
    """Verwaltet den Contract-Net-Protocol-Ablauf.

    Fuer jede Aufgabe:
    1. CFP an alle Agenten senden
    2. Bids sammeln
    3. Bestes Bid auswaehlen -> Award
    4. Restliche Agenten -> Reject
    5. Ergebnis entgegennehmen
    """

    def __init__(
        self,
        agents: List[ContractorAgent],
        max_workers: int = 8,
    ) -> None:
        self.agents = agents
        self.completed_tasks: Dict[str, Task] = {}
        self.system_metrics = SystemMetrics()
        self._executor = ThreadPoolExecutor(max_workers=max_workers)
        self._lock = threading.Lock()

    def _check_dependencies(self, task: Task) -> DependencyStatus:
        for dep_id in task.dependencies:
            if dep_id not in self.completed_tasks:
                return DependencyStatus.WAITING
            if self.completed_tasks[dep_id].status == TaskStatus.FAILED:
                return DependencyStatus.FAILED
        return DependencyStatus.MET

    def _run_cfp(self, task: Task) -> Optional[ContractorAgent]:
        """Fuehrt einen Call-for-Proposals durch und gibt den Gewinner zurueck."""
        bids: List[Bid] = []
        for agent in self.agents:
            bid = agent.submit_bid(task)
            bids.append(bid)

        # Nur ausfuehrbare Bids mit positivem Score
        valid_bids = [b for b in bids if b.can_execute and b.score > 0]
        if not valid_bids:
            return None

        best = max(valid_bids, key=lambda b: b.score)

        # Reject an alle Nicht-Gewinner senden (inkl. Agenten mit invalidem Bid)
        winner_id = best.agent_id
        for bid in bids:
            if bid.agent_id != winner_id:
                agent = next(a for a in self.agents if a.agent_id == bid.agent_id)
                agent.receive_reject()

        return next(a for a in self.agents if a.agent_id == winner_id)

    def _process_task(self, task: Task) -> Task:
        """Kompletter CNP-Ablauf fuer eine Aufgabe."""

        # 1. Abhaengigkeiten abwarten
        wait_start = time.time()
        while True:
            dep = self._check_dependencies(task)
            if dep is DependencyStatus.MET:
                break
            if dep is DependencyStatus.FAILED:
                task.status = TaskStatus.FAILED
                task.result = f"Dependency failed for {task.name}"
                task.completed_at = time.time()
                with self._lock:
                    self.completed_tasks[task.task_id] = task
                    self.system_metrics.tasks_failed += 1
                logger.warning("Task '%s' skipped: dependency failed", task.name)
                return task
            time.sleep(_POLL_INTERVAL)
            with self._lock:
                self.system_metrics.bottleneck_events += 1
        wait_time = time.time() - wait_start

        # 2. CFP + Bidding (Retry falls kein Agent frei)
        winner: Optional[ContractorAgent] = None
        cfp_start = time.time()
        while winner is None:
            winner = self._run_cfp(task)
            if winner is None:
                time.sleep(_POLL_INTERVAL)
                with self._lock:
                    self.system_metrics.bottleneck_events += 1
        cfp_time = time.time() - cfp_start

        with self._lock:
            self.system_metrics.delegation_overhead += wait_time + cfp_time

        logger.info(
            "Manager -> Award '%s' fuer '%s' (wait=%.3fs, cfp=%.3fs)",
            winner.agent_id,
            task.name,
            wait_time,
            cfp_time,
        )

        # 3. Gewinner fuehrt aus
        result_task = winner.execute_task(task)

        with self._lock:
            self.completed_tasks[task.task_id] = result_task
            if result_task.status == TaskStatus.COMPLETED:
                self.system_metrics.tasks_completed += 1
            else:
                self.system_metrics.tasks_failed += 1

        return result_task

    def execute(self, tasks: List[Task]) -> SystemMetrics:
        """Fuehrt alle Aufgaben per CNP aus."""
        self.system_metrics = SystemMetrics(
            total_tasks=len(tasks),
            start_time=time.time(),
        )
        self.completed_tasks = {}

        logger.info(
            "\n%s\nCONTRACT-NET-PROTOCOL – Starte %d Aufgaben\n%s",
            "=" * 60,
            len(tasks),
            "=" * 60,
        )

        futures: Dict[str, Future] = {}
        for task in tasks:
            futures[task.task_id] = self._executor.submit(self._process_task, task)

        for task_id, future in futures.items():
            try:
                result = future.result(timeout=120)
                logger.info(
                    "  Task '%s' done (%s)", result.name, result.status.value
                )
            except Exception as exc:
                logger.error("  Task %s exception: %s", task_id, exc)
                self.system_metrics.tasks_failed += 1

        self.system_metrics.end_time = time.time()
        self.system_metrics.total_latency = (
            self.system_metrics.end_time - self.system_metrics.start_time
        )
        self._collect_agent_metrics()
        return self.system_metrics

    def _collect_agent_metrics(self) -> None:
        total_msgs = sum(
            a.metrics.messages_sent + a.metrics.messages_received
            for a in self.agents
        )
        self.system_metrics.total_messages = total_msgs

        for agent in self.agents:
            busy_ratio = (
                agent.metrics.total_processing_time / self.system_metrics.total_latency
                if self.system_metrics.total_latency > 0
                else 0.0
            )
            self.system_metrics.agent_utilization[agent.agent_id] = min(
                busy_ratio, 1.0
            )

        self.system_metrics.max_concurrent_agents = len(self.agents)
