import json
import operator
from dataclasses import dataclass, field
from typing import Any, Callable, ClassVar

from ..BufferNode import BufferNode
from ..Node import Node
from ..NodeException import NodeException
from ..Transition import Transition


@dataclass
class IfElseTransition(BufferNode, Transition):
    """Route one parent-data payload to one of two children in ``SFCService``.

    Children are ordered true first, false second. A JSONPath selects values
    from the column-oriented parent data; ``match_mode`` combines comparisons.
    Both outcomes return True from ``check()`` so the chosen branch advances.
    Requires the optional ``jsonpath-ng`` package at installation.
    """

    json_path: str = field(default="$", metadata={"description": "JSONPath selecting values from parent data"})
    condition: str = field(default="exists", metadata={"description": "equals, not_equals, greater_than, greater_or_equal, less_than, less_or_equal, contains, exists, is_null, or is_not_null"})
    value: Any = field(default=None, metadata={"description": "JSON value compared with each JSONPath match"})
    match_mode: str = field(default="any", metadata={"description": "combine JSONPath comparisons using any or all; no matches always selects false"})

    _COMPARISONS: ClassVar[dict[str, Callable[[Any, Any], bool]]] = {
        "equals": operator.eq,
        "not_equals": operator.ne,
        "greater_than": operator.gt,
        "greater_or_equal": operator.ge,
        "less_than": operator.lt,
        "less_or_equal": operator.le,
        "contains": operator.contains,
    }
    _UNARY_CONDITIONS: ClassVar[set[str]] = {"exists", "is_null", "is_not_null"}

    def __post_init__(self) -> None:
        super().__post_init__()
        self._query = None
        self._selected_child: Node | None = None
        self._comparison_value = None

    @staticmethod
    def _json_copy(value: Any) -> Any:
        """Detach JSON-compatible data, preserving Python's NaN/Inf values."""
        try:
            return json.loads(json.dumps(value))
        except (TypeError, ValueError, OverflowError) as exc:
            raise NodeException("IfElseTransition requires JSON serializable data") from exc

    def _validate_children(self) -> None:
        children = self.get_children()
        if len(children) != 2 or children[0].id == children[1].id:
            raise NodeException("IfElseTransition requires exactly two distinct children, true first and false second")

    def _on_install(self, agent=None) -> None:
        self._query = None
        self._selected_child = None
        self._validate_children()
        if not isinstance(self.condition, str) or self.condition not in self._COMPARISONS.keys() | self._UNARY_CONDITIONS:
            raise NodeException("Unsupported IfElseTransition condition")
        if self.match_mode not in ("any", "all"):
            raise NodeException("match_mode must be 'any' or 'all'")
        if not isinstance(self.json_path, str) or not self.json_path.strip():
            raise NodeException("json_path must be a non-empty JSONPath string")
        self._comparison_value = (
            None if self.condition in self._UNARY_CONDITIONS else self._json_copy(self.value)
        )
        try:
            from jsonpath_ng.ext import parse
            from jsonpath_ng.exceptions import JsonPathLexerError, JsonPathParserError
        except ImportError as exc:
            raise NodeException("IfElseTransition requires jsonpath-ng; install pydag[iiot] or jsonpath-ng") from exc
        try:
            query = parse(self.json_path)
        except (ValueError, TypeError, JsonPathLexerError, JsonPathParserError) as exc:
            raise NodeException("Invalid IfElseTransition json_path") from exc
        super()._on_install(agent)
        self._query = query

    def _on_uninstall(self, agent=None) -> None:
        self._query = None
        self._selected_child = None
        self._comparison_value = None
        super()._on_uninstall(agent)

    def _matches(self, value: Any) -> bool:
        if self.condition == "exists":
            return True
        if self.condition == "is_null":
            return value is None
        if self.condition == "is_not_null":
            return value is not None
        return self._COMPARISONS[self.condition](value, self._comparison_value)

    def _on_check(self) -> bool:
        self._selected_child = None
        if self._query is None:
            raise NodeException("IfElseTransition is not installed")
        self._validate_children()
        payload = self._json_copy(self.get_parent_data())
        try:
            matches = self._query.find(payload)
            results = [self._matches(match.value) for match in matches]
        except (TypeError, ValueError, KeyError, IndexError, AttributeError) as exc:
            raise NodeException("IfElseTransition could not evaluate the condition against parent data") from exc
        selected = bool(results) and (any(results) if self.match_mode == "any" else all(results))
        self.get_buffer().clear()
        self.add_data(payload)
        self._selected_child = self.get_children()[0 if selected else 1]
        return True

    def get_next_children(self) -> list[Node]:
        """Return only the selected child, or no children before evaluation."""
        return [] if self._selected_child is None else [self._selected_child]
