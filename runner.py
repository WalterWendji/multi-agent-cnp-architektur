"""Test-Runner und Metriken-Ausgabe fuer das Contract-Net-Protocol."""

from __future__ import annotations

import logging
import os
from typing import Callable, Dict, List

from models import SystemMetrics, Task
from tasks import (
    build_manager,
    create_task_class_a,
    create_task_class_b,
    create_task_class_c,
)

_LOG_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "logs")
os.makedirs(_LOG_DIR, exist_ok=True)
_LOG_FILE = os.path.join(_LOG_DIR, "cnp_results.log")

_LOG_FMT = "%(asctime)s [%(threadName)s] %(message)s"

logging.basicConfig(
    level=logging.INFO,
    format=_LOG_FMT,
    handlers=[
        logging.StreamHandler(),
        logging.FileHandler(_LOG_FILE, mode="w"),
    ],
)
logger = logging.getLogger(__name__)

_SEP = "=" * 60
_SEP_STAR = "*" * 60


def _log_print(msg: str) -> None:
    print(msg)
    logger.info(msg)


class MetricsReporter:
    @staticmethod
    def print_run(metrics: SystemMetrics, task_class: str) -> None:
        _log_print(f"\n{_SEP}")
        _log_print(f"  ERGEBNISSE – Aufgabenklasse {task_class} (Contract-Net-Protocol)")
        _log_print(_SEP)
        _log_print(f"  Gesamtlatenz:              {metrics.total_latency:.3f}s")
        _log_print(f"  Aufgaben gesamt:           {metrics.total_tasks}")
        _log_print(f"  Aufgaben abgeschlossen:    {metrics.tasks_completed}")
        _log_print(f"  Aufgaben fehlgeschlagen:   {metrics.tasks_failed}")
        _log_print(f"  Nachrichten gesamt:        {metrics.total_messages}")
        _log_print(f"  Delegations-Overhead:      {metrics.delegation_overhead:.3f}s")
        _log_print(f"  Bottleneck-Events:         {metrics.bottleneck_events}")
        _log_print(f"  Agenten eingesetzt:        {metrics.max_concurrent_agents}")

        _log_print("\n  --- Agentenauslastung ---")
        for agent_id, util in metrics.agent_utilization.items():
            _log_print(f"    {agent_id}: {util * 100:.1f}%")

        _log_print(f"\n  Durchschnittl. Auslastung:  {metrics.avg_utilization:.1f}%")
        _log_print(f"  Erfolgsrate:                {metrics.success_rate:.1f}%")
        _log_print(f"  Durchsatz:                  {metrics.throughput:.2f} Aufgaben/s")
        _log_print(f"{_SEP}\n")

    @staticmethod
    def print_summary(
        task_class: str,
        results: List[SystemMetrics],
        num_runs: int,
    ) -> None:
        avg_latency = sum(r.total_latency for r in results) / num_runs
        avg_success = sum(r.success_rate for r in results) / num_runs
        avg_msgs = sum(r.total_messages for r in results) / num_runs

        _log_print(f"\n{_SEP_STAR}")
        _log_print(f"  DURCHSCHNITT Aufgabenklasse {task_class} ({num_runs} Durchlaeufe)")
        _log_print(f"  Avg Latenz:      {avg_latency:.3f}s")
        _log_print(f"  Avg Erfolgsrate: {avg_success:.1f}%")
        _log_print(f"  Avg Nachrichten: {avg_msgs:.0f}")
        _log_print(f"{_SEP_STAR}\n")


TASK_CLASSES: List[tuple[str, Callable[[], List[Task]]]] = [
    ("A", create_task_class_a),
    ("B", create_task_class_b),
    ("C", create_task_class_c),
]


def run_cnp_tests(
    num_runs: int = 3,
) -> Dict[str, List[SystemMetrics]]:
    """Fuehrt alle Aufgabenklassen num_runs-mal aus."""
    reporter = MetricsReporter()
    results: Dict[str, List[SystemMetrics]] = {}

    for task_class, create_func in TASK_CLASSES:
        class_results: List[SystemMetrics] = []

        for run_idx in range(num_runs):
            logger.info(
                "\n>>> Durchlauf %d/%d fuer Aufgabenklasse %s",
                run_idx + 1,
                num_runs,
                task_class,
            )
            tasks = create_func()
            manager = build_manager(task_class)
            metrics = manager.execute(tasks)
            class_results.append(metrics)
            reporter.print_run(metrics, task_class)

        results[task_class] = class_results
        reporter.print_summary(task_class, class_results, num_runs)

    return results


if __name__ == "__main__":
    run_cnp_tests(num_runs=5)
