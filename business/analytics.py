from __future__ import annotations

from typing import Any

from business.sales import build_sales_overview


class LocalAnalytics:
    """PII-minimizing local business snapshot over explicitly injected stores."""

    def __init__(self, *, pipeline: Any, projects: Any, finance: Any, treasury: Any) -> None:
        contracts = (
            ("pipeline", pipeline, ("list_leads", "list_products")),
            ("projects", projects, ("count_projects",)),
            ("finance", finance, ("summary",)),
            ("treasury", treasury, ("preview",)),
        )
        for name, dependency, required in contracts:
            if dependency is None or any(not callable(getattr(dependency, method, None)) for method in required):
                raise TypeError(f"Zależność Analytics {name} nie udostępnia wymaganego kontraktu.")
        self._pipeline, self._projects = pipeline, projects
        self._finance, self._treasury = finance, treasury

    def snapshot(self, *, month: str, currency: str = "PLN") -> dict[str, Any]:
        """Return aggregate metrics only; never include lead or project descriptions."""
        leads = self._pipeline.list_leads()
        products = self._pipeline.list_products()
        project_count = self._projects.count_projects()
        if not isinstance(leads, list) or not isinstance(products, list):

            raise TypeError("Magazyny lokalne zwróciły nieprawidłowy format danych.")
        if isinstance(project_count, bool) or not isinstance(project_count, int) or project_count < 0:
            raise ValueError("Magazyn projektów zwrócił nieprawidłową liczbę.")
        product_states: dict[str, int] = {}
        for product in products:
            status = product.get("status") if isinstance(product, dict) else None
            if not isinstance(status, str) or len(status) > 40:
                raise ValueError("Produkt zawiera nieprawidłowy status.")
            product_states[status] = product_states.get(status, 0) + 1
        treasury = self._treasury.preview(month, currency)
        return {
            "scope": "local_aggregate_only",
            "sales": build_sales_overview(leads),
            "projects": {"total": project_count},
            "products": {"total": len(products), "by_status": dict(sorted(product_states.items()))},
            "finance": self._finance.summary(currency),
            "treasury": {
                "month": treasury["month"], "currency": treasury["currency"],
                "net_profit_minor": treasury["net_profit_minor"],
                "shares_minor": treasury["shares_minor"],
                "already_allocated": treasury["already_allocated"],
            },
            "limitations": [
                "CRM estimates are not cash revenue.",
                "Finance totals include only manually recorded or verified ledger entries.",
                "Treasury preview is a calculation only and does not transfer funds.",
                "No personal contact data or project descriptions are included.",
            ],
        }
