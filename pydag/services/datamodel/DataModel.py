import ast
from dataclasses import Field, dataclass, field, fields
import inspect
from pathlib import Path
from typing import Any
import uuid
from loguru import logger
from nicegui import binding
import pandas as pd

from pydag.agents.Agent import Agent
from pydag.buffers.Buffer import Buffer
from pydag.utils.DataUtils import DataUtils
from pydag.utils.ClassUtils import ClassUtils

@dataclass
class DataModel():
    """ base class for data models, which are used to define computational methods, as well as the properties of the model itself.
    The data model can be used to build physics based models, data models for web ui, cad configurators and more ... 
    For the UI generation, the following metadata properties are used:
    - `description`: description text of the variable 
    - `hidden`: if set to true, the variable will not be included in the data export `to_dict`
    - `unit`: defines the unit of the property, e.g. m, kg, s, etc.
    - `unit_description`: defines additional description for the unit, will be displayed as tooltip for the unit display
    - `ui_type`: defines the type of the UI element to be used for this property, e.g. table, plot, dropdown, slider, image etc.
    - `ui_options`: defines the options for the UI element specified by `ui_type`, e.g. for dropdowns, the options to be displayed or image widths and heights for images
    - `ui_group`: defines the group number for the UI element in order to group them with other properties in a expandable section in the frontend
    - `ui_order`: defines the order of the UI element in the frontend, lower numbers are displayed first
    - `ui_column`: defines the column number (0-index based) of the UI element in the frontend, if the frontend supports multiple columns, this can be used to display properties side by side
    - `ui_label`: defines the label to be used for the UI element in the frontend, if not set, the property name is used as label
    
    the following options are available for `ui_options` based on `ui_type`:
    
    **table**
    - `columns`: dict[str, str] containing name/id of the column as key and a descriptive label as value
    
    **image**
    - `width`: specifies the width of an image in css format
    - `height`: specifies the height of an image in css format
    
    **video**
    - `style`: specifies a CSS based style option for the video element, e.g. "style": "width:100%; aspect-ratio:16/9;"
    - `controls`: true/false for the display of video controls
    - `autoplay`: true/false for automatically playing the video on page load
    - `loop`: true/false for playing the video in a loop
    
    **audio**
    - `controls`: true/false for the display of video controls
    - `autoplay`: true/false for automatically playing the video on page load
    - `loop`: true/false for playing the video in a loop
        
    
    **select**
    - `ui_options`: is used to specify the select options, e.g. "ui_options": ["A", "B", "C"] or "ui_options": {"a": "A", "b": "B"}
    
    **slider**
    
    **plot**
    
    """
    
    model_path : str = field(default=None, metadata={"description": "path to the model script", "hidden": True})
    model_id : str = field(default_factory=lambda: str(uuid.uuid4()), metadata={"description": "unique model id in UUID schema", "hidden": False})
    alias : str = field(default=None, metadata={"description": "short name of the model, must not be unique across sessions, but within sessions", "hidden": False})
    version : str = field(default=None, metadata={"description": "version of the model", "hidden": False})
    language : str = field(default=None, metadata={"description": "language code, in order to select language corresponding outputs", "hidden": False})
    
    @staticmethod
    def from_file(file_path : str) -> 'DataModel':
        p : Path = Path(file_path)
        if not p.exists():
            raise FileNotFoundError(f"file '{file_path}' does not exist")
        else:
            path = p.parent
            filename = p.name
            extension = p.suffix
            cls = ClassUtils.load_class(file_path, filename.replace(extension, ""))            
            model : DataModel = cls(model_path=file_path)
            return model
    
    def __post_init__(self):
        self._methods: dict = {}
        self._method_arguments: dict = {}
        self._method_input_vars: dict = {}
        self._method_output_vars: dict = {}
        self._model_input_vars: dict = {}
        self._model_output_vars: dict = {}
        if self.alias is None:
            self.alias = self.__class__.__name__
        if self.model_path is None:
            self.model_path = str(Path(inspect.getfile(type(self))).resolve())
        self._find_method_vars()
        self._find_methods()
        
    def set_property(self, property_name : str, value : Any):
        """ sets the property specified by `property_name` to the given `value`

        Args:
            property_name (str): name of the property
            value (Any): any given value that conforms with the property datatype
        """
        if self.has_property(property_name):
            setattr(self, property_name, value)
        else:
            logger.error(f"no property '{property_name}' in {self.__class__.__name__}")

    def set_properties(self, property_value_pairs : dict[str, Any]):
        for k, v in property_value_pairs.items():
            self.set_property(k, v)
    
    def has_property(self, property_name) -> bool:
        if hasattr(self, property_name):
            return True
        else:
            return False
    
    def has_value(self, property_name : str) -> bool:
        """ checks whether a property has a proper value != None
        
        Args:
            property_name (str): name of the property to check

        Returns:
            bool: True/False
        """
        if getattr(self, property_name) is not None:
            return True
        else:
            return False
    
    def get_value(self, property_name : str) -> Any:
        """ returns the value of the specified `property_name`
        
        Args:
            property_name (str): name of the property to return
            
        Returns:
            Any: the value of the property
        
        """
        if self.has_property(property_name):
            return getattr(self, property_name)
        else:
            logger.error(f"no property '{property_name}' in {self.__class__.__name__}")
            return None
            
    def to_dict(self, with_hidden : bool = False) -> dict:
        """
        returns the data model as dictionary, None values are ignored    

        Args:
            with_hidden (bool, optional): ignores the hidden fields. Defaults to False.

        Returns:
            dict: returns a dictionary
        """
        result = {}
        for f in fields(self):
            # check if hidden
            is_hidden = f.metadata.get("hidden", False)
            if not with_hidden and is_hidden:
                continue
            v = getattr(self, f.name)
            if v is not None:
                result[f.name] = v
        return result
    
    def get_model_class(self) -> str:
        """
            Get the fully qualified class name of the model.
            This method returns the complete module path and class name of the current 
            instance, which can be used for serialization, logging, or dynamic class 
            instantiation.
                str: The fully qualified class name in the format 'module.ClassName'.
                    For example: 'pydag.services.datamodel.DataModel.DataModel'
            
            Returns:
                str: fully qualified class name
        """
        return f"{self.__class__.__module__}.{self.__class__.__qualname__}"
    
    def updates(self, agent : Agent, property_value_pairs : dict):
        """
        runs all methods over and over again until there is no more updates based on current available model values
        for the given `property_value_pairs`
        """
        self.set_properties(property_value_pairs)
        last_success_methods = 0
        success_methods = self.run_methods(agent, list(property_value_pairs.keys()))
        # run as long as the number of methods being run successful increases or all methods were run
        while success_methods > last_success_methods and success_methods is not len(self._methods):
            last_success_methods = success_methods
            success_methods = self.run_methods(agent, list(property_value_pairs.keys()))

    def update(self, agent : Agent, property_name : str, value : Any):
        """ 
        runs all methods over and over again until there is no more updates based on current available model values
        for the given `property_name` and `value`
        """
        self.updates(agent, {property_name: value})

    def lookup_table(self, table_name : str, agent : Agent) -> pd.DataFrame:
        buf : Buffer = agent.get_buffer(table_name)
        if  buf:
            df = DataUtils.dict_to_dataframe(buf.data())
            return df    
        else:
            return None

    def run_methods(self, agent : Agent, blocked_vars : set = None) -> int:
        """ runs all methods once and returns how many were executed based on data model values availability
        """
        if blocked_vars is None:
            blocked_vars = set()
        m : int = 0
        for name, method in self._methods.items():
            if name in self._method_input_vars:
                input_vars = self._method_input_vars[name]
                method_ready : bool = True
                # check if method is ready based on set inputs
                for input_var in input_vars:
                    if not self.has_value(input_var):
                        method_ready = False
                        break
                for blocked_var in blocked_vars:
                    if blocked_var in self._method_output_vars[name]:
                        method_ready = False
                if method_ready:
                    if self._method_arguments[name] > 1:
                        method(self, agent)
                    else:
                        method(self)
                    m = m + 1
        return m 
    
    def get_input_variables(self) -> dict[str, str]:
            return self._model_input_vars
    
    def get_output_variables(self) -> dict[str, str]:
        return self._model_output_vars
    
    def _find_method_vars(self):
        script_path = Path(self.model_path).resolve()
        source_code = script_path.read_text(encoding="utf-8")
        # Parse file into AST
        tree = ast.parse(source_code)
        
        # collect all method inputs and outputs
        visitor1 = DataModelReadAccessVisitor()
        visitor1.visit(tree)
        read_vars : dict = visitor1.read_accesses
        visitor2 = DataModelWriteAccessVisitor()
        visitor2.visit(tree)
        write_vars : dict = visitor2.write_accesses
        all_vars = set()
        for key, wv in write_vars.items():
            all_vars.update(wv)
            if key in read_vars:
                rv : list = read_vars[key]                
                all_vars.update(rv)
                for v in wv:
                    if v in rv:
                        rv.remove(v)
                read_vars[key] = rv               
        self._method_input_vars = read_vars
        self._method_output_vars = write_vars
        
        # collect all input and output model variables
        out_vars : set
        for k, out_vars in write_vars.items():
            for ov in out_vars:
                self._model_output_vars.update({ov: ov})
        input_vars : set
        for k, input_vars in read_vars.items():
            for iv in input_vars:
                if iv not in self._model_output_vars:
                    self._model_input_vars.update({iv: iv})
                    
        # collect special input/output variables:
        field : Field
        for field in fields(self.__class__):
            ut = field.metadata.get("ui_type", None)
            if ut:
                match ut:
                    case "image":
                        self._model_output_vars.update({field.name: field.name})
                    case "video":
                        self._model_output_vars.update({field.name: field.name})
                    case "audio":
                        self._model_output_vars.update({field.name: field.name})
                    case "file":
                        self._model_input_vars.update({field.name: field.name})
            
        # validate if method properties exist in model properties
        #data_model = ClassUtils.load_instance(self.model_path, self.model_name)
        self._validate_properties(all_vars)

    def _find_methods(self):
        # does not keep order of appearance in class
        #methods = inspect.getmembers(self.__class__, predicate=inspect.isfunction) 
        
        #] # does not respect parent classes
        #methods = [
        #    (name, method)
        #    for name, method in vars(self.__class__).items()
        #    if inspect.isfunction(method)
        
        # keeps order and inspects parent classes
        methods = []
        for cls in reversed(self.__class__.__mro__):
            methods.extend(
                (name, method)
                for name, method in vars(cls).items()
                if inspect.isfunction(method)
            ) 
        self._methods = dict()
        for name, method in methods:
            # skip methods of base DataModel class
            defining_class = next(
                (base for base in self.__class__.__mro__ if base.__dict__.get(name) is method),
                None,
            )
            if defining_class is None or defining_class is DataModel:
                continue
            # skip methods starting with __
            if name.startswith("__"):
                continue
            sig = inspect.signature(method)
            params = sig.parameters
            num_args = len([
                p for p in params.values()
                if p.kind in (p.POSITIONAL_ONLY, p.POSITIONAL_OR_KEYWORD) and p.default == p.empty
            ])
            method_name = f"{defining_class.__name__}.{name}"
            self._methods[method_name] = method
            self._method_arguments[method_name] = num_args

    def _validate_properties(self, properties : set):
        for prop in properties:
            if not self.has_property(prop):
                raise KeyError(f"the script calls a property '{prop}', that does not exist in the model")

    @staticmethod
    def make_bindable_property(instance, name, on_change=None):
        cls = type(instance)
        value = getattr(instance, name)
        descriptor = binding.BindableProperty(on_change=on_change)
        setattr(cls, name, descriptor)
        descriptor.__set_name__(cls, name)
        setattr(instance, name, value)
    
