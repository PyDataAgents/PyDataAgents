from dataclasses import fields, is_dataclass
import functools
import math
import operator
from urllib.parse import parse_qs
from odata_query import ast
from typing import Any, Union, get_args, get_origin
import mimetypes
import base64
import os
import numpy as np
from odata_query.grammar import ODataLexer, ODataParser
import pandas as pd
from loguru import logger 

ODATA_COMPARATORS = {
    ast.Eq: operator.eq,
    ast.NotEq: operator.ne,
    ast.Gt: operator.gt,
    ast.GtE: operator.ge,
    ast.Lt: operator.lt,
    ast.LtE: operator.le,
    ast.In: lambda a, b: a in b,
}

ODATA_ARITHMETICS = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
    ast.Mod: operator.mod,
}

ODATA_FUNCTIONS = {
    # String comparison
    "contains": lambda s, v: v in s,
    "startswith": lambda s, v: s.startswith(v),
    "endswith": lambda s, v: s.endswith(v),

    # String manipulation
    "tolower": lambda s: s.lower(),
    "toupper": lambda s: s.upper(),
    "trim": lambda s: s.strip(),
    "concat": lambda a, b: a + b,
    "substring": lambda s, start, length=None : s[start:] if length is None else s[start:start + length],

    # String information
    "length": len,
    "indexof": lambda s, v: s.find(v),

    # Mathematical functions
    "round": lambda v: math.floor(v + 0.5),
    "floor": math.floor,
    "ceiling": math.ceil,

    # Date and time functions
    "year": lambda v: v.year,
    "month": lambda v: v.month,
    "day": lambda v: v.day,
    "hour": lambda v: v.hour,
    "minute": lambda v: v.minute,
    "second": lambda v: v.second,
    "date": lambda v: v.date(),
    "time": lambda v: v.time()
}

