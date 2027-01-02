# Astra AI — ważony rejestr wymagań kodowych

Machine-readable source of truth: [`CODE_REQUIREMENTS.json`](CODE_REQUIREMENTS.json).

## Metoda

- 36 wymagań otrzymało stałe wagi przed oceną; suma wynosi dokładnie 100 punktów.
- Każde wymaganie ma kryteria akceptacji i wskazane pliki testowe.
- Tylko status `VERIFIED` z pełnym SHA i udanym CI dla push oraz pull request liczy się do pokrycia dowodami.
- `IMPLEMENTED` oznacza, że kod istnieje, ale kryteria nie mają jeszcze pełnego dowodu.
- `IN_PROGRESS` oznacza brak funkcji, integracji lub testów.
- `BLOCKED_BY_TOOLING` pozostaje w mianowniku; brak narzędzia nie jest automatycznie ukończeniem.
- `OWNER_BLOCKED` można wyłączyć z mianownika wyłącznie z konkretną, opisaną czynnością właściciela.
- Walidator sprawdza unikalność ID, sumę wag, istnienie plików testowych i kompletność dowodów CI.

## Baseline

Pierwszy audyt ważony: 41/100 punktów wymagań ma status VERIFIED na SHA `6858d0d8295a148f9d086827b32da995ccf5e3d5`. Pozostałe 57 punktów nie jest automatycznie uznane za brak kodu: część jest zaimplementowana, lecz wymaga dalszej weryfikacji, a część pozostaje niekompletna.

To jest **pokrycie dowodami kodowymi**, a nie procent gotowości produkcyjnej. Nie obejmuje odbioru właścicielskiego, sekretów, prawdziwych kont dostawców, wdrożeń ani decyzji prawnych.

## Walidacja

Uruchom:

```bash
python scripts/check_code_requirements.py
python -m pytest -q tests/test_code_requirements.py
```

Nie wolno podnosić statusu do VERIFIED bez testów wskazanych przy wymaganiu i dowodu CI przypisanego do dokładnego SHA.
