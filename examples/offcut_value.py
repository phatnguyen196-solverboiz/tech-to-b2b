"""Thí nghiệm giả lập cho một đơn cần một chi tiết trang trí từ một tấm duy nhất.

Hai tấm dư có trạng thái dùng được độc lập. Phép kiểm cho biết trạng thái chính
xác. Nhấc và kiểm tấm nào đều tốn công, kể cả khi sau đó bỏ tấm đó. Chi phí
lấy tấm dùng cho đơn chỉ phát sinh khi chọn nó. Tấm mới luôn sẵn. Xưởng chỉ
dùng tấm dư sau khi đã kiểm. Mọi số liệu ở đây đều là giả định để thử cơ chế.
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


# Thứ tự kệ từ gần tới xa. Đơn vị chi phí chung cho cả lao động và vật tư.
OFFCUTS = (
    Offcut("A", Fraction(1, 10), lift_cost=1, inspect_cost=3, use_cost=5),
    Offcut("B", Fraction(4, 5), lift_cost=3, inspect_cost=3, use_cost=8),
)


def experiment(new_sheet_cost):
    initial = tuple(range(len(OFFCUTS)))

    @cache
    def optimal(remaining, best_known_cost):
        """So chi phí dừng ngay với kỳ vọng của từng phép kiểm còn lại."""
        best = best_known_cost
        next_check = None
        for index in remaining:
            panel = OFFCUTS[index]
            later = tuple(i for i in remaining if i != index)
            fits, _ = optimal(later, min(best_known_cost, panel.use_cost))
            fails, _ = optimal(later, best_known_cost)
            p = panel.fit_probability
            expected = panel.check_cost + p * fits + (1 - p) * fails
            if expected < best:  # Hòa điểm thì dừng, hoặc giữ lựa chọn trước.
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
    print("Mô phỏng một đơn hàng. Chi phí kỳ vọng càng thấp càng tốt.")
    print("Tấm | Xác suất dùng được | Công nhấc | Công đo | Chi phí dùng sau kiểm")
    for panel in OFFCUTS:
        print(f"  {panel.label} | {panel.fit_probability!s:>17} | {panel.lift_cost:>9} | "
              f"{panel.inspect_cost:>7} | {panel.use_cost:>21}")
    print("\nCùng bốn trạng thái vật liệu cho mọi chính sách. A ở gần hơn B.")
    print("Giá tấm mới | Mua mới | Gần trước | Đo hết | Tối ưu | Hành động đầu")
    for new_sheet_cost in (60, 12):
        totals, first = experiment(new_sheet_cost)
        action = "mua mới" if first is None else f"kiểm tấm {OFFCUTS[first].label}"
        values = [f"{float(cost):.2f}" for cost in totals.values()]
        buy, nearest, all_panels, optimal = values
        print(f"{new_sheet_cost:>11} | {buy:>7} | {nearest:>9} | {all_panels:>6} | "
              f"{optimal:>6} | {action}")
    print("\nGần trước dừng ở tấm đầu dùng được và rẻ hơn mua mới. Đo hết chọn nguồn rẻ nhất.")
    print("Số liệu giả định. Muốn ước lượng lợi ích tại xưởng cần ghi thời gian và kết quả từng lần kiểm.")


if __name__ == "__main__":
    main()