class DataUtils:
    
    @staticmethod
    def dict_to_list(data : dict) -> list[dict]:
        """
        turns a column style dictionary data layout into a row style list of dictionaries

        Args:
            data (dict): dictionary with column style data content

        Returns:
            list[dict]: list of dictionaries (row-style)
        """
        if data is None:
            return None
        return [dict(zip(data.keys(), values)) for values in zip(*data.values())]
    
    @staticmethod
    def list_to_dict(data : list[dict], keys : list[str] = None) -> dict:
        """
        turns a row style data layout into a column style dictionary of lists
        Args:
            data (list): list of dictionaries

        Returns:
            dict: dictionary of lists
        """
        if data is None:
            return None
        if keys:
            return {key: [row[key] for row in data] for key in keys}
        else:
            return {key: [d[key] for d in data] for key in next(iter(data)).keys()}
    
    @staticmethod
    def force_numeric(value):
        """_attempty to convert the given value into an int or float

        Args:
            value (any): any object

        Returns:
            _type_: returns a numeric value if possible otherwise the original object
        """
        try:
            return int(value)
        except ValueError:
            try:
                return float(value)
            except ValueError:
                return value  # Keep as string if not numeric
            
    @staticmethod        
    def dict_to_ndarray(data: dict) -> np.ndarray:
        """
        Converts a dictionary to a NumPy ndarray.
        
        Args:
            data (dict): The input dictionary.
            
        Returns:
            np.ndarray: The converted NumPy ndarray.
        """
        return np.array(list(data.values()))

    @staticmethod
    def ndarray_to_dict(data: np.ndarray) -> dict:
        """
        Converts a NumPy ndarray to a dictionary.
        
        Args:
            data (np.ndarray): The input NumPy ndarray.
            
        Returns:
            dict: The converted dictionary.
        """
        if data.ndim == 1:
            return {"f0": data.tolist()}
        else:
            return {f"f{i}": data[i, :].tolist() for i in range(data.ndim)}
        
    @staticmethod
    def ndarray_to_list(data: np.ndarray, by_row : bool = False) -> list:
        """
        Converts a NumPy ndarray to a list.
        
        Args:
            data (np.ndarray): The input NumPy ndarray.
            
        Returns:
            list: The converted list.
        """
        if data.ndim > 1:            
            if data.ndim == 2:
                if by_row == False:
                    if data.shape[1] == 1:
                        return data.flatten().tolist()
            else:
                # TODO
                pass
        else:
            if by_row:
                # TODO
                pass
            else:        
                return data.tolist()
    
    @staticmethod    
    def list_to_ndarray(data : list) -> np.ndarray:
        """converts a list to a Numpy ndarray

        Args:
            data (list): list to convert

        Returns:
            np.ndarray: numpy array
        """
        return np.ndarray(data)
        
    @staticmethod
    def dataframe_to_dict(df : pd.DataFrame, by_row : bool = False) -> dict:
        if by_row:
            return df.to_dict(orient="records")  
        else:
            return df.to_dict(orient="list")
        
    @staticmethod
    def dict_to_dataframe(data : Union[list|dict], by_row : bool = False) -> pd.DataFrame:
        """converts list or dictionary data to a Pandas DataFrame

        Args:
            data (Union[list | dict]): list of dictionaries or dictionary
            by_row (bool, optional): specifies the form of the dictionary data, whether its row or column based. Defaults to False.

        Returns:
            pd.DataFrame: pd.DataFrame
        """
        if isinstance(data, list):
            df = df = pd.DataFrame.from_dict(data)
        else:
            if by_row:
                df = pd.DataFrame.from_dict(data, orient="index")
            else:
                df = pd.DataFrame.from_dict(data)
        return df
    
    @staticmethod
    def obj_to_dict(obj : Any, ignore_none : bool = True) -> dict:
        """ method recursively returns a nested dict structure of the entire obj

        Args:
            obj (Any): _description_    
            ignore_none (bool): if set to True, then properties / objects with 'None' value are ignored
                            
        Returns:
            dict: returns a dictionary
        """
        if isinstance(obj, dict):
            return {k: DataUtils.obj_to_dict(v) for k, v in obj.items()}
        elif isinstance(obj, list):
            return [DataUtils.obj_to_dict(item) for item in obj]
        elif hasattr(obj, "__dict__"):
            if ignore_none:
                return {k: DataUtils.obj_to_dict(v) for k, v in obj.__dict__.items() if not k.startswith("_") and not v is None}
            else:
                return {k: DataUtils.obj_to_dict(v) for k, v in obj.__dict__.items() if not k.startswith("_")}
        else:
            if ignore_none:
                if obj is not None:
                    return obj
                else:
                    return
    
    @staticmethod            
    def dict_to_obj(cls, data : dict) -> object:
        """ generate an object from dictionary, also attempting to recreate nested object hierarchies

        Args:
            cls (Any): class to create
            data (dict): serialized object data as dictionary

        Returns:
            object: object of cls
        """
        if not is_dataclass(cls):
            raise TypeError(f"{cls} is not a dataclass")

        kwargs = {}
        for field in fields(cls):
            value = data.get(field.name)
            if value is None:
                kwargs[field.name] = None
                continue

            field_type = field.type
            origin = get_origin(field_type)

            # Handle Optional
            if origin is Union:
                args = get_args(field_type)
                non_none = [arg for arg in args if arg is not type(None)]
                field_type = non_none[0]
                origin = get_origin(field_type)

            # Handle list of nested dataclasses
            if origin == list:
                inner_type = get_args(field_type)[0]
                kwargs[field.name] = [DataUtils.dict_to_obj(inner_type, item) if isinstance(item, dict) else item for item in value]

            # Nested dataclass
            elif is_dataclass(field_type) and isinstance(value, dict):
                kwargs[field.name] = DataUtils.dict_to_obj(field_type, value)

            else:
                kwargs[field.name] = value

        return cls(**kwargs)
        
    @staticmethod
    def file_to_base64(file_path: str) -> str:
        """Encodes an image file to a Base64 data URL."""
        if not os.path.isfile(file_path):
            logger.debug(f"File not found: {file_path}")
            return None
        mime_type, _ = mimetypes.guess_type(file_path)
        if mime_type is None:
            logger.debug(f"Could not determine MIME type for file: {file_path}")
            return None
        with open(file_path, "rb") as image_file:
            encoded_string = base64.b64encode(image_file.read()).decode("utf-8")
            data_url = f"data:{mime_type};base64,{encoded_string}"
            return data_url
    
    @staticmethod
    def serialize_dict(data : dict):
        """force all data or objects contained in `data` to be in serialized data structure.
        e.g. if numpy arrays are present they are converted to lists
        """
        for k, v in data.items():
            if isinstance(v, list):
                if len(v) > 0:
                    if isinstance(v[0], np.ndarray):
                        for i, item in enumerate(v):
                            v[i] = item.tolist()
            if isinstance(v, np.ndarray):
                data[k] = v.tolist()
        
        return data
    
    @staticmethod
    def is_numeric(value : Any) -> bool:
        """ checks whether given object is numeric by parsing to float

        Args:
            value (Any): any object

        Returns:
            bool: True/False
        """
        try:
            float(value)  # Try converting to float
            return True
        except ValueError:
            return False
    
    @staticmethod 
    def is_numeric_type(value : Any) -> bool:
        """ checks whether given `value` is of a numeric type (`int`  or `float`)

        Args:
            value (Any): any object

        Returns:
            bool: True/False
        """
        if isinstance(value, (int, float)):
            return True
        else:
            return False
        
    @staticmethod
    def replace_nan(data : dict[str, Any], nan_value : float = 0.0, posinf_value : float = 0.0, neginf_value : float = 0.0) -> dict:
        cleaned : dict[str, Any] = {}
        for k, v in data.items():
            arr = np.asarray(v)
            if not np.isfinite(arr).all():
                arr = np.nan_to_num(arr, nan=nan_value, posinf=posinf_value, neginf=neginf_value)
            cleaned[k] = arr.tolist() if not np.isscalar(arr) else list(arr)
        return cleaned

    @classmethod    
    def parse(cls, expression: str):
        lexer = ODataLexer()
        parser = ODataParser()

        return parser.parse(lexer.tokenize(expression))

    @classmethod
    def evaluate(cls, node, data: dict[str, Any]) -> Any:
        """ 
            evaluates a `ast` node based on the data input 
        """
        # Property access
        if isinstance(node, ast.Identifier):
            if len(node.namespace) > 0:
                return functools.reduce(operator.getitem, node.namespace, data)[node.name]
            else:
                return data[node.name]

        # Nested property access
        if isinstance(node, ast.Attribute):
            owner = cls.evaluate(node.owner, data)
            if owner is None:
                return None
            return owner[node.attr]

        # Comparison operators
        if isinstance(node, ast.Compare):
            left = cls.evaluate(node.left, data)
            right = cls.evaluate(node.right, data)
            comparator = type(node.comparator)
            if comparator in (ast.Eq, ast.NotEq, ast.In):
                return ODATA_COMPARATORS[comparator](left, right)
            if left is None or right is None:
                return False
            return ODATA_COMPARATORS[comparator](left, right)

        # Boolean operators
        if isinstance(node, ast.BoolOp):
            left = cls.evaluate(node.left, data)
            if isinstance(node.op, ast.And):
                if left is False:
                    return False
                right = cls.evaluate(node.right, data)
                if right is False:
                    return False
                if left is None or right is None:
                    return None
                return bool(left and right)

            if isinstance(node.op, ast.Or):
                if left is True:
                    return True
                right = cls.evaluate(node.right, data)
                if right is True:
                    return True
                if left is None or right is None:
                    return None
                return bool(left or right)

        # Unary operators
        if isinstance(node, ast.UnaryOp):
            value = cls.evaluate(node.operand, data)
            if value is None:
                return None
            if isinstance(node.op, ast.Not):
                return not value
            if isinstance(node.op, ast.USub):
                return -value
            
        # Arithmetic operators
        if isinstance(node, ast.BinOp):
            left = cls.evaluate(node.left, data)
            right = cls.evaluate(node.right, data)

            if left is None or right is None:
                return None

            return ODATA_ARITHMETICS[type(node.op)](left, right)

        # Function calls
        if isinstance(node, ast.Call):
            name = node.func.name.lower()

            if name not in ODATA_FUNCTIONS:
                raise NotImplementedError(
                    f"Unsupported OData function: {name}"
                )

            args = [
                cls.evaluate(arg, data)
                for arg in node.args
            ]

            if any(arg is None for arg in args):
                return None

            return ODATA_FUNCTIONS[name](*args)

        # Null literal
        if isinstance(node, ast.Null):
            return None

        # List literal (used by 'in')
        if isinstance(node, ast.List):
            return [
                cls.evaluate(item, data)
                for item in node.val
            ]

        # Other literals
        if isinstance(node, (
            ast.String,
            ast.Integer,
            ast.Float,
            ast.Boolean,
            ast.Date,
            ast.DateTime,
            ast.Time,
            ast.Duration,
            ast.GUID,
        )):
            return node.py_val

        raise NotImplementedError(
            f"Unsupported AST node: {type(node).__name__}"
        )

    @classmethod
    def matches(cls, data: dict[str, Any], expression: str) -> bool:
        tree = cls.parse(expression)
        return cls.evaluate(tree, data) is True
        
    @classmethod
    def filter(
        cls,
        data: dict[str, list[Any]],
        expression: str,
    ) -> dict[str, list[Any]]:

        tree = cls.parse(expression)
        rows = DataUtils.dict_to_list(data)

        rows = [
            row for row in rows
            if cls.evaluate(tree, row) is True
        ]

        return DataUtils.list_to_dict(rows, list(data.keys()))

    @classmethod
    def orderby(
        cls,
        rows: list[dict[str, Any]],
        expression: str,
    ) -> list[dict[str, Any]]:

        rows = list(rows)

        # Reverse order for stable multi-column sorting
        for item in reversed(expression.split(",")):
            parts = item.strip().split()

            if len(parts) not in (1, 2):
                raise ValueError(f"Invalid orderby: {item}")

            name = parts[0]
            direction = parts[1].lower() if len(parts) == 2 else "asc"

            if direction not in ("asc", "desc"):
                raise ValueError(f"Invalid direction: {direction}")

            tree = cls.parse(name)

            def sort_key(row):
                value = cls.evaluate(tree, row)
                return value is not None, value

            rows.sort(
                key=sort_key,
                reverse=direction == "desc",
            )

        return rows

    @classmethod
    def query(cls, data: dict[str, list[Any]], query: str) -> dict[str, list[Any]]:
        params = parse_qs(query.lstrip("?"))
        supported = {
            "$filter",
            "$select",
            "$orderby",
            "$top",
            "$skip",
        }
        unsupported = set(params) - supported

        if unsupported:
            raise NotImplementedError(
                f"Unsupported query options: {unsupported}"
            )

        filter_expr = params.get("$filter", [None])[0]
        select_expr = params.get("$select", [None])[0]
        orderby_expr = params.get("$orderby", [None])[0]
        top_expr = params.get("$top", [None])[0]
        skip_expr = params.get("$skip", [None])[0]

        keys = list(data.keys())
        rows = DataUtils.dict_to_list(data)

        # 1. Filter
        if filter_expr:
            tree = cls.parse(filter_expr)
            rows = [
                row for row in rows
                if cls.evaluate(tree, row) is True
            ]

        # 2. Sort
        if orderby_expr:
            rows = cls.orderby(rows, orderby_expr)

        # 3. Skip
        if skip_expr is not None:
            skip = int(skip_expr)
            if skip < 0:
                raise ValueError("$skip must be non-negative")
            rows = rows[skip:]

        # 4. Limit
        if top_expr is not None:
            top = int(top_expr)
            if top < 0:
                raise ValueError("$top must be non-negative")
            rows = rows[:top]

        # 5. Select
        if select_expr and select_expr != "*":
            keys = [
                key.strip()
                for key in select_expr.split(",")
            ]

            for key in keys:
                if key not in data:
                    raise KeyError(f"Unknown column: {key}")

        return DataUtils.list_to_dict(rows, keys)