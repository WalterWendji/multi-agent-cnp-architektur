# CNP-Architektur – Contract-Net-Protocol Designmuster

Implementierung eines verteilten Task-Ausführungssystems nach dem Contract-Net-Protocol. Ein zentraler Manager koordiniert die Vergabe von Aufgaben per Ausschreibung (Call-for-Proposals), Contractor-Agenten bieten darauf und der beste Bieter erhält den Auftrag.

## Architektur-Übersicht

```
                    ┌─────────────────────┐
                    │   CNP-Manager       │
                    │   (Koordinator)     │
                    └──────────┬──────────┘
                              │
         CFP ─────────────────┼───────────────── CFP
         Bid ◀────────────────┼────────────────▶ Bid
         Award/Reject ────────┼───────────────▶ Award/Reject
                              │
         ┌────────────────────┼────────────────────┐
         ▼                    ▼                    ▼
   ┌───────────┐        ┌───────────┐        ┌───────────┐
   │Contractor │        │Contractor │        │Contractor │
   │  Agent 1  │        │  Agent 2  │   …    │  Agent N  │
   └───────────┘        └───────────┘        └───────────┘
```

### Kernprinzipien

| Aspekt | Beschreibung |
|--------|--------------|
| **Zentraler Manager** | Koordiniert alle Aufgaben, führt CNP-Durchläufe durch |
| **Keine lokalen Queues** | Tasks liegen beim Manager, Agenten führen nur zugewiesene Tasks aus |
| **Bidding-basierte Vergabe** | Jede Aufgabe wird per CFP ausgeschrieben, Agenten bieten mit Score |
| **Dezentrale Bewertung** | Jeder Agent bewertet selbst (Rollenpassung, Kapazität, Geschwindigkeit) |
| **Award/Reject** | Nur der Gewinner erhält den Award, alle anderen ein Reject |
| **Rollen** | `ContractorAgent` hat einen `role`-Parameter (Standard: `"worker"`); fließt in die Bid-Score-Berechnung ein |
| **Nachrichten** | CFP, Bid, Award, Reject und Ergebnis zählen als Nachrichten |

## Projektstruktur

```
contract-net-protocol/
├── agent.py      # ContractorAgent, CNPManager, Bid
├── models.py     # Task, AgentMetrics, SystemMetrics
├── tasks.py      # Aufgabenklassen A/B/C, Agenten-Builder
├── runner.py     # Test-Runner, Metriken-Ausgabe
├── logs/         # cnp_results.log
└── README.md
```

## Nachrichtentypen

- **CFP (Call-for-Proposals)**: Manager fragt alle Agenten – implizit beim Aufruf von `submit_bid(task)`
- **Bid**: Agent bewertet Aufgabe und gibt Score ab (inkl. `can_execute`)
- **Award**: Manager teilt dem Gewinner die Aufgabe zu
- **Reject**: Manager teilt allen Nicht-Gewinnern mit, dass sie nicht ausgewählt wurden
- **Ergebnis**: Contractor meldet abgeschlossenen Task zurück

## Ablauf

1. **Setup**: `CNPManager` erhält eine Liste von `ContractorAgent`s.
2. **Pro Task** (parallel via ThreadPoolExecutor):
   - Abhängigkeiten abwarten (Polling bis Dependencies erfüllt)
   - **CFP**: Manager ruft bei jedem Agenten `submit_bid(task)` auf
   - **Bid-Auswertung**: Nur Bids mit `can_execute=True` und positivem Score; höchster Score gewinnt
   - **Award**: Gewinner führt `execute_task(task)` aus
   - **Reject**: Alle anderen erhalten `receive_reject()`
   - Ergebnis in `completed_tasks` speichern
3. **Terminierung**: Wenn alle Tasks verarbeitet sind → Metriken sammeln.

## Aufgabenklassen

| Klasse | Beschreibung | Agenten-Setup |
|--------|--------------|---------------|
| **A** | Sequenzielles Projekt mit Dependencies (Requirements → Design → Module → Integration → Test → Deployment) | 2 Analysten, 3 Entwickler, 2 Ops |
| **B** | Rollenbasiertes Review (6 parallele Reviews → Consolidation → Recommendation) | 5 Experten (security, performance, usability, quality, architecture) + 1 Generalist |
| **C** | Ressourcenallokation mit Kapazitätslimits (10 Workload-Units, zufällige Dependencies) | 4 Worker mit variabler Geschwindigkeit |

### Task-Flow pro Klasse

**Klasse A** – Sequenziell mit einer parallelen Phase:
```
A1 → A2 → A3,A4,A5 (parallel) → A6 → A7 → A8
```

**Klasse B** – 6 parallele Reviews, dann Merge:
```
B1,B2,B3,B4,B5,B6 (parallel, je required_role) → B7 (Consolidation) → B8 (Recommendation)
```

**Klasse C** – Partiell parallel mit Merge-Punkten:
```
C1,C2,C3,C5,C6,C9,C10 … → C4 (dep: C1,C2), C8 (dep: C5,C6)
```

## Verwendung

```bash
# Alle Aufgabenklassen 5× ausführen
python runner.py
```

```python
from tasks import create_task_class_a, build_manager
from runner import run_cnp_tests

# Einzelner Lauf
tasks = create_task_class_a()
manager = build_manager("A")
metrics = manager.execute(tasks)

# Oder: alle Klassen mehrfach
results = run_cnp_tests(num_runs=5)
```

## Metriken

- **Gesamtlatenz**, **Erfolgsrate**, **Durchsatz**
- **Nachrichten gesamt** (CFP + Bid + Award + Reject + Ergebnis pro Task)
- **Delegations-Overhead** (Wartezeit auf Dependencies + CFP-Retry)
- **Bottleneck-Events** (Polling-Zyklen bei wartenden Tasks)
- **Agentenauslastung** pro Contractor

## Abhängigkeiten

- Python 3.10+
- Nur Standardbibliothek (`threading`, `logging`, `random`, `time`, `dataclasses`, `concurrent.futures`)
