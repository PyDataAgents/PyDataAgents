from dataclasses import dataclass, field
import os
from pathlib import Path

from pydag.agents.Agent import Agent
from pydag.services.datamodel.DataModel import DataModel
from pydag.services.datamodel.Registry import Registry
from pydag.utils.ClassUtils import ClassUtils

@dataclass
class DataModelRegistry(Registry):
    """
    """
    
    load_runtime_models : bool = field(default=False, metadata={})
    model_sources : list[str] = field(default_factory=list, metadata={})
    
    def __post_init__(self):
        super().__post_init__()
        self._datamodels : dict[str, DataModel] = {}
    
    def _on_install(self, agent : Agent = None):
        if self.load_runtime_models:
            scs : tuple[str,str] = ClassUtils.find_subclasses(DataModel, os.getcwd())
            for sc in scs:
                c = ClassUtils.load_class(sc[0], sc[1])
                self._datamodels[sc[1]] = c
        fo : str
        for fo in self.model_sources:
            p : Path = Path(fo)
            for file in p.iterdir():
                if file.is_file():
                    if file.suffix == ".py":
                        cn : str = file.stem.replace(file.suffix, "")
                        c = ClassUtils.load_class(file.absolute(), cn)
                        if c is not None:
                            if issubclass(c, DataModel):
                                self._datamodels[c.__name__] = c                      
    
    def _on_start(self):
        return
    
    def _on_stop(self):
        return
    
    def model_by_name(self, name : str) -> DataModel:
        if name in self._datamodels:
            return self._datamodels[name]()
        else:
            return None
    
    def search(self, keywords : list[str]) -> list[DataModel]:                
        results : list[DataModel] = []
        for dmc in self._datamodels:
            dm : DataModel = dmc()
            dm_doc = dm.__doc__.lower()
            if any(keyword.lower() in dm_doc for keyword in keywords):
                results.append(dm)
        return results
    
    def models(self) -> dict[str, DataModel]:
        return self._datamodels