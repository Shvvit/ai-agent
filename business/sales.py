from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Iterable, Mapping
from urllib.parse import urlparse


_STATUSES = ("new", "qualified", "proposal", "won", "lost")
_WEIGHTS = {"company": 15, "need": 30, "source_url": 25, "contact": 20, "estimated_value_minor": 10}


@dataclass(frozen=True)
class LeadReadiness:
    """Completeness of a CRM record, not a probability of winning a sale."""

    lead_id: str
    company: str
    status: str
    score: int
    missing_fields: tuple[str, ...]
    next_step: str
    estimated_value_minor: int


def _present(value: Any) -> bool:
    return isinstance(value, str) and bool(value.strip())


def _valid_source_url(value: Any) -> bool:
    if not _present(value) or len(value) > 2048 or any(char.isspace() for char in value):
        return False
    try:
        parsed = urlparse(value)
        _ = parsed.port
        return parsed.scheme.lower() == "https" and bool(parsed.hostname) and parsed.username is None and parsed.password is None
    except ValueError:
        return False


def assess_lead(lead: Mapping[str, Any]) -> LeadReadiness:
    """Score only how complete/evidence-backed a manually reviewed CRM record is."""
    if not isinstance(lead, Mapping):
        raise TypeError("Lead musi być rekordem mapującym.")
    company, need = lead.get("company"), lead.get("need")
    contact, source_url = lead.get("contact"), lead.get("source_url", "")
    status, identifier = lead.get("status", "new"), lead.get("id", "")
    estimate = lead.get("estimated_value_minor", 0)
    if not isinstance(estimate, int) or isinstance(estimate, bool) or estimate < 0:
        raise ValueError("Szacowana wartość leada musi być nieujemną liczbą całkowitą.")
    if not isinstance(status, str) or status not in _STATUSES:
        raise ValueError("Nieznany status leada.")
    if not isinstance(identifier, str) or len(identifier) > 64:
        raise ValueError("Nieprawidłowy identyfikator leada.")

    checks = {
        "company": _present(company),
        "need": _present(need),
        "source_url": _valid_source_url(source_url),
        "contact": _present(contact),
        "estimated_value_minor": estimate > 0,
    }
    labels = {
        "company": "nazwa firmy", "need": "konkretna potrzeba",
        "source_url": "adres źródła HTTPS",
        "contact": "kontakt biznesowy (do ręcznej weryfikacji)",
        "estimated_value_minor": "orientacyjna wycena",
    }
    score = sum(_WEIGHTS[field] for field, valid in checks.items() if valid)
    missing = tuple(labels[field] for field, valid in checks.items() if not valid)

    if status == "lost":
        next_step = "Nie kontaktuj — rekord jest zamknięty jako utracony."
    elif status == "won":
        next_step = "Obsłuż realizację; przychód księguj dopiero po faktycznym otrzymaniu płatności."
    elif missing:
        next_step = "Uzupełnij i ręcznie zweryfikuj: " + ", ".join(missing) + "."
    elif status == "new":
        next_step = "Ręcznie potwierdź potrzebę i zasadność kontaktu, potem kwalifikuj lead."
    elif status == "qualified":
        next_step = "Przygotuj szkic zakresu, kosztów i oferty do ręcznej akceptacji."
    else:
        next_step = "Sprawdź ręcznie, czy dalszy kontakt jest oczekiwany i dozwolony."
    raw_company = company if _present(company) else "(bez nazwy)"
    safe_company = "".join(" " if ord(char) < 32 or ord(char) == 127 else char for char in raw_company)
    safe_company = safe_company.strip()[:200] or "(bez nazwy)"
    return LeadReadiness(
        lead_id=identifier, company=safe_company,
        status=status, score=score, missing_fields=missing, next_step=next_step,
        estimated_value_minor=estimate,
    )


def rank_leads(leads: Iterable[Mapping[str, Any]], *, limit: int = 50) -> list[LeadReadiness]:
    if isinstance(limit, bool) or not isinstance(limit, int) or not 1 <= limit <= 500:
        raise ValueError("Limit rankingu musi mieścić się w zakresie 1–500.")
    assessed = [assess_lead(lead) for lead in leads]
    assessed.sort(key=lambda item: (item.status == "lost", -item.score, -item.estimated_value_minor, item.company.casefold(), item.lead_id))
    return assessed[:limit]


def build_sales_overview(leads: Iterable[Mapping[str, Any]]) -> dict[str, Any]:
    """Return transparent CRM counts and estimates; never treat estimates as cash."""
    records = list(leads)
    counts = {status: 0 for status in _STATUSES}
    open_estimate = won_estimate = 0
    assessed = [assess_lead(lead) for lead in records]
    for item in assessed:
        counts[item.status] += 1
        if item.status in {"new", "qualified", "proposal"}:
            open_estimate += item.estimated_value_minor
        elif item.status == "won":
            won_estimate += item.estimated_value_minor
    return {
        "total": len(records), "by_status": counts,
        "open_estimated_value_minor": open_estimate,
        "won_estimated_value_minor": won_estimate,
        "average_record_completeness": round(sum(item.score for item in assessed) / len(assessed), 1) if assessed else 0.0,
    }
