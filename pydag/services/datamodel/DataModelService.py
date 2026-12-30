import ast
import inspect
from pathlib import Path
from dataclasses import Field, dataclass, field, fields
import threading
from typing import TYPE_CHECKING, Any
import uuid
import pandas as pd
import time
import asyncio


from pydag.buffers.Buffer import Buffer
from pydag.utils.ClassUtils import ClassUtils
from pydag.services.ServiceException import ServiceException
from pydag.utils.FileUtils import FileUtils
from pydag.agents.Agent import Agent
from pydag.services.Service import Service
from pydag.services.datamodel.DataModel import DataModel

class DataModelSession():
    
    def __init__(self):
        self._timestamp : float = time.time_ns()
        self._models : dict[str, DataModel] = dict()
    
    def get_timestamp(self) -> float:
        return self._timestamp
    
    def get_model_ids(self) -> set[str]:
        return self._models.keys()
    
    def get_model(self, model_id : str) -> DataModel:
        if model_id in self._models:
            return self._models[model_id]
        else:
            return None
        
    def add_model(self, model : DataModel) -> str:
        self._models[model.model_id] = model
        return model.model_id

@dataclass
class DataModelService(Service):
    """ `Service` that enables modeling of data, in terms of script based computations on complex data relationships (e.g. to model machine elements or similar)
    <br>Model execution / model handler
    this file aggregates a chain of method calls, depending on the dependencies of the methods on dataclass variables.
    This means that only those methods are executed whose variables have changed.
    The model handler also registers variable inputs (from outside) and method outputs and then initiates the execution of methods accordingly.
    <br>
    <br>Example of a model file:
    ```python
    import pandas as pd
    from pydag.services.datamodel.DataModel import DataModel
    
    @dataclass
    class SimpleDataModel(DataModel):
    
        a : float = field(default=None, metadata={"description": "variable 1"})
        b : float = field(default=None, metadata={"description": "variable 2"})
        c : float = field(default=None, metadata={"description": "variable 3", "hidden": True})
        t : str = field(default=None, metadata={"description": "text variable 1", "hidden": True})
    
        def method1(self):
            self.b = self.a * 2 + 10.0
            self.c = self.a + self.c
        
        def method2(self):
            self.t = f"Hello World {self.c}"
        
        def method3(self, dms : DataModelService):
            df = dms.lookup_table('NAME_OF_TABLE')
            values = df.query(f"COL1 > 30 and COL2 <= {self.a}")
            self.value = values["COL1"].to_list()[0]    
    
    ```
    
    <br>The model files always have to inherit from `DataModel`, they are `dataclasses` and all properties should be introduced as `fields`.
    <br>
    <br>As an additional argument to `DataModel` methods the argument `dms` of type `DataModelService` can be passed, which allows acces to the lookup-tables via dms.lookup_store([Name of the table]) with Pandas Dataframes can be provided in order to lookup values based on model variables
    """
    
    model_path : str = field(default=None, metadata={"description": "path of the model.py file"})
    model_name : str = field(default=None, metadata={"description": "name of the class to load from the model.py file"})
        
    def __post_init__(self):
        super().__post_init__()
        self._sessions : dict[str, DataModelSession] = dict()
        self._session_locks : dict[str, threading.Lock] = dict()
        self._model_class : type = None
        self._methods : dict = None
        self._method_input_vars : dict[str, list[str]] = None
        self._method_output_vars : dict[str, list[str]] = None        
        self._method_arguments : dict[str, int] = {}
        self._model_input_vars : dict[str, str] = dict()
        self._model_output_vars : dict[str, str] = dict()
    
    def set_model(self, model_class : type):
        """ sets the model class for this service, this method can be used instead of specifying `model_path` and `model_name`

        Args:
            model_class (type): class of a DataModel
        """
        self._model_class = model_class
        file_path = inspect.getfile(self._model_class)
        self.model_name = self._model_class.__name__
        self.model_path = file_path
        
        
    def _on_install(self, agent : Agent = None):
        super()._on_install(agent)
        self._find_model_class()
        self._find_methods()
        self._find_method_vars()

    def _on_start(self):
        return

    def _on_stop(self):
        return

    def create_session(self, session_id : str = None) -> str:
        if not session_id:
            session_id = str(uuid.uuid4())
        self._sessions[session_id] = DataModelSession()
        self._session_locks[session_id] = asyncio.Lock()
        return session_id
    
    def get_sessions(self) -> dict[str, int]:
        s = dict()
        for key, session in self._sessions.items():
            s[key] = len(session.get_model_ids())
        return s
    
    async def updates(self, session_id : str, model_id : str, property_value_pairs : dict):
        """
        runs all methods over and over again until there is no more updates based on current available model values
        for the given `property_value_pairs`
        """
        lock = self._session_locks[session_id]
        
        async with lock:
            session : DataModelSession = self._sessions[session_id]
            model : DataModel = session.get_model(model_id)
            if not model:
                # create a new empty model
                model = self._model_class()
                #model = ClassUtils.load_instance(self.model_path, self.model_name)
                model.model_id = model_id
                session.add_model(model)
            
            model.set_properties(property_value_pairs)
            last_success_methods = 0
            success_methods = self._run_methods(model, list(property_value_pairs.keys()))
            # run as long as the number of methods being run successful increases or all methods were run
            while success_methods > last_success_methods and success_methods is not len(self._methods):
                last_success_methods = success_methods
                success_methods = self._run_methods(model, list(property_value_pairs.keys()))

    async def update(self, session_id : str, model_id : str, property_name : str, value : Any):
        """ 
        runs all methods over and over again until there is no more updates based on current available model values
        for the given `property_name` and `value`
        """
        await self.updates(session_id, model_id, {property_name: value})

    def lookup_table(self, table_name : str) -> pd.DataFrame:
        buf : Buffer = self._agent.get_buffer(table_name)
        if  buf:
            df = pd.DataFrame(buf.data())
            return df    
        else:
            return None

    def _run_methods(self, data_model : DataModel, blocked_vars : str = None) -> int:
        """ runs all methods once and returns how many were executed based on data model values availability
        """
        m : int = 0
        for name, method in self._methods.items():
            if name in self._method_input_vars:
                input_vars = self._method_input_vars[name]
                method_ready : bool = True
                # check if method is ready based on set inputs
                for input_var in input_vars:
                    if not data_model.has_value(input_var):
                        method_ready = False
                        break
                if method_ready:
                    # check if the method has output variables that are blocked
                    for blocked_var in blocked_vars:
                        if not blocked_var in self._method_output_vars[name]:
                            # check whether to pass only model or lookup as well
                            if self._method_arguments[name] > 1:
                                method(data_model, self)
                            else:                 
                                method(data_model)
                            m = m + 1
        return m                
    
    def _find_model_class(self):
        if self._model_class is None:
            if not FileUtils.exists_file(self.model_path):
                raise ServiceException(f"No model file was found for '{self.model_path}'")
            if self.model_name is None:
                raise ServiceException("No model name was specified")
            self._model_class = ClassUtils.load_class(self.model_path, self.model_name)
            
                
    def _find_methods(self):
        methods = inspect.getmembers(self._model_class, predicate=inspect.isfunction)
        self._methods = dict()
        for name, method in methods:
            sig = inspect.signature(method)
            params = sig.parameters
            num_args = len([
                p for p in params.values()
                if p.kind in (p.POSITIONAL_ONLY, p.POSITIONAL_OR_KEYWORD) and p.default == p.empty
            ])
            self._methods[f"{self.model_name}.{name}"] = method
            self._method_arguments[f"{self.model_name}.{name}"] = num_args
    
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
        for field in fields(self._model_class):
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
        data_model = self._model_class()
        self._validate_properties(data_model, all_vars)
        
    def _validate_properties(self, data_model : DataModel, properties : set):
        for prop in properties:
            if not data_model.has_property(prop):
                raise ServiceException(f"the script calls a property '{prop}', that does not exist in the model")

    def get_data_model(self, session_id : str, model_id : str) -> DataModel:
        session = self._sessions[session_id]
        if session:
            model = session.get_model(model_id)
            return model
        else:
            return None
    
    def get_data_models(self, session_id : str = None) -> list[str]:
        session = self._sessions[session_id]
        if session:
            return list(session.get_model_ids())
        else:
            return []            
    
    def get_source(self) -> str:
        return Path(self.model_path).read_text(encoding="utf-8")
    
    def get_input_variables(self) -> dict[str, str]:
        return self._model_input_vars

    def get_output_variables(self) -> dict[str, str]:
        return self._model_output_vars
    
    def get_model_class(self) -> type:
        return self._model_class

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