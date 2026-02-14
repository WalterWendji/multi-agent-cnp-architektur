"""Aufgabenklassen-Factories und Agenten-Builder (Contract-Net-Protocol).

Dieselben Aufgaben wie beim hierarchischen Muster.
"""

from __future__ import annotations

import random
from typing import List

from models import Task
from agent import ContractorAgent, CNPManager


# ============================================================
# Aufgabenklasse A – Sequenzielles Projekt mit Abhaengigkeiten
# ============================================================

def create_task_class_a() -> List[Task]:
    return [
        Task(task_id="A1", name="Requirements Analysis", complexity=0.5),
        Task(task_id="A2", name="System Design",         complexity=0.6, dependencies=["A1"]),
        Task(task_id="A3", name="Modul A Development",   complexity=0.8, dependencies=["A2"]),
        Task(task_id="A4", name="Modul B Development",   complexity=0.7, dependencies=["A2"]),
        Task(task_id="A5", name="Modul C Development",   complexity=0.9, dependencies=["A2"]),
        Task(task_id="A6", name="Integration",           complexity=0.6, dependencies=["A3", "A4", "A5"]),
        Task(task_id="A7", name="System Testing",        complexity=0.5, dependencies=["A6"]),
        Task(task_id="A8", name="Deployment",            complexity=0.3, dependencies=["A7"]),
    ]


# ============================================================
# Aufgabenklasse B – Rollenbasiertes Review (parallel, dann merge)
# ============================================================

def create_task_class_b() -> List[Task]:
    return [
        Task(task_id="B1", name="Security Review",         complexity=0.7, required_role="security"),
        Task(task_id="B2", name="Performance Review",      complexity=0.6, required_role="performance"),
        Task(task_id="B3", name="Usability Review",        complexity=0.5, required_role="usability"),
        Task(task_id="B4", name="Code Quality Review",     complexity=0.6, required_role="quality"),
        Task(task_id="B5", name="Architecture Compliance", complexity=0.7, required_role="architecture"),
        Task(task_id="B6", name="Scalability Assessment",  complexity=0.6, required_role="performance"),
        Task(task_id="B7", name="Review Consolidation",    complexity=0.4,
             dependencies=["B1", "B2", "B3", "B4", "B5", "B6"]),
        Task(task_id="B8", name="Final Recommendation",    complexity=0.3, dependencies=["B7"]),
    ]


# ============================================================
# Aufgabenklasse C – Ressourcenallokation mit Kapazitaetslimits
# ============================================================

def create_task_class_c() -> List[Task]:
    tasks = [
        Task(
            task_id=f"C{i}",
            name=f"Workload Unit {i}",
            complexity=random.uniform(0.3, 1.0),
            capacity_cost=random.uniform(0.2, 0.8),
        )
        for i in range(1, 11)
    ]
    tasks[3].dependencies = ["C1", "C2"]
    tasks[7].dependencies = ["C5", "C6"]
    return tasks


# ============================================================
# Agenten-Builder
# ============================================================

_DEFAULT_FAILURE_RATE = 0.05


def _build_agents_a() -> List[ContractorAgent]:
    """Gemischter Pool: Analysten, Entwickler, Ops."""
    agents: List[ContractorAgent] = []
    for i in range(2):
        agents.append(ContractorAgent(
            f"analyst-{i}", role="analyst", capacity=2, processing_speed=1.0,
            failure_rate=_DEFAULT_FAILURE_RATE,
        ))
    for i in range(3):
        agents.append(ContractorAgent(
            f"developer-{i}", role="developer", capacity=2, processing_speed=1.2,
            failure_rate=_DEFAULT_FAILURE_RATE,
        ))
    for i in range(2):
        agents.append(ContractorAgent(
            f"ops-{i}", role="ops", capacity=2, processing_speed=1.0,
            failure_rate=_DEFAULT_FAILURE_RATE,
        ))
    return agents


def _build_agents_b() -> List[ContractorAgent]:
    """Je ein Experte pro Rolle + Generalist."""
    agents: List[ContractorAgent] = []
    for role in ("security", "performance", "usability", "quality", "architecture"):
        agents.append(ContractorAgent(
            f"{role}-expert", role=role, capacity=2, processing_speed=1.0,
            failure_rate=_DEFAULT_FAILURE_RATE,
        ))
    agents.append(ContractorAgent(
        "generalist", role="worker", capacity=2, processing_speed=1.0,
        failure_rate=_DEFAULT_FAILURE_RATE,
    ))
    return agents


def _build_agents_c() -> List[ContractorAgent]:
    """Worker-Pool."""
    return [
        ContractorAgent(
            f"worker-{i}", role="worker", capacity=1.0,
            processing_speed=random.uniform(0.8, 1.3),
            failure_rate=_DEFAULT_FAILURE_RATE,
        )
        for i in range(4)
    ]


_AGENT_BUILDERS = {
    "A": _build_agents_a,
    "B": _build_agents_b,
    "C": _build_agents_c,
}


def build_manager(task_class: str) -> CNPManager:
    """Erzeugt den CNP-Manager mit passenden Contractor-Agenten."""
    builder = _AGENT_BUILDERS.get(task_class)
    if builder is None:
        raise ValueError(f"Unbekannte Aufgabenklasse: {task_class!r}")
    agents = builder()
    return CNPManager(agents)
