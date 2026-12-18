import pytest

from business.pricing import estimate_project


def test_pricing_uses_task_and_complexity():
    assert (estimate_project("website", "landing", "simple").min_pln,
            estimate_project("website", "landing", "simple").max_pln) == (160, 320)
    assert (estimate_project("website", "landing", "standard").min_pln,
            estimate_project("website", "landing", "standard").max_pln) == (200, 400)
    assert (estimate_project("website", "landing", "advanced").min_pln,
            estimate_project("website", "landing", "advanced").max_pln) == (300, 600)
    assert estimate_project("automation", "workflow", "standard").min_minor == 10000


@pytest.mark.parametrize(("service", "detail", "complexity"), [
    ("invalid", "landing", "standard"),
    ("website", "invalid", "standard"),
    ("website", "landing", "extreme"),
])
def test_pricing_rejects_unknown_dimensions(service, detail, complexity):
    with pytest.raises(ValueError):
        estimate_project(service, detail, complexity)
