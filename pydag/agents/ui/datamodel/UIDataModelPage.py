from dataclasses import Field, dataclass, field, fields
import os
from pathlib import Path
from typing import Any, Tuple, get_origin
from nicegui import app, ui
from nicegui.element import Element
from nicegui.elements.upload import Upload
from nicegui.elements.select import Select
import yaml

from pydag.agents.app.AgentApp import AgentApp
from pydag.agents.ui.UIException import UIException
from pydag.agents.ui.UIElements import EditableTable, PlotlyElement, UIPage
from pydag.agents.ui.datamodel.UIModel import UIConfig, UIElementConfig, UIType
from pydag.services.datamodel.DataModel import DataModel
from pydag.services.datamodel.DataModelRegistry import DataModelRegistry
from pydag.utils.FileUtils import FileUtils


CSS_HEAD_DEFAULT = """
                <style>
                    .q-field__native {
                        font-size: 20px !important;
                        padding-left: 5px !important;
                    }
                    .q-field .q-field__label {
                        font-size: 20px !important;
                        left: 5px !important;
                    }
                    .q-field--float .q-field__native {
                        padding-top: 28px !important;
                        padding-bottom: 6px !important;
                    }

                    .q-field__control {
                        min-height: 68px !important;
                    }
                    
                    .datamodel-field {
                        width: 320px;
                        max-width: 100%;
                        border: 1px solid #d1d5db;
                    }

                    .datamodel-sidebar {
                        width: 0;
                    }

                    .datamodel-sidebar-expanded {
                        width: 60px;
                    }
                    
                    /* Light mode */
                    .datamodel-readonly .q-field__control {
                        background-color: #f3f4f6;
                    }

                    /* Dark mode */
                    .body--dark .datamodel-readonly .q-field__control {
                        background-color: #374151;
                    }

                    /* Dark mode label */
                    .body--dark .datamodel-readonly .q-field__label {
                        color: #d1d5db !important;
                    }

                    /* Dark mode value */
                    .body--dark .datamodel-readonly .q-field__native {
                        color: #f3f4f6 !important;
                    }
                    
                    /* Dark mode: editable input labels */
                    .body--dark .q-field:not(.q-field--readonly) .q-field__label {
                        color: #d1d5db !important;
                    }

                    /* Dark mode: floating and focused editable labels */
                    .body--dark .q-field:not(.q-field--readonly).q-field--float .q-field__label,
                    .body--dark .q-field:not(.q-field--readonly).q-field--focused .q-field__label {
                        color: #93c5fd !important;
                    }
                    
                    .datamodel-unit {
                        height: 26px;
                        min-width: 32px;
                        padding: 0 8px;
                        display: inline-flex;
                        align-items: center;
                        justify-content: center;
                        align-self: center;
                        flex-shrink: 0;
                    }

                    .q-field--float .datamodel-unit {
                        transform: translateY(8px);
                    }
                </style>
            """
            
CLASS_UNIT_LABEL = "datamodel-unit bg-gray-200 text-gray-700 text-sm font-medium rounded mr-2"


