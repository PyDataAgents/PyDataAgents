from dataclasses import dataclass, field
from pydag.services.datamodel.DataModel import DataModel

@dataclass
class ExampleDataModel(DataModel):
    """ A example DataModel.
    """
    
    a : float = field(default=None, metadata={"description": "variable 1", "unit": "A"})
    b : float = field(default=None, metadata={"description": "variable 2"})
    c : float = field(default=None, metadata={"description": "variable 3"})
    t : str = field(default=None, metadata={"description": "text variable 1"})
    d : str = field(default="Hello World!", metadata={"description": "StringVar"})
    
    def method1(self):
        self.b = self.a * 2 + 10.0
        self.c = self.a + self.b
    
    def method2(self):
        self.t = f"Hello World {self.c}"
        self.d = f"Hello World {self.a}"