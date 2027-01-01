from dataclasses import dataclass, field
import random
import pandas as pd

from pydag.agents.Agent import Agent
from pydag.services.datamodel.DataModel import DataModel

@dataclass
class SimpleLookupDataModel(DataModel):
    """ A simple `DataMdodel` with lookup functionality """
    
    tags : list[str] = field(default_factory=lambda: ["lookup", "keywords"])
    a : float = field(default=None, metadata={"description": "variable 1"})
    b : float = field(default=None, metadata={"description": "variable 2"})
    c : float = field(default=None, metadata={"description": "variable 3", "hidden": True})
    d : float = field(default=None, metadata={"description": "variable 4"})
    t : str = field(default=None, metadata={"description": "text variable 1", "hidden": True})
    
    
    def method1(self):
        self.b = self.a * 2 + 10.0
        self.c = random.randint(1, 10)
    
    def method2(self):
        self.t = f"Hello World {self.c}"
        
    def lookup1(self, agent : Agent):
        df : pd.DataFrame = self.lookup_table("BUF", agent)
        val = df.loc[df["A"] == self.a, "B"].tolist()
        self.d = val[0]