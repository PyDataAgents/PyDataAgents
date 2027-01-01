from dataclasses import dataclass, field
from pydag.services.datamodel.DataModel import DataModel

@dataclass
class AnotherSimpleDataModel(DataModel):
    """ Another simple `Datamodel`"""
    
    tags : list[str] = field(default_factory=lambda: ["tag1", "tag2"], metadata={"description": "list of tags for the model"})
    x : int = field(default=None, metadata={"description": "variable 1"})
    y : float = field(default=None, metadata={"description": "variable 2"})
    z : float = field(default=None, metadata={"description": "variable 3"})
    
    
    def yy(self):
        self.y = 3 * self.x - 10.0
           
    def zz(self):
        self.z = self.x + self.y