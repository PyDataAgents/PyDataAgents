import json
import operator
from dataclasses import dataclass, field
from typing import Any, Callable, ClassVar

from ...utils.DataUtils import DataUtils
from ..BufferNode import BufferNode
from ..NodeException import NodeException
from ..Transition import Transition


@dataclass
class IfTransition(BufferNode, Transition):
    """Forward parent rows matching a declarative JSONPath condition.

    JSONPath operates on each row, for example ``$.temperature``. A completed
    check replaces the output with all matching rows and returns whether any
    matched. Requires ``jsonpath-ng`` at installation; no code is evaluated.
    """

    json_path: str = field(default="$", metadata={"description": "JSONPath selecting values from each parent row"})
    condition: str = field(default="exists", metadata={"description": "equals, not_equals, greater_than, greater_or_equal, less_than, less_or_equal, contains, exists, is_null, or is_not_null"})
    value: Any = field(default=None, metadata={"description": "JSON value compared with each JSONPath match"})
    match_mode: str = field(default="any", metadata={"description": "combine JSONPath comparisons using any or all; no matches always evaluates false"})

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
        self._comparison_value = None

    def _json_copy(self, value: Any) -> Any:
        """Detach JSON-compatible data, preserving Python's NaN/Inf values."""
        try:
            return json.loads(json.dumps(value))
        except (TypeError, ValueError, OverflowError) as exc:
            raise NodeException(f"{self.__class__.__name__} requires JSON serializable data") from exc

    def _on_install(self, agent=None) -> None:
        self._query = None
        if not isinstance(self.condition, str) or self.condition not in self._COMPARISONS.keys() | self._UNARY_CONDITIONS:
            raise NodeException(f"Unsupported {self.__class__.__name__} condition")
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
            raise NodeException(f"{self.__class__.__name__} requires jsonpath-ng; install pydag[iiot] or jsonpath-ng") from exc
        try:
            query = parse(self.json_path)
        except (ValueError, TypeError, JsonPathLexerError, JsonPathParserError) as exc:
            raise NodeException(f"Invalid {self.__class__.__name__} json_path") from exc
        super()._on_install(agent)
        self._query = query

    def _on_uninstall(self, agent=None) -> None:
        self._query = None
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

    def _evaluate(self, payload: Any) -> bool:
        if self._query is None:
            raise NodeException(f"{self.__class__.__name__} is not installed")
        try:
            results = [self._matches(match.value) for match in self._query.find(payload)]
        except (TypeError, ValueError, KeyError, IndexError, AttributeError) as exc:
            raise NodeException(f"{self.__class__.__name__} could not evaluate the condition against parent data") from exc
        return bool(results) and (any(results) if self.match_mode == "any" else all(results))

    def _on_check(self) -> bool:
        if self._query is None:
            raise NodeException(f"{self.__class__.__name__} is not installed")
        rows = self._json_copy(self.get_parent_data(by_rows=True))
        matching = [row for row in rows if self._evaluate(row)]
        self.get_buffer().clear()
        if matching:
            self.add_data(DataUtils.list_to_dict(matching))
        return bool(matching)
