from dataclasses import dataclass, field
import os
from pathlib import Path

import yaml

from pydag.agents.Agent import Agent
from pydag.services.datamodel.Registry import Registry
from pydag.services.datamodel.FormulaModels import Material


@dataclass
class MaterialRegistry(Registry):
    
    material_sources : list[str] = field(default_factory=lambda: [os.path.dirname(__file__) + os.sep + "materials"], metadata={"description": "folders to load the material models from"})
        
    def __post_init__(self):
        self._materials : dict[str, Material] = {}
        
    def _on_install(self, agent : Agent = None):
        fo : str
        for fo in self.material_sources:
            p : Path = Path(fo)
            for file in p.iterdir():
                if file.is_file():
                    if file.suffix == ".yaml" or file.suffix == ".yml":
                        m : Material = MaterialRegistry._load_yaml(file.absolute())
                        self._materials[m.id] = m
        
    def _on_start(self):
        return
    
    def _on_stop(self):
        return
    
    @staticmethod
    def _load_yaml(file_path : str) -> Material:
        m : Material = None
        with open(file_path, encoding="utf-8", mode="r") as f:
            data : dict = yaml.safe_load(f)
            m = Registry._dataclass_from_dict(Material, data)
        return m
    
    def materials(self) -> dict[str, Material]:
        """ 
        Returns a dictionary of all materials in the registry, where the keys are the material IDs and the values are the corresponding Material objects.
        """
        return self._materials
