from dataclasses import asdict, dataclass, field
import os
from pathlib import Path
from typing import Any
import yaml


from pydag.agents.Agent import Agent
from pydag.services.datamodel.Registry import Registry
from pydag.services.datamodel.FormulaModels import Material
from pydag.utils.DataUtils import DataUtils


@dataclass
class MaterialRegistry(Registry):
    """ `Service` that registers all materials defined by the sources found in the locations defined by
    `material_sources`    
    """
    
    material_sources : list[str] = field(default_factory=lambda: [os.path.dirname(__file__) + os.sep + "materials"], metadata={"description": "folders to load the material models from"})
        
    def __post_init__(self):
        self._materials : dict[str, Material] = {}
        self._material_data: dict[str, dict[str, Any]] = {}
        
    def _on_install(self, agent : Agent = None):
        fo : str
        for fo in self.material_sources:
            p : Path = Path(fo)
            for file in p.iterdir():
                if file.is_file():
                    if file.suffix == ".yaml" or file.suffix == ".yml":
                        m, data = MaterialRegistry._load_yaml_with_data(file.absolute())
                        self._materials[m.id] = m
                        self._material_data[m.id] = data
        
    def _on_start(self):
        return
    
    def _on_stop(self):
        return
    
    @staticmethod
    def _load_yaml(file_path : str) -> Material:
        return MaterialRegistry._load_yaml_with_data(file_path)[0]

    @staticmethod
    def _load_yaml_with_data(file_path: str) -> tuple[Material, dict[str, Any]]:
        with open(file_path, encoding="utf-8", mode="r") as f:
            data: dict[str, Any] = yaml.safe_load(f)
        material = Registry._dataclass_from_dict(Material, data)
        return material, data
    
    def materials(self) -> dict[str, Material]:
        """ 
        Returns a dictionary of all materials in the registry, where the keys are the material IDs and the values are the corresponding Material objects.
        """
        return self._materials

    def search(self, query : str | None = None) -> list[Material]:
        """Return materials matching an OData-style filter expression.

        Supported operators are ``eq``, ``ne``, ``gt``, ``ge``, ``lt``,
        ``le``, ``and``, ``or``, and ``not``. String functions ``contains``,
        ``startswith``, and ``endswith`` are case-insensitive. Parentheses
        group boolean expressions, and `/` paths address nested YAML data.

        For example::

            registry.search(
                "contains(name, 'MnCr') and "
                "mechanical_properties/rho/value eq 7850"
            )

        An omitted or empty filter returns all registered materials.
        """
        if query is None:
            return list(self._materials.values())
        if not isinstance(query, str):
            raise TypeError("filter must be a string or None")
        if not query.strip():
            return list(self._materials.values())
        
        return [
            material
            for material_id, material in self._materials.items()
            if DataUtils.matches(asdict(material), query)
        ]
