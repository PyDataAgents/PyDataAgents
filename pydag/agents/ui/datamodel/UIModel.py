from enum import StrEnum
from typing import Annotated, Any, Literal

from pydantic import BaseModel, Field

class UIType(StrEnum):
    TABLE = "table"
    VIDEO = "video"
    AUDIO = "audio"
    SELECT = "select"
    IMAGE = "image"
    SLIDER = "slider"
    PLOT = "plot"
    FILE = "file"

"""
class TableOptions(BaseModel):
    columns : dict[str, str]

class SelectOptions(BaseModel):
    choices : dict[str, str]

class SliderOptions(BaseModel):
    min : float
    max : float
    step : float = 1.0
    
class ImageOptions(BaseModel):
    width : int | None = None
    height : int | None = None
    
class AudioOptions(BaseModel):
    loop : bool | None = None
    autoplay : bool | None = None
    controls : bool | None = None

class VideoOptions(BaseModel):
    style : str | None = None
    loop : bool | None = None
    autoplay : bool | None = None
    controls : bool | None = None
"""    
    
class UIElementConfig(BaseModel):
    type : UIType | None = None
    label : str | None = None
    description : str | None = None
    unit : str | None = None
    unit_description : str | None = None
    group : str | None = None
    group_description : str | None = None
    options : dict[str, Any] |str | list | None = None
    column : int | None = 0 # zero-index based
    
"""

class GenericElement(UIElementConfig):
    options = None
    
class TableElement(UIElementConfig):
    type = UIType.TABLE
    options : TableOptions

class SelectElement(UIElementConfig):
    type : Literal[UIType.SELECT]
    options: SelectOptions

class SliderElement(UIElementConfig):
    type : Literal[UIType.SLIDER]
    options: SliderOptions

class PlotElement(UIElementConfig):
    type : Literal[UIType.PLOT]
    options = None
    
class AudioElement(UIElementConfig):
    type : Literal[UIType.AUDIO]
    options: AudioOptions
    
class VideoElement(UIElementConfig):
    type : Literal[UIType.VIDEO]
    options: VideoOptions
    
class ImageElement(UIElementConfig):
    type : Literal[UIType.IMAGE]
    options: ImageOptions    

UIElementType = Annotated[
    GenericElement
    | TableElement
    | SelectElement
    | SliderElement
    | PlotElement
    | AudioElement
    | VideoElement
    | ImageElement,
    Field(discriminator="type"),
]

"""
 
class UIConfig(BaseModel):
    version : str = None
    model : str = None
    elements : dict[str, UIElementConfig]
    columns : int = 1