from collections.abc import Iterator, Mapping
from dataclasses import asdict, dataclass, field
import os
from pathlib import Path
import re
from typing import Any

import yaml

from pydag.agents.Agent import Agent
from pydag.services.datamodel.Registry import Registry
from pydag.services.datamodel.FormulaModels import Material


_MISSING = object()


@dataclass
class MaterialRegistry(Registry):
    
    material_sources : list[str] = field(default_factory=lambda: [os.path.dirname(__file__) + os.sep + "materials"], metadata={"description": "folders to load the material models from"})
        
    def __post_init__(self):
        self._materials : dict[str, Material] = {}
        self._material_data: dict[str, dict[str, Any]] = {}
        
    def _on_install(self, agent : Agent = None):
        fo : str
        for fo in self.material_sources:
            p : Path = Path(fo)
            for file in p.iterdir():
                if file.is_file():
                    if file.suffix == ".yaml" or file.suffix == ".yml":
                        m, data = MaterialRegistry._load_yaml_with_data(file.absolute())
                        self._materials[m.id] = m
                        self._material_data[m.id] = data
        
    def _on_start(self):
        return
    
    def _on_stop(self):
        return
    
    @staticmethod
    def _load_yaml(file_path : str) -> Material:
        return MaterialRegistry._load_yaml_with_data(file_path)[0]

    @staticmethod
    def _load_yaml_with_data(file_path: str) -> tuple[Material, dict[str, Any]]:
        with open(file_path, encoding="utf-8", mode="r") as f:
            data: dict[str, Any] = yaml.safe_load(f)
        material = Registry._dataclass_from_dict(Material, data)
        return material, data
    
    def materials(self) -> dict[str, Material]:
        """ 
        Returns a dictionary of all materials in the registry, where the keys are the material IDs and the values are the corresponding Material objects.
        """
        return self._materials

    def search(self, filter: str | None = None) -> list[Material]:
        """Return materials matching an OData-style filter expression.

        Supported operators are ``eq``, ``ne``, ``gt``, ``ge``, ``lt``,
        ``le``, ``and``, ``or``, and ``not``. String functions ``contains``,
        ``startswith``, and ``endswith`` are case-insensitive. Parentheses
        group boolean expressions, and dotted paths address nested YAML data.

        For example::

            registry.search(
                "contains(name, 'MnCr') and "
                "mechanical_properties.rho.value eq 7850"
            )

        An omitted or empty filter returns all registered materials.
        """
        if filter is None:
            return list(self._materials.values())
        if not isinstance(filter, str):
            raise TypeError("filter must be a string or None")
        if not filter.strip():
            return list(self._materials.values())

        expression = _ODataFilterParser(filter).parse()
        return [
            material
            for material_id, material in self._materials.items()
            if _evaluate_filter(expression, asdict(material))
        ]

