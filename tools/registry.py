from __future__ import annotations

from copy import deepcopy
from dataclasses import dataclass
import json
import math
import re
from typing import Any


@dataclass(frozen=True, slots=True)
class ToolSpec:
    name: str
    description: str
    parameters: dict[str, Any]
    risk: str = "read_only"
    enabled: bool = True


_DEFAULT_SPECS = (
    ToolSpec("list_files", "Listuje ograniczoną liczbę elementów katalogu wewnątrz workspace; pomija pliki sekretów i bazy danych.", {"type": "object", "properties": {"path": {"type": "string"}, "limit": {"type": "integer", "minimum": 1, "maximum": 200}}, "required": ["path"], "additionalProperties": False}),
    ToolSpec("read_file", "Odczytuje tekstowy plik z workspace; dostęp do plików sekretów i baz danych jest zablokowany.", {"type": "object", "properties": {"path": {"type": "string"}}, "required": ["path"], "additionalProperties": False}),
    ToolSpec("write_file", "Zapisuje tekstowy plik wewnątrz workspace; ścieżki sekretów są zablokowane.", {"type": "object", "properties": {"path": {"type": "string"}, "content": {"type": "string"}}, "required": ["path", "content"], "additionalProperties": False}, risk="workspace_write"),
    ToolSpec("validate_python_syntax", "Sprawdza składnię Python bez wykonywania kodu.", {"type": "object", "properties": {"path": {"type": "string"}}, "required": ["path"], "additionalProperties": False}, risk="validation"),
    ToolSpec("validate_static_html", "Uruchamia deterministyczną kontrolę struktury, dostępności i bezpieczeństwa statycznego HTML.", {"type": "object", "properties": {"path": {"type": "string"}}, "required": ["path"], "additionalProperties": False}, risk="validation"),
)


class ToolRegistry:
    """Validated, immutable-by-interface inventory of model-callable tools."""

    def __init__(self, specs: tuple[ToolSpec, ...] = _DEFAULT_SPECS) -> None:
        if not isinstance(specs, tuple) or not specs:
            raise ValueError("Rejestr narzędzi musi być niepustą krotką.")
        by_name: dict[str, ToolSpec] = {}
        for spec in specs:
            if not isinstance(spec, ToolSpec):
                raise TypeError("Wpis rejestru musi być ToolSpec.")
            if not isinstance(spec.name, str) or not re.fullmatch(r"[a-z][a-z0-9_]{1,63}", spec.name):
                raise ValueError("Nazwa narzędzia ma nieprawidłowy format.")
            if spec.name in by_name:
                raise ValueError("Nazwy narzędzi muszą być unikalne.")
            if not isinstance(spec.description, str) or not spec.description.strip():
                raise ValueError("Każde narzędzie musi mieć opis.")
            if not isinstance(spec.parameters, dict) or spec.parameters.get("type") != "object":
                raise ValueError("Schemat argumentów narzędzia musi być obiektem JSON.")
            try:
                json.dumps(spec.parameters, allow_nan=False)
            except (TypeError, ValueError, OverflowError) as exc:
                raise ValueError("Schemat narzędzia musi być poprawnym JSON-em.") from exc
            properties = spec.parameters.get("properties", {})
            required = spec.parameters.get("required", [])
            if not isinstance(properties, dict) or any(not isinstance(key, str) for key in properties):
                raise ValueError("properties musi być obiektem z tekstowymi nazwami pól.")
            if not isinstance(required, list) or any(not isinstance(key, str) or key not in properties for key in required):
                raise ValueError("required musi wskazywać istniejące pola properties.")
            for field, schema in properties.items():
                if not isinstance(schema, dict) or schema.get("type") not in {"string", "integer", "number", "boolean", "object", "array"}:
                    raise ValueError(f"Nieprawidłowy schemat pola: {field}")
                for bound in ("minimum", "maximum"):
                    if bound in schema and (not isinstance(schema[bound], (int, float)) or isinstance(schema[bound], bool) or not math.isfinite(schema[bound])):
                        raise ValueError(f"Nieprawidłowa granica pola: {field}")
            if spec.parameters.get("additionalProperties", False) is not False:
                raise ValueError("Schemat narzędzia musi odrzucać dodatkowe argumenty.")
            if not isinstance(spec.risk, str) or spec.risk not in {"read_only", "workspace_write", "validation"}:
                raise ValueError("Nieznana klasa ryzyka narzędzia.")
            if not isinstance(spec.enabled, bool):
                raise ValueError("enabled musi być bool.")
            by_name[spec.name] = spec
        self._specs = tuple(ToolSpec(item.name, item.description, deepcopy(item.parameters), item.risk, item.enabled) for item in specs)
        self._by_name = {item.name: item for item in self._specs}

    def list_tools(self, *, enabled_only: bool = True) -> tuple[ToolSpec, ...]:
        if not isinstance(enabled_only, bool):
            raise ValueError("enabled_only musi być bool.")
        return tuple(ToolSpec(spec.name, spec.description, deepcopy(spec.parameters), spec.risk, spec.enabled) for spec in self._specs if spec.enabled or not enabled_only)

    def get(self, name: str) -> ToolSpec:
        if not isinstance(name, str):
            raise TypeError("Nazwa narzędzia musi być tekstem.")
        try:
            spec = self._by_name[name]
            return ToolSpec(spec.name, spec.description, deepcopy(spec.parameters), spec.risk, spec.enabled)
        except KeyError:
            raise ValueError(f"Nieznane narzędzie: {name}") from None

    def validate_arguments(self, name: str, arguments: dict[str, Any]) -> None:
        spec = self.get(name)
        if not spec.enabled:
            raise PermissionError(f"Narzędzie jest wyłączone: {name}")
        if not isinstance(arguments, dict) or any(not isinstance(key, str) for key in arguments):
            raise ValueError("Argumenty narzędzia muszą być obiektem JSON z tekstowymi kluczami.")
        properties = spec.parameters.get("properties", {})
        if set(arguments) - set(properties):
            raise ValueError("Narzędzie otrzymało nieznane argumenty.")
        missing = set(spec.parameters.get("required", ())) - set(arguments)
        if missing:
            raise ValueError(f"Brak wymaganych argumentów: {sorted(missing)}")
        for key, value in arguments.items():
            schema = properties[key]
            expected = schema.get("type")
            valid = (
                (expected == "string" and isinstance(value, str))
                or (expected == "integer" and isinstance(value, int) and not isinstance(value, bool))
                or (expected == "number" and isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value))
                or (expected == "boolean" and isinstance(value, bool))
                or (expected == "object" and isinstance(value, dict))
                or (expected == "array" and isinstance(value, list))
            )
            if not valid:
                raise ValueError(f"Nieprawidłowy typ argumentu: {key}")
            if expected in {"integer", "number"}:
                if "minimum" in schema and value < schema["minimum"]:
                    raise ValueError(f"Argument {key} jest poniżej minimum.")
                if "maximum" in schema and value > schema["maximum"]:
                    raise ValueError(f"Argument {key} przekracza maksimum.")

    def definitions(self) -> list[dict[str, Any]]:
        return [
            {"type": "function", "function": {
                "name": spec.name,
                "description": spec.description,
                "parameters": deepcopy(spec.parameters),
            }}
            for spec in self._specs if spec.enabled
        ]


DEFAULT_TOOL_REGISTRY = ToolRegistry()
