from dataclasses import dataclass, fields, is_dataclass
from typing import get_args, get_origin, get_type_hints

from pydag.services.Service import Service


@dataclass
class Registry(Service):
    """
    Registry is a service that manages a collection of items, allowing for
    registration, retrieval, and listing of items. It serves as a base class
    for more specific registries like FormulaRegistry and MaterialRegistry.
    """
    
    @staticmethod
    def _dataclass_from_dict(clazz, data : dict):
        type_hints = get_type_hints(clazz)
        kwargs = {}
        for f in fields(clazz):
            if f.name not in data:
                continue
            value = data[f.name]
            field_type = type_hints.get(f.name, f.type)
            kwargs[f.name] = Registry._convert_value(field_type, value)
        return clazz(**kwargs)
    
    @staticmethod
    def _convert_value(field_type, value):
        origin = get_origin(field_type)
        args = get_args(field_type) 

        if origin is list:
            element_type = args[0]
            return [
                Registry._convert_value(element_type, item)
                for item in value
            ]

        if origin is dict:
            key_type, value_type = args

            return {
                Registry._convert_value(key_type, k):
                Registry._convert_value(value_type, v)
                for k, v in value.items()
            }

        if isinstance(value, dict) and is_dataclass(field_type):
            return Registry._dataclass_from_dict(field_type, value)
           
        return value 