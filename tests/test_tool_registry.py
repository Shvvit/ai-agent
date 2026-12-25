from __future__ import annotations

import pytest

from agents.base import BaseAgent, UnconfiguredModel
from tools.file_manager import FileManager
from tools.registry import DEFAULT_TOOL_REGISTRY, ToolRegistry, ToolSpec
from tools.test_runner import TestRunner
from tools.tool_executor import ToolExecutor


def test_default_registry_is_the_single_source_for_model_tool_definitions():
    definitions = BaseAgent(model=UnconfiguredModel())._tool_definitions()
    assert [item["function"]["name"] for item in definitions] == [
        "list_files", "read_file", "write_file", "validate_python_syntax", "validate_static_html"
    ]
    assert len(DEFAULT_TOOL_REGISTRY.list_tools()) == 5


def test_registry_rejects_duplicate_names_and_invalid_schemas():
    spec = ToolSpec("sample", "Sample", {"type": "object", "properties": {}})
    with pytest.raises(ValueError, match="unikalne"):
        ToolRegistry((spec, spec))
    with pytest.raises(ValueError, match="obiektem JSON"):
        ToolRegistry((ToolSpec("bad", "Bad", {"type": "string"}),))
    with pytest.raises(ValueError, match="required"):
        ToolRegistry((ToolSpec("bad_required", "Bad", {"type": "object", "properties": {}, "required": ["missing"]}),))
    with pytest.raises(ValueError, match="dodatkowe argumenty"):
        ToolRegistry((ToolSpec("bad_extra", "Bad", {"type": "object", "properties": {}, "additionalProperties": True}),))
    with pytest.raises(ValueError, match="schemat pola"):
        ToolRegistry((ToolSpec("bad_field", "Bad", {"type": "object", "properties": {"x": "not-a-schema"}}),))


def test_registry_does_not_expose_mutable_internal_schema():
    spec = DEFAULT_TOOL_REGISTRY.get("read_file")
    spec.parameters["properties"]["path"]["type"] = "integer"
    assert DEFAULT_TOOL_REGISTRY.get("read_file").parameters["properties"]["path"]["type"] == "string"


def test_executor_rejects_unknown_disabled_and_internal_tools(tmp_path):
    files = FileManager(tmp_path / "workspace")
    runner = TestRunner(workspace=files.workspace)
    disabled = ToolRegistry((ToolSpec("read_file", "Read", {"type": "object", "properties": {"path": {"type": "string"}}, "required": ["path"]}, enabled=False),))
    executor = ToolExecutor(file_manager=files, test_runner=runner, registry=disabled)
    with pytest.raises(PermissionError, match="wyłączone"):
        executor.execute("read_file", {"path": "file.txt"})
    with pytest.raises(PermissionError, match="run_python"):
        executor.execute("run_python", {"path": "file.py"})
    with pytest.raises(ValueError, match="Nieznane narzędzie"):
        executor.execute("unlisted", {})


def test_executor_rejects_extra_and_missing_arguments(tmp_path):
    files = FileManager(tmp_path / "workspace")
    executor = ToolExecutor(file_manager=files, test_runner=TestRunner(workspace=files.workspace))
    with pytest.raises(ValueError, match="nieznane argumenty"):
        executor.execute("read_file", {"path": "a.txt", "secret": True})
    with pytest.raises(ValueError, match="Brak wymaganych"):
        executor.execute("read_file", {})


def test_executor_rejects_unavailable_internal_run_python_even_if_model_guesses_it(tmp_path):
    executor = ToolExecutor(file_manager=FileManager(tmp_path / "workspace"))
    with pytest.raises(PermissionError, match="run_python"):
        executor.execute("run_python", {"path": "anything.py"})


def test_registry_validates_argument_types_and_numeric_bounds():
    files = FileManager(".")
    executor = ToolExecutor(file_manager=files)
    with pytest.raises(ValueError, match="typ argumentu"):
        executor.execute("list_files", {"path": ".", "limit": True})
    with pytest.raises(ValueError, match="minimum"):
        executor.execute("list_files", {"path": ".", "limit": 0})
    with pytest.raises(ValueError, match="maksimum"):
        executor.execute("list_files", {"path": ".", "limit": 201})


def test_numeric_tool_arguments_reject_non_finite_values():
    registry = ToolRegistry((ToolSpec("number_check", "Number", {"type": "object", "properties": {"value": {"type": "number"}}, "required": ["value"]}),))
    with pytest.raises(ValueError, match="typ argumentu"):
        registry.validate_arguments("number_check", {"value": float("nan")})


def test_registry_supports_an_explicit_tool_free_agent():
    registry = ToolRegistry(())
    assert registry.list_tools() == ()
    assert registry.definitions() == []