class _ODataFilterParser:
    _token_pattern = re.compile(
        r"\s*(?:(?P<string>'(?:[^']|'')*')|"
        r"(?P<number>[+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?)|"
        r"(?P<identifier>[A-Za-z_][A-Za-z0-9_.-]*)|"
        r"(?P<left>\()|(?P<right>\))|(?P<comma>,))"
    )
    _comparison_operators = {"eq", "ne", "gt", "ge", "lt", "le"}
    _string_functions = {"contains", "startswith", "endswith"}

    def __init__(self, filter: str):
        self.tokens = self._tokenize(filter)
        self.position = 0

    def parse(self) -> tuple:
        expression = self._parse_or()
        if self._peek()[0] != "end":
            raise ValueError(f"Unexpected token {self._peek()[1]!r} in filter")
        return expression

    def _tokenize(self, filter: str) -> list[tuple[str, str]]:
        tokens = []
        position = 0
        while position < len(filter):
            if not filter[position:].strip():
                break
            match = self._token_pattern.match(filter, position)
            if match is None:
                raise ValueError(f"Invalid filter syntax at position {position}")
            kind = match.lastgroup
            if kind is None:
                raise ValueError(f"Invalid filter syntax at position {position}")
            tokens.append((kind, match.group(kind)))
            position = match.end()
        tokens.append(("end", ""))
        return tokens

    def _peek(self) -> tuple[str, str]:
        return self.tokens[self.position]

    def _take(self, kind: str | None = None) -> tuple[str, str]:
        token = self._peek()
        if kind is not None and token[0] != kind:
            raise ValueError(f"Expected {kind} in filter, got {token[1]!r}")
        self.position += 1
        return token

    def _keyword(self, word: str) -> bool:
        kind, value = self._peek()
        return kind == "identifier" and value.lower() == word

    def _parse_or(self) -> tuple:
        expression = self._parse_and()
        while self._keyword("or"):
            self._take()
            expression = ("or", expression, self._parse_and())
        return expression

    def _parse_and(self) -> tuple:
        expression = self._parse_not()
        while self._keyword("and"):
            self._take()
            expression = ("and", expression, self._parse_not())
        return expression

    def _parse_not(self) -> tuple:
        if self._keyword("not"):
            self._take()
            return ("not", self._parse_not())
        if self._peek()[0] == "left":
            self._take()
            expression = self._parse_or()
            self._take("right")
            return expression
        return self._parse_comparison()

    def _parse_comparison(self) -> tuple:
        left = self._parse_operand()
        if self._peek()[0] == "identifier":
            operator = self._peek()[1].lower()
            if operator in self._comparison_operators:
                self._take()
                return ("compare", operator, left, self._parse_operand())
        return ("truthy", left)

    def _parse_operand(self) -> tuple:
        kind, value = self._peek()
        if kind == "string":
            self._take()
            return ("literal", value[1:-1].replace("''", "'"))
        if kind == "number":
            self._take()
            number = float(value) if any(c in value for c in ".eE") else int(value)
            return ("literal", number)
        if kind != "identifier":
            raise ValueError(f"Expected a property or literal in filter, got {value!r}")

        self._take()
        keyword = value.lower()
        if keyword in {"true", "false", "null"}:
            return ("literal", {"true": True, "false": False, "null": None}[keyword])
        if self._peek()[0] == "left":
            if keyword not in self._string_functions:
                raise ValueError(f"Unsupported filter function {value!r}")
            self._take()
            first = self._parse_operand()
            self._take("comma")
            second = self._parse_operand()
            self._take("right")
            return ("function", keyword, first, second)
        return ("property", value.split("."))


def _read_filter_value(data: Any, parts: list[str]) -> Any:
    value = data
    for part in parts:
        if not isinstance(value, Mapping) or part not in value:
            return _MISSING
        value = value[part]
    return value


def _collection_values(value: Any) -> Iterator[Any]:
    if isinstance(value, Mapping):
        for item in value.values():
            yield from _collection_values(item)
    elif isinstance(value, (list, tuple, set)):
        for item in value:
            yield from _collection_values(item)
    else:
        yield value


def _evaluate_filter(expression: tuple, data: Mapping[str, Any]) -> Any:
    kind = expression[0]
    if kind == "literal":
        return expression[1]
    if kind == "property":
        return _read_filter_value(data, expression[1])
    if kind == "not":
        return not _evaluate_filter(expression[1], data)
    if kind == "and":
        return _evaluate_filter(expression[1], data) and _evaluate_filter(expression[2], data)
    if kind == "or":
        return _evaluate_filter(expression[1], data) or _evaluate_filter(expression[2], data)
    if kind == "truthy":
        value = _evaluate_filter(expression[1], data)
        return value is not _MISSING and bool(value)
    if kind == "function":
        _, function, left, right = expression
        value = _evaluate_filter(left, data)
        search_for = _evaluate_filter(right, data)
        if value is _MISSING or not isinstance(search_for, str):
            return False
        search_for = search_for.casefold()
        for item in _collection_values(value):
            if not isinstance(item, str):
                continue
            candidate = item.casefold()
            if (
                function == "contains" and search_for in candidate
                or function == "startswith" and candidate.startswith(search_for)
                or function == "endswith" and candidate.endswith(search_for)
            ):
                return True
        return False
    if kind == "compare":
        _, operator, left, right = expression
        left_value = _evaluate_filter(left, data)
        right_value = _evaluate_filter(right, data)
        if left_value is _MISSING or right_value is _MISSING:
            return False
        values = list(_collection_values(left_value))
        if operator == "eq":
            return any(value == right_value for value in values)
        if operator == "ne":
            return all(value != right_value for value in values)
        comparisons = {
            "gt": lambda value: value > right_value,
            "ge": lambda value: value >= right_value,
            "lt": lambda value: value < right_value,
            "le": lambda value: value <= right_value,
        }
        try:
            return any(comparisons[operator](value) for value in values)
        except TypeError as error:
            raise ValueError(
                f"Cannot apply '{operator}' to values of incompatible types"
            ) from error
    raise ValueError(f"Unsupported filter expression {kind!r}")