@dataclass
class UIDataModelSearchPage(UIPage):
    """ `UIPage` for displaying available data models and search capability
    """
    
    path : str = field(default="/datamodels", metadata={"description": "datamodel search endpoint path"})
    registry : DataModelRegistry = field(default=None, metadata={"description": ""})
    
    def __post_init__(self):
        super().__post_init__()
        self._routes : dict[str, str] = {}
    
    def register(self, agent_app : AgentApp):
        """ Register this page and each configured datamodel detail page."""
        super().register(agent_app)
        self._routes.clear()
        self.registry.install(self._agent_app.agent)
        for k, dmc in self.registry.models().items():
            dm : DataModel = dmc()
            page = UIDataModelPage(path=self.path + "/" + k, model_path=dm.model_path)
            if page.path not in self._routes:
                page.register(agent_app)
                self._routes[k] = page.path
    
    def _render(self):
        self.create_header(f"{DataModel.__name__}s")
        ui.label(f"{DataModel.__name__}s").classes('text-2xl font-bold')
        models : dict[str, type] = self.registry.models()
        count = ui.label(f'{len(models)} Modelle in {self.registry.__class__.__name__}')
        cards = []

        def filter_cards(event):
            query = (event.value or '').strip().casefold()
            visible_count = 0
            for card, searchable_text in cards:
                visible = query in searchable_text
                card.set_visibility(visible)
                visible_count += visible
            count.set_text(f'{visible_count} von {len(models)} Modellen')
            empty.set_visibility(visible_count == 0)

        ui.input(
            f"{DataModel.__name__}s suchen",
            placeholder="Alias, Beschreibung, Modellname",
            on_change=filter_cards
        ).props('outlined clearable').classes('w-full')
        empty = ui.label(f'Keine {DataModel.__name__}s gefunden.').classes('datamodel-muted')
        empty.set_visibility(not models)
        with ui.grid(columns=4).classes('w-full gap-4 items-stretch'):
            dmc : type
            for k, dmc in models.items():
                searchable_text = ' '.join([
                    dmc.__name__ or '',
                    dmc.__doc__ or ''
                ]).casefold()
                with ui.card().classes('w-full min-w-0 h-full') as card:
                    cards.append((card, searchable_text))
                    if dmc.__name__ in self._routes:
                        ui.link(f'{k} öffnen', self._routes[k])
                        # check if image is available
                        dm : DataModel = dmc()
                        image_path = Path(dm.model_path.replace(".py", ".png"))
                        if image_path.is_file():
                            image = ui.image(image_path).props('fit=contain').classes('w-full h-30 rounded')
                            image.props['alt'] = k or dm.alias
                        ui.label(k).classes('text-lg font-bold')
                        if dmc.__doc__:
                            ui.label(dmc.__doc__)
                    else:
                        ui.label('Für dieses Modell ist noch kein Formular vorhanden.').classes('datamodel-muted')

