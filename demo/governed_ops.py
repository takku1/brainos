"""Governed application operations (Gate C integration layer).

Demo selection policies decide WHAT to do; this module executes it
through the trusted kernel (permits, budgets, durable journal) via
src primitives. It does not modify any existing demo file: callers
opt in by routing their already-made decisions through here.

- divide_governed: register a caller-built child via
  structure.spawn_cell (permit + reservation + lineage journal).
- prune_governed: retire a cell via structure.retire_cell
  (permit + durable archive before unscheduling).
- fund_topup: operator income into the EXISTING pool via
  Budgets.fund (no abandoned budget records).

Behavioral difference vs direct demo mutation, stated openly:
structural operations now cost their declared flops and refuse
without authority/budget. Policy decisions are unchanged.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from brainos.ecology import structure
from brainos.kernel.resources import Budgets  # noqa: E402  (re-export for callers)

__all__ = ["divide_governed", "prune_governed", "fund_topup", "Budgets"]


def divide_governed(store, budgets, authority, principal, budget_id,
                    forest, child, parent_id, born_cycle, reason,
                    evidence=None, cost=0):
    """Register caller-built child; returns lineage record."""
    return structure.spawn_cell(store, budgets, authority, principal,
                                budget_id, forest, child, parent_id,
                                born_cycle, reason, evidence, cost)


def prune_governed(store, budgets, authority, principal, budget_id,
                   forest, cell_id, reason, cost=0):
    """Archive + remove cell; returns archive summary."""
    return structure.retire_cell(store, budgets, authority, principal,
                                 budget_id, forest, cell_id, reason, cost)


def fund_topup(store, budgets, authority, principal, budget_id, amount):
    """Operator income into the existing pool. Returns new available."""
    return budgets.fund(budget_id, principal, {"flops": int(amount)})
