from dataclasses import Field, dataclass, field, fields
import os
from pathlib import Path
from typing import Any, Tuple, get_origin
import uuid
import copy
from nicegui import app, ui
from nicegui.element import Element
from nicegui.elements.image import Image
from nicegui.elements.audio import Audio
from nicegui.elements.video import Video
from nicegui.elements.upload import Upload
from nicegui.elements.select import Select

from pydag.agents.ui.UIException import UIException
from pydag.agents.ui.UIElements import EditableTable, UIPage
from pydag.services.datamodel.DataModel import DataModel
from pydag.utils.FileUtils import FileUtils


@dataclass
class UIDataModelPage(UIPage):
    """ UI page for displaying `DataModelService`. """
    
    path : str = field(default="/data_model", metadata={"description": ""})
    upload_folder : str = field(default=None, metadata={"description": "default folder for uploads, this folder must be specified before ui elements like Upload can work"})    
    model_path : str = field(default=None, metadata={"description": "path to the model script"})
    columns : int = field(default=1, metadata={"description": "number of columns to display the fields in"})
    
    def __post_init__(self):
        super().__post_init__()
        self._columns : list[Element] = []
        self._ui_field_elements : dict[str, Element] = {}
        self._suspend_on_change: bool = False
        
    def _render(self):
        if FileUtils.exists_file(self.model_path):            
            dm : DataModel = DataModel.from_file(self.model_path)
            self.create_header(f"Data Model {dm.__class__.__name__} - Dashboard")
            doc : str = dm.__doc__
            # add global css 
            ui.add_head_html("""
                <style>
                    .q-field__native {
                        font-size: 20px !important;
                    }
                    .q-field .q-field__label {
                        font-size: 20px !important;
                    }
                </style>
            """)
            ui.label(doc)
            self._create_fields(dm)
            ui.timer(0, self._update_fields(dm), once=True)
        
    def _create_fields(self, dm : DataModel):        
        data_fields : Tuple[Field] = fields(dm.__class__)        
        field : Field
        input_vars : dict[str, str] = dm.get_input_variables()
        output_vars : dict[str, str] = dm.get_output_variables()
        
        # go through all fields an search for design choices regarding number of columns and field groups       
        for col in self._columns:
            col.delete()
        self._columns.clear()
        # clear any previously stored field elements to avoid duplicate event handlers
        self._ui_field_elements.clear()
        with ui.row().classes("w-full"):
            for _ in range(0, self.columns):
                col : Element = ui.column()
                self._columns.append(col)
        
        divide_input_output : bool = False
        if self.columns == 2:
            cc : int = 0
            hc : int = 0
            for field in data_fields:
                c : int = field.metadata.get("ui_column", 0)
                h : bool = field.metadata.get("hidden", False)
                if c > cc:
                    cc = c
                if h:
                    hc += 1
            if cc == 0:
                divide_input_output = True
        
        # dictionary to store expansion groups
        group_elems : dict[str, Element] = dict()        
                        
        # create inputs dynamically
        f : int = 0
        for field in data_fields:
            # check if field is in input variables
            n : str = field.name
            h : bool = False
            if n in input_vars or n in output_vars:                    
                t = field.type
                d : str = field.metadata.get("description", None)
                h = field.metadata.get("hidden", False)
                v : Any = getattr(dm.__class__, n, None)
                u : str = field.metadata.get("unit", None)
                l : str = field.metadata.get("ui_label", None) 
                l = l if l is not None else n
                ut : str = field.metadata.get("ui_type", None)
                c : int = field.metadata.get("ui_column", 0)
                o : dict[str, Any] = field.metadata.get("ui_options", None)
                od : int = field.metadata.get("ui_order", 0)
                g : str = field.metadata.get("ui_group", None)
                if not h:
                    elem : Element = None                    
                    if g:
                        if g not in group_elems:
                            if divide_input_output:
                                if n in input_vars:
                                    with self._columns[0]:
                                        g_elem = ui.expansion(text = g, value = False)
                                        group_elems.update({g: g_elem})
                                else:
                                    with self._columns[1]:
                                        g_elem = ui.expansion(text = g, value = False)
                                        group_elems.update({g: g_elem})
                            else:
                                with self._columns[c]:
                                    g_elem = ui.expansion(text = g, value = False)
                                    group_elems.update({g: g_elem})
                        parent = group_elems[g]
                    else:
                        if divide_input_output:
                            if n in input_vars:
                                parent = self._columns[0]
                            else:
                                parent = self._columns[1]
                        else:
                            parent = self._columns[c]
                    with parent:
                        if ut:
                            match ut:
                                case "image":
                                    fname = Path(v).name
                                    app.add_static_file(local_file=v, url_path=f"assets/images/{fname}")
                                    if o:
                                        style_str : str = None
                                        if "height" in o:
                                            style_str = f"height:{o["height"]}"
                                        elif "width" in o:
                                            if style_str:
                                                style_str = f"{style_str}; width:{o["width"]}"
                                            else:
                                                style_str = f"width:{o["width"]}"
                                    if style_str:
                                        elem = ui.image(source = v).bind_source(target_object = dm, target_name = n).style(style_str)
                                    else:
                                        elem = ui.image(source = v).bind_source(target_object = dm, target_name = n).classes("w-128")
                                case "table":
                                    if o:
                                        if "columns" in o:
                                            columns : dict[str, str] = o.get("columns", None)
                                            elem = EditableTable(columns=columns, data = v).bind_value(target_object = dm, target_name = n)
                                        else:
                                            raise UIException("type table requires 'columns' option in ui_options")
                                    else:
                                        raise UIException("type table requires ui_options")
                                case "file":
                                    elem = ui.upload(on_upload=lambda data, name=n, dm=dm: self._upload_handler(data=data, name=name, dm=dm))
                                case "audio":
                                    elem = ui.audio(src=v).bind_source(target_object = dm, target_name = n)
                                    if o:
                                        if "controls" in o:
                                            if o["controls"]:
                                                elem.props("controls")
                                        if "autoplay" in o:
                                            if o["autoplay"]:
                                                elem.props("autoplay")
                                        if "loop" in o:
                                            if o["loop"]:
                                                elem.props("loop")
                                case "video":
                                    elem = ui.video(src=v).bind_source(target_object = dm, target_name = n)
                                    if o:
                                        if "controls" in o:
                                            if o["controls"]:
                                                elem.props("controls")
                                        if "autoplay" in o:
                                            if o["autoplay"]:
                                                elem.props("autoplay")
                                        if "loop" in o:
                                            if o["loop"]:
                                                elem.props("loop")
                                        if "style" in o:
                                            elem.style(o["style"])
                                case "select":
                                    if o:
                                        options : str | dict | list = o
                                        if isinstance(options, str):
                                            if "@" in options:
                                                elem = ui.select(label=l, value=None, options=[""]).bind_value(target_object = dm, target_name = n)                                               
                                                elem.props(f"data-options='{options.replace("@", "")}'")
                                            else:
                                                raise UIException(f"ui_options should contain a string with '@' referencing a {DataModel.__name__} variable")
                                        elif isinstance(options, dict) or isinstance(options, list):
                                            elem = ui.select(label=l, value=v, options=options).bind_value(target_object = dm, target_name = n)
                                    else:
                                        raise UIException("ui_type='select' must specify 'ui_options'")
                                                                        
                                case "slider":
                                    if o:
                                        min_val : float = None
                                        max_val : float = None
                                        if "min" in o:
                                            min_val = o["min"]
                                        if "max" in o:
                                            max_val = o["max"]
                                        step_val : float = o.get("step", 1.0)
                                        if min_val and max_val:
                                            elem = ui.slider(label=l, value=v, min=min_val, max=max_val, step=step_val).bind_value(target_object = dm, target_name = n)                                        
                                        else:
                                            raise UIException(f"slider ui_type must include ui_options for min and max in {self.__class__.__name__}")
                                case "plot":
                                    pass
                                case _:
                                    raise UIException(f"unknown ui_type specified in {self.__class__.__name__}")
                        else:
                            if t is int:
                                elem = ui.number(label=l, value=v).props("step=1").classes("border border-gray-300").bind_value(target_object = dm, target_name = n)
                            elif t is float:
                                elem = ui.number(label=l, value=v).classes("border border-gray-300").bind_value(target_object = dm, target_name = n)
                            elif t is bool:
                                elem = ui.switch(l, value=v).bind_value(target_object = dm, target_name = n)
                            elif get_origin(t) is list:
                                elem = ui.input_chips(label=l, value=v, new_value_mode="add", clearable=True).classes("border border-gray-300").bind_value(target_object = dm, target_name = n)
                            else:
                                elem = ui.input(label=l, value=v).classes("border border-gray-300").bind_value(target_object = dm, target_name = n)
                        elem.props(f"name={n}")
                        if d:
                            elem.tooltip(d)
                        if n in output_vars:
                            elem.props("readonly input-class=bg-grey-2")
                        if u:
                            with elem.add_slot("append"):
                                ui.label(u).classes("text-gray-500 text-sm pb-3").style("height:100%; display: flex; align-items:flex-end;")
                        #self._ui_field_elements.update({n: elem})
                f += 1
                if h:
                    f -= 1

    async def _upload_handler(self, data, name : str, dm : DataModel):
        file_name : str = data.file.name
        content : bytes = await data.file.read()
        if self.upload_folder:
            upload_path : str = os.path.join(self.upload_folder, file_name)
            with open(upload_path, "wb") as f:
                f.write(content)
            setattr(dm, name, upload_path)
        else:
            raise UIException("upload_folder must be specified before using Upload elements")
        
    def _update_fields(self, dm : DataModel):
        if dm:
            data : dict[str, Any] = dm.to_dict()
            for k, v in data.items():
                if k in self._ui_field_elements:
                    if isinstance(self._ui_field_elements[k], Image) or isinstance(self._ui_field_elements[k], Audio) or isinstance(self._ui_field_elements[k], Video):
                        if self._ui_field_elements[k].source != v:
                            self._ui_field_elements[k].set_source(v)
                    elif isinstance(self._ui_field_elements[k], Upload):
                        # skip ui.upload elements
                        pass
                    else:
                        if self._ui_field_elements[k].value != v:
                            self._ui_field_elements[k].set_value(v)
                            
                    # check if ui.select elements needs options update
                    if isinstance(self._ui_field_elements[k], Select):
                        if "data-options" in self._ui_field_elements[k]._props:
                            option_name : str = self._ui_field_elements[k]._props["data-options"]
                            options : list | dict = dm.get_value(option_name)
                            self._ui_field_elements[k].set_options(options)
     