class DataModelReadAccessVisitor(ast.NodeVisitor):
    def __init__(self):
        self.read_accesses = {}   # function_name -> set of property names
        self.current_func = None
        self.current_class = None

    def visit_ClassDef(self, node):
        # Enter the class
        previous_class = self.current_class
        self.current_class = node.name
        self.generic_visit(node)
        self.current_class = previous_class  # restore previous class after leaving

    def visit_FunctionDef(self, node):
         # Only track methods inside a class
        if self.current_class is None:
            return
        # track which function we are in
        qualified_name = f"{self.current_class}.{node.name}"
        self.current_func = qualified_name
        self.read_accesses[qualified_name] = set()
        self.generic_visit(node)
        self.current_func = None

    def visit_Attribute(self, node):
        # check for "dm.something"
        if isinstance(node.value, ast.Name) and node.value.id == "self":
            # Are we inside a store (= assignment target) or a read?
            if not isinstance(getattr(node, "ctx", None), ast.Store):
                if self.current_func:
                    self.read_accesses[self.current_func].add(node.attr)
        self.generic_visit(node)

    def visit_Call(self, node):
        if (
            isinstance(node.func, ast.Attribute)
            and isinstance(node.func.value, ast.Name)
            and node.func.value.id == "self"
        ):
            for arg in node.args:
                self.visit(arg)
            for keyword in node.keywords:
                self.visit(keyword.value)
            return
        self.generic_visit(node)

class DataModelWriteAccessVisitor(ast.NodeVisitor):
    def __init__(self):
        self.write_accesses = {}   # function_name -> set of property names
        self.current_func = None
        self.current_class = None
    
    def visit_ClassDef(self, node):
        # Enter the class
        previous_class = self.current_class
        self.current_class = node.name
        self.generic_visit(node)
        self.current_class = previous_class  # restore previous class after leaving 

    def visit_FunctionDef(self, node):
        if self.current_class is None:
            return
        # Track the current function (with class)
        qualified_name = f"{self.current_class}.{node.name}"
        self.current_func = qualified_name
        self.write_accesses[qualified_name] = set()
        self.generic_visit(node)
        self.current_func = None

    def visit_Attribute(self, node):
        # check for "dm.something"
        if isinstance(node.value, ast.Name) and node.value.id == "self":
            # Are we inside a store (= assignment target) or a read?
            if isinstance(getattr(node, "ctx", None), ast.Store):
                if self.current_func:
                    self.write_accesses[self.current_func].add(node.attr)
        self.generic_visit(node)