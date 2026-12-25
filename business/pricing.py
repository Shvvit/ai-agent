from __future__ import annotations

from dataclasses import dataclass


BASE_RANGES_PLN = {
    "website": {"landing": (200, 400), "business": (350, 800), "portfolio": (250, 600), "store": (900, 1800)},
    "app": {"dashboard": (500, 1000), "booking": (600, 1300), "client": (700, 1500), "custom": (500, 1800)},
    "automation": {"workflow": (100, 300), "integration": (150, 450), "reports": (100, 350), "custom": (150, 700)},
}
COMPLEXITY_FACTORS = {"simple": (4, 5), "standard": (1, 1), "advanced": (3, 2)}


@dataclass(frozen=True)
class QuoteEstimate:
    min_pln: int
    max_pln: int

    @property
    def min_minor(self) -> int:
        return self.min_pln * 100

    @property
    def max_minor(self) -> int:
        return self.max_pln * 100


def _round_to_ten(value: int, numerator: int, denominator: int) -> int:
    return ((value * numerator + denominator * 5) // (denominator * 10)) * 10


def estimate_project(service: str, detail: str, complexity: str = "standard") -> QuoteEstimate:
    if service not in BASE_RANGES_PLN or detail not in BASE_RANGES_PLN[service]:
        raise ValueError("Nieznany wariant usługi.")
    if complexity not in COMPLEXITY_FACTORS:
        raise ValueError("Nieznana złożoność projektu.")
    numerator, denominator = COMPLEXITY_FACTORS[complexity]
    low, high = BASE_RANGES_PLN[service][detail]
    return QuoteEstimate(
        _round_to_ten(low, numerator, denominator),
        _round_to_ten(high, numerator, denominator),
    )
