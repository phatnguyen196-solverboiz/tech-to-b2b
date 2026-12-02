"""Simulated experiment for an order that needs one decorative part cut from a single panel.

The two offcuts are independently usable. Inspection reveals the true
condition. Pulling and inspecting an offcut costs time even if it is rejected.
Material costs are incurred only for the selected panel. A new panel is always
available. The workshop uses only inspected offcuts. All values are hypothetical.
"""

from dataclasses import dataclass
from fractions import Fraction
from functools import cache
from itertools import product
import sys


@dataclass(frozen=True)
class Offcut:
    label: str
    fit_probability: Fraction
    lift_cost: int
    inspect_cost: int
    use_cost: int

    @property
    def check_cost(self):
        return self.lift_cost + self.inspect_cost


# Shelf order is nearest to farthest. Labor and materials use the same cost unit.
OFFCUTS = (
    Offcut("A", Fraction(1, 10), lift_cost=1, inspect_cost=3, use_cost=5),
    Offcut("B", Fraction(4, 5), lift_cost=3, inspect_cost=3, use_cost=8),
)


def experiment(new_sheet_cost):
    initial = tuple(range(len(OFFCUTS)))

    @cache
    def optimal(remaining, best_known_cost):
        """Compare the cost of stopping now with the expected cost of each remaining inspection."""
        best = best_known_cost
        next_check = None
        for index in remaining:
            panel = OFFCUTS[index]
            later = tuple(i for i in remaining if i != index)
            fits, _ = optimal(later, min(best_known_cost, panel.use_cost))
            fails, _ = optimal(later, best_known_cost)
            p = panel.fit_probability
            expected = panel.check_cost + p * fits + (1 - p) * fails
            if expected < best:  # Stop on a tie or retain the earlier choice.
                best, next_check = expected, index
        return best, next_check

    def realized_cost(rule, state):
        remaining = initial
        best_known_cost = new_sheet_cost
        spent = 0
        while remaining:
            if rule == "optimal":
                _, index = optimal(remaining, best_known_cost)
            elif rule == "buy" or (rule == "nearest" and best_known_cost < new_sheet_cost):
                index = None
            else:  # near-to-far, or measure every panel
                index = remaining[0]
            if index is None:
                break
            panel = OFFCUTS[index]
            spent += panel.check_cost
            if state[index]:
                best_known_cost = min(best_known_cost, panel.use_cost)
            remaining = tuple(i for i in remaining if i != index)
        return spent + best_known_cost

    totals = dict.fromkeys(("buy", "nearest", "all", "optimal"), Fraction(0))
    for state in product((False, True), repeat=len(OFFCUTS)):
        probability = Fraction(1)
        for panel, fits in zip(OFFCUTS, state):
            p = panel.fit_probability
            probability *= p if fits else 1 - p
        for rule in totals:
            totals[rule] += probability * realized_cost(rule, state)

    predicted, first = optimal(initial, new_sheet_cost)
    assert totals["optimal"] == predicted
    return totals, first


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    print("Single-order simulation. Lower expected cost is better.")
    print("Panel | Usability probability | Pulling cost | Inspection cost | Cost to use after inspection")
    for panel in OFFCUTS:
        print(f"  {panel.label} | {panel.fit_probability!s:>17} | {panel.lift_cost:>9} | "
              f"{panel.inspect_cost:>7} | {panel.use_cost:>21}")
    print("\nAll policies share the same four material states. A is closer than B.")
    print("New panel cost | Buy new | Nearest first | Inspect all | Optimal | First action")
    for new_sheet_cost in (60, 12):
        totals, first = experiment(new_sheet_cost)
        action = "buy new" if first is None else f"inspect panel {OFFCUTS[first].label}"
        values = [f"{float(cost):.2f}" for cost in totals.values()]
        buy, nearest, all_panels, optimal = values
        print(f"{new_sheet_cost:>11} | {buy:>7} | {nearest:>9} | {all_panels:>6} | "
              f"{optimal:>6} | {action}")
    print("\nNearest first stops at the first usable panel cheaper than buying new. Inspect all chooses the least expensive source.")
    print("These figures are hypothetical. To estimate workshop savings, record the time and outcome of each inspection.")


if __name__ == "__main__":
    main()