@dataclass
class UIDataModelPage(UIPage):
    """ `UIPage` for displaying `DataModel`s """
    
    path : str = field(default="/data_model", metadata={"description": ""})
    upload_folder : str = field(default=None, metadata={"description": "default folder for uploads, this folder must be specified before ui elements like Upload can work"})    
    model_path : str = field(default=None, metadata={"description": "path to the model script"})
    columns : int = field(default=1, metadata={"description": "number of columns to display the fields in"})
        
    def __post_init__(self):
        super().__post_init__()
        self._ui_field_elements : dict[str, Element] = {}
        self._suspend_on_change: bool = False
        
    def _render(self):
        if FileUtils.exists_file(self.model_path):            
            dm : DataModel = DataModel.from_file(self.model_path)
            self.create_header(f"Data Model {dm.__class__.__name__} - Dashboard")
            doc : str = dm.__doc__
            # add global css 
            ui.add_head_html(CSS_HEAD_DEFAULT)
            upload_elements : list[Upload] = []
            with ui.row().classes("w-full items-stretch no-wrap"):
                with ui.column().classes("grow min-w-0"):
                    ui.label(doc)
                    self._create_fields(dm, upload_elements)
                self._make_menu_sidebar(dm, upload_elements)
                                                
    def _make_menu_sidebar(self, dm : DataModel, upload_elements : list[Element]):
        with ui.column().classes("datamodel-sidebar relative shrink-0 self-stretch transition-all") as sidebar:
            sidebar_expanded = False

            def expand_sidebar():
                nonlocal sidebar_expanded
                sidebar_expanded = True
                sidebar.classes(
                    add="datamodel-sidebar-expanded border-l border-gray-300",
                    remove="datamodel-sidebar",
                )
                collapsed_toggle.set_visibility(False)
                expanded_controls.set_visibility(True)

            def collapse_sidebar():
                nonlocal sidebar_expanded
                sidebar_expanded = False
                sidebar.classes(
                    add="datamodel-sidebar",
                    remove="datamodel-sidebar-expanded border-l border-gray-300",
                )
                expanded_controls.set_visibility(False)
                collapsed_toggle.set_visibility(True)

            collapsed_toggle = ui.button(
                icon="menu",
                on_click=expand_sidebar,
            ).props("flat dense").style(
                "position: absolute; top: 0; right: 0; transform: translateX(-100%); "
                "width: 20px; min-width: 20px; padding: 0"
            ).tooltip("Open menu")
            with ui.row().classes("w-full items-center justify-around") as expanded_controls:
                ui.button(
                    icon="chevron_right",
                    on_click=collapse_sidebar,
                ).props("flat dense").style(
                    "width: 30px; min-width: 30px; padding: 0"
                ).tooltip("Collapse menu")
                ui.button(
                    icon="delete",
                    color="negative",
                    on_click=lambda: self._clear_input_fields(dm, upload_elements),
                ).props("flat round").style(
                    "width: 30px; min-width: 30px; padding: 0"
                ).tooltip("Clear all input fields")
            expanded_controls.set_visibility(sidebar_expanded)

    def _clear_input_fields(self, dm: DataModel, upload_elements : list[Upload]):
        self._suspend_on_change = True
        try:
            for name in dm.get_input_variables():
                setattr(dm, name, None)
            for name in dm.get_output_variables():
                setattr(dm, name, None)
            for upload in upload_elements:
                upload.reset()
        finally:
            self._suspend_on_change = False
    
    def _on_model_compute(self, dm : DataModel, name : str):
        if self._suspend_on_change:
            return
        self._suspend_on_change = True
        try:
            # Invalidate previously calculated results
            for var in dm.get_output_variables():
                if var != name:
                    setattr(dm, var, None)
            
            # Recalculate all possible outputs
            dm.run_methods(self._agent_app.agent, blocked_vars=set([name]))
            #dm.updates(self._agent_app.agent, {})
        finally:
            self._suspend_on_change = False

    def _create_fields(self, dm : DataModel, upload_elements : list[Upload]):
        """Create the input and output field elements for a data model,
            upload_elements is passed from _render() to append Upload Elements if required to collection for reset."""
        data_fields : Tuple[Field] = fields(dm.__class__)
        fi : Field
        input_vars : dict[str, str] = dm.get_input_variables()
        output_vars : dict[str, str] = dm.get_output_variables()
        
        # clear any previously stored field elements to avoid duplicate event handlers
        self._ui_field_elements.clear()
        col_elements : list[Element] = []
        with ui.row().classes("w-full"):
            for _ in range(0, self.columns):
                col : Element = ui.column()
                col_elements.append(col)
        
        divide_input_output : bool = False
        if self.columns == 2:
            cc : int = 0
            hc : int = 0
            for fi in data_fields:
                c : int = fi.metadata.get("ui_column", 0)
                h : bool = fi.metadata.get("hidden", False)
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
        for fi in data_fields:
            # check if field is in input variables
            n : str = fi.name
            h : bool = False
            if n in input_vars or n in output_vars:                    
                t = fi.type
                d : str = fi.metadata.get("description", None)
                h = fi.metadata.get("hidden", False)
                v : Any = getattr(dm.__class__, n, None)
                u : str = fi.metadata.get("unit", None)
                ud : str = fi.metadata.get("unit_description", None)
                l : str = fi.metadata.get("ui_label", None) 
                l = l if l is not None else n
                ut : str = fi.metadata.get("ui_type", None)
                c : int = fi.metadata.get("ui_column", 0)
                o : dict[str, Any] = fi.metadata.get("ui_options", None)
                od : int = fi.metadata.get("ui_order", 0)
                g : str = fi.metadata.get("ui_group", None)
                if not h:
                    elem : Element = None                    
                    if g:
                        if g not in group_elems:
                            if divide_input_output:
                                if n in input_vars:
                                    with col_elements[0]:
                                        g_elem = ui.expansion(text = g, value = True)
                                        group_elems.update({g: g_elem})
                                else:
                                    with col_elements[1]:
                                        g_elem = ui.expansion(text = g, value = True)
                                        group_elems.update({g: g_elem})
                            else:
                                with col_elements[c]:
                                    g_elem = ui.expansion(text = g, value = True)
                                    group_elems.update({g: g_elem})
                        parent = group_elems[g]
                    else:
                        if divide_input_output:
                            if n in input_vars:
                                parent = col_elements[0]
                            else:
                                parent = col_elements[1]
                        else:
                            parent = col_elements[c]
                    with parent:
                        if ut:
                            match ut:
                                case "image":
                                    fname = Path(v).name
                                    app.add_static_file(local_file=v, url_path=f"assets/images/{fname}")
                                    style_str : str = None                                                                            
                                    if o:
                                        if "height" in o:
                                            style_str = f"height:{o['height']}"
                                        if "width" in o:
                                            if style_str:
                                                style_str = f"{style_str}; width:{o['width']}"
                                            else:
                                                style_str = f"width:{o['width']}"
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
                                    upload_elements.append(elem)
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
                                                elem.props(f"data-options='{options.replace('@', '')}'")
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
                                    elem = PlotlyElement().bind_value_from(target_object = dm, target_name = n)
                                case _:
                                    raise UIException(f"unknown ui_type specified in {self.__class__.__name__}")
                        else:
                            if t is int:
                                elem = ui.number(label=l, value=v).props("step=1").bind_value(target_object = dm, target_name = n)
                            elif t is float:
                                elem = ui.number(label=l, value=v).bind_value(target_object = dm, target_name = n)
                            elif t is bool:
                                elem = ui.switch(l, value=v).bind_value(target_object = dm, target_name = n)
                            elif get_origin(t) is list:
                                elem = ui.input_chips(label=l, value=v, new_value_mode="add", clearable=True).bind_value(target_object = dm, target_name = n)
                            elif get_origin(t) is dict:
                                elem = EditableTable(columns=list(v.keys()), data=v).bind_value(target_object = dm, target_name = n)
                            else:
                                elem = ui.input(label=l, value=v).classes().bind_value(target_object = dm, target_name = n)
                        elem.props(f"name={n}")
                        elem.classes("datamodel-field")
                        if d:
                            elem.tooltip(d)
                        if n in output_vars:
                            elem.props("readonly").classes("datamodel-readonly")
                        if u:
                            with elem.add_slot("append"):
                                ui.label(u).classes(CLASS_UNIT_LABEL).tooltip(f"{ud}" if ud is not None else f"unit {u}")
                        #self._ui_field_elements.update({n: elem})
                        if n in input_vars:
                            DataModel.make_bindable_property(instance=dm, name=n, on_change=lambda model, value, name=n: self._on_model_compute(model, name))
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
        

