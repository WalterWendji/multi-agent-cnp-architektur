"""Datenmodelle (gemeinsam fuer alle Designmuster)."""

from __future__ import annotations

import time
import uuid
from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Dict, List, Optional


class TaskStatus(Enum):
    PENDING = "pending"
    ASSIGNED = "assigned"
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"
    FAILED = "failed"


class DependencyStatus(Enum):
    MET = "met"
    WAITING = "waiting"
    FAILED = "failed"


@dataclass
class Task:
    task_id: str = field(default_factory=lambda: str(uuid.uuid4())[:8])
    name: str = ""
    description: str = ""
    complexity: float = 1.0
    dependencies: List[str] = field(default_factory=list)
    status: TaskStatus = TaskStatus.PENDING
    result: Any = None
    assigned_to: Optional[str] = None
    created_at: float = field(default_factory=time.time)
    completed_at: Optional[float] = None
    required_role: Optional[str] = None
    capacity_cost: float = 1.0

    def __repr__(self) -> str:
        return f"Task({self.task_id!r}, {self.name!r}, status={self.status.value})"


@dataclass
class AgentMetrics:
    tasks_completed: int = 0
    tasks_failed: int = 0
    total_processing_time: float = 0.0
    messages_sent: int = 0
    messages_received: int = 0


@dataclass
class SystemMetrics:
    total_latency: float = 0.0
    total_tasks: int = 0
    tasks_completed: int = 0
    tasks_failed: int = 0
    total_messages: int = 0
    max_concurrent_agents: int = 0
    start_time: float = 0.0
    end_time: float = 0.0
    agent_utilization: Dict[str, float] = field(default_factory=dict)
    bottleneck_events: int = 0
    delegation_overhead: float = 0.0

    @property
    def success_rate(self) -> float:
        return (self.tasks_completed / self.total_tasks * 100) if self.total_tasks else 0.0

    @property
    def throughput(self) -> float:
        return (self.tasks_completed / self.total_latency) if self.total_latency > 0 else 0.0

    @property
    def avg_utilization(self) -> float:
        if not self.agent_utilization:
            return 0.0
        return sum(self.agent_utilization.values()) / len(self.agent_utilization) * 100