@dataclass
class UIDataModelPage2(UIPage):
    """Display a configured `DataModel` and retain its inputs for the tab session."""
    
    path : str = field(default="/data_model", metadata={"description": ""})
    upload_folder : str = field(default=None, metadata={"description": "default folder for uploads, this folder must be specified before ui elements like Upload can work"})    
    model_path : str = field(default=None, metadata={"description": "path to the model script"})
       
    def __post_init__(self):
        super().__post_init__()
        self._ui_field_elements : dict[str, Element] = {}
        self._suspend_on_change: bool = False
        
    def _render(self):
        if FileUtils.exists_file(self.model_path):
            ui_path : str = self.model_path.replace(".py", ".yaml")
            if FileUtils.exists_file(ui_path):
                with open(ui_path, "r", encoding="utf-8") as file:
                    config_data = yaml.safe_load(file)
                ui_config : UIConfig = UIConfig.model_validate(config_data)
                dm : DataModel = DataModel.from_file(self.model_path)
                self.create_header(f"Data Model {dm.__class__.__name__} - Dashboard")
                doc : str = dm.__doc__
                # add global css 
                ui.add_head_html(CSS_HEAD_DEFAULT)
                upload_elements : list[Upload] = []
                with ui.row().classes("w-full items-stretch no-wrap"):
                    with ui.column().classes("grow min-w-0"):
                        ui.label(doc)
                        self._create_fields(dm, upload_elements, ui_config)
                    self._make_menu_sidebar(dm, upload_elements)
                ui.context.client.on_connect(lambda: self._restore_model_inputs(dm))
            else:
                raise UIException(f"Could not find UI Config in {ui_path}")
        else:
            raise UIException(f"Could not find model in {self.model_path}")
                   

    def _make_menu_sidebar(self, dm : DataModel, upload_elements : list[Element]):
        with ui.column().classes("datamodel-sidebar relative shrink-0 self-stretch transition-all") as sidebar:
            sidebar_expanded = False

            def expand_sidebar():
                nonlocal sidebar_expanded
                sidebar_expanded = True
                sidebar.classes(
                    add="datamodel-sidebar-expanded border-l border-gray-300",
                    remove="datamodel-sidebar",
                )
                collapsed_toggle.set_visibility(False)
                expanded_controls.set_visibility(True)

            def collapse_sidebar():
                nonlocal sidebar_expanded
                sidebar_expanded = False
                sidebar.classes(
                    add="datamodel-sidebar",
                    remove="datamodel-sidebar-expanded border-l border-gray-300",
                )
                expanded_controls.set_visibility(False)
                collapsed_toggle.set_visibility(True)

            collapsed_toggle = ui.button(
                icon="menu",
                on_click=expand_sidebar,
            ).props("flat dense").style(
                "position: absolute; top: 0; right: 0; transform: translateX(-100%); "
                "width: 20px; min-width: 20px; padding: 0"
            ).tooltip("Open menu")
            with ui.row().classes("w-full items-center justify-around") as expanded_controls:
                ui.button(
                    icon="chevron_right",
                    on_click=collapse_sidebar,
                ).props("flat dense").style(
                    "width: 30px; min-width: 30px; padding: 0"
                ).tooltip("Collapse menu")
                ui.button(
                    icon="delete",
                    color="negative",
                    on_click=lambda: self._clear_input_fields(dm, upload_elements),
                ).props("flat round").style(
                    "width: 30px; min-width: 30px; padding: 0"
                ).tooltip("Clear all input fields")
            expanded_controls.set_visibility(sidebar_expanded)
    
    def _clear_input_fields(self, dm: DataModel, upload_elements : list[Upload]):
        self._suspend_on_change = True
        try:
            for name in dm.get_input_variables():
                setattr(dm, name, None)
            for name in dm.get_output_variables():
                setattr(dm, name, None)
            for upload in upload_elements:
                upload.reset()
        finally:
            self._suspend_on_change = False
        self._save_model_inputs(dm)

    def _model_state_key(self) -> str:
        return f"pydag.datamodel.inputs:{self.path}:{Path(self.model_path).resolve()}"

    def _save_model_inputs(self, dm: DataModel) -> None:
        app.storage.tab[self._model_state_key()] = {
            name: getattr(dm, name)
            for name in dm.get_input_variables()
        }

    def _restore_model_inputs(self, dm: DataModel) -> None:
        saved_inputs = app.storage.tab.get(self._model_state_key())
        if saved_inputs is None:
            return

        input_variables = dm.get_input_variables()
        self._suspend_on_change = True
        try:
            for name, value in saved_inputs.items():
                if name in input_variables:
                    setattr(dm, name, value)
            for name in dm.get_output_variables():
                setattr(dm, name, None)
        finally:
            self._suspend_on_change = False

        dm.run_methods(self._agent_app.agent)
    
    def _on_model_compute(self, dm : DataModel, name : str):
        if self._suspend_on_change:
            return
        self._suspend_on_change = True
        try:
            # Invalidate previously calculated results
            for var in dm.get_output_variables():
                if var != name:
                    setattr(dm, var, None)
            
            # Recalculate all possible outputs
            dm.run_methods(self._agent_app.agent, blocked_vars=set([name]))
            #dm.updates(self._agent_app.agent, {})
            self._save_model_inputs(dm)
        finally:
            self._suspend_on_change = False

    def _on_select_options_change(self, dm : DataModel, source : str, target_select : Select):
        self._on_model_compute(dm, source)
        options : list | dict = getattr(dm, source, None)
        if options:
            target_select.set_options(options)
        

    def _create_fields(self, dm : DataModel, upload_elements : list[Upload], ui_config : UIConfig):
        """Create the input and output field elements for a data model,
            upload_elements is passed from _render() to append Upload Elements if required to collection for reset."""
        data_fields: dict[str, Field] = {field.name: field for field in fields(dm.__class__)}
        input_vars : dict[str, str] = dm.get_input_variables()
        output_vars : dict[str, str] = dm.get_output_variables()
        
        columns = ui_config.columns
        
        # clear any previously stored field elements to avoid duplicate event handlers
        self._ui_field_elements.clear()
        col_elements : list[Element] = []
        with ui.row().classes("w-full"):
            for _ in range(0, columns):
                col : Element = ui.column()
                col_elements.append(col)
        
        divide_input_output : bool = False
        if columns == 2:
            cc : int = 0
            fi : UIElementConfig
            for n, fi in ui_config.elements.items():
                c : int = fi.column or 0
                if c > cc:
                    cc = c
            if cc == 0:
                divide_input_output = True
        
        # associate special UITypes with input/output variables                    
        fi : UIElementConfig
        for n, fi in ui_config.elements.items():
            match fi.type:
                case UIType.AUDIO | UIType.VIDEO | UIType.FILE:
                    input_vars.update({n: n})
                    
                case UIType.IMAGE | UIType.PLOT:
                    output_vars.update({n: n})
                                
        
        # dictionary to store expansion groups
        group_elems : dict[str, Element] = dict()        
                        
        # create inputs dynamically
        f : int = 0
        fi : UIElementConfig
        for n, fi in ui_config.elements.items():
            # check if field is in input variables
            if n in input_vars or n in output_vars:                    
                d : str = fi.description or data_fields[n].metadata.get("description", None)                 
                v : Any = getattr(dm.__class__, n, None)
                u : str = fi.unit or data_fields[n].metadata.get("unit", None)                
                ud : str = fi.unit_description or data_fields[n].metadata.get("unit_description", None)
                l : str = fi.label or n 
                ut : str = fi.type
                dt : type = data_fields[n].type
                c : int = fi.column
                o : dict[str, Any] | str = fi.options
                g : str = fi.group
                gd : str = fi.group_description
                elem : Element = None                    
                if g:
                    if g not in group_elems:
                        if divide_input_output:
                            if n in input_vars:
                                with col_elements[0]:
                                    g_elem = ui.expansion(text = g, value = True).tooltip(text=gd)
                                    group_elems.update({g: g_elem})
                            else:
                                with col_elements[1]:
                                    g_elem = ui.expansion(text = g, value = True).tooltip(text=gd)
                                    group_elems.update({g: g_elem})
                        else:
                            with col_elements[c]:
                                g_elem = ui.expansion(text = g, value = True).tooltip(text=gd)
                                group_elems.update({g: g_elem})
                    parent = group_elems[g]
                else:
                    if divide_input_output:
                        if n in input_vars:
                            parent = col_elements[0]
                        else:
                            parent = col_elements[1]
                    else:
                        parent = col_elements[c]
                with parent:
                    if ut:
                        match ut:
                            case UIType.IMAGE:
                                fname = Path(v).name
                                app.add_static_file(local_file=v, url_path=f"assets/images/{fname}")
                                style_str : str = None                                                                            
                                if o:
                                    if "height" in o:
                                        style_str = f"height:{o['height']}"
                                    if "width" in o:
                                        if style_str:
                                            style_str = f"{style_str}; width:{o['width']}"
                                        else:
                                            style_str = f"width:{o['width']}"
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
                                upload_elements.append(elem)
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
                                            source : str = options.replace("@", "") 
                                            elem : Select = ui.select(label=l, value=None, options=getattr(dm, source)).bind_value(target_object = dm, target_name = n)
                                            DataModel.make_bindable_property(instance=dm, name=source, on_change=lambda model, value, name=source, target=elem: self._on_select_options_change(model, name, target))
                                        else:
                                            raise UIException(f"options should contain a string with '@' referencing a {DataModel.__name__} variable")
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
                                        raise UIException(f"slider type must include options for min and max in {self.__class__.__name__}")
                            case "plot":
                                elem = PlotlyElement().bind_value_from(target_object = dm, target_name = n)
                            case _:
                                raise UIException(f"unknown type specified in {self.__class__.__name__}")
                    else:
                        if dt is int:
                            elem = ui.number(label=l, value=v).props("step=1").bind_value(target_object = dm, target_name = n)
                        elif dt is float:
                            elem = ui.number(label=l, value=v).bind_value(target_object = dm, target_name = n)
                        elif dt is bool:
                            elem = ui.switch(l, value=v).bind_value(target_object = dm, target_name = n)
                        elif get_origin(dt) is list:
                            elem = ui.input_chips(label=l, value=v, new_value_mode="add", clearable=True).bind_value(target_object = dm, target_name = n)
                        elif get_origin(dt) is dict:
                            elem = EditableTable(columns=list(v.keys()), data=v).bind_value(target_object = dm, target_name = n)
                        else:
                            elem = ui.input(label=l, value=v).classes().bind_value(target_object = dm, target_name = n)
                    elem.props(f"name={n}")
                    elem.classes("datamodel-field")
                    if d:
                        elem.tooltip(d)
                    if n in output_vars:
                        elem.props("readonly").classes("datamodel-readonly")
                    if u:
                        with elem.add_slot("append"):
                            ui.label(u).classes(CLASS_UNIT_LABEL).tooltip(f"{ud}" if ud is not None else f"unit {u}")
                    #self._ui_field_elements.update({n: elem})
                    if n in input_vars:
                        DataModel.make_bindable_property(instance=dm, name=n, on_change=lambda model, value, name=n: self._on_model_compute(model, name))                    
                                            
                f += 1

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