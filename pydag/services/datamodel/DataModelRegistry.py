from dataclasses import dataclass, field
from pathlib import Path

from pydag.agents.Agent import Agent
from pydag.services.datamodel.DataModel import DataModel
from pydag.services.datamodel.Registry import Registry
from pydag.utils.ClassUtils import ClassUtils
from pydag.utils.FileUtils import FileUtils

@dataclass
class DataModelRegistry(Registry):
    """ A `Registry` `Service` providing access to all available `DataModel`s
    """
    
    model_sources : list[str] = field(default_factory=list, metadata={})
    recursive : bool = field(default=False, metadata={"description": "specifies whether to search for models in folders and subfolders recursively"})
    
    def __post_init__(self):
        super().__post_init__()
        self._datamodels : dict[str, DataModel] = {}
    
    def _on_install(self, agent : Agent = None):
        fo : str
        for fo in self.model_sources:
            p : Path = Path(fo)
            files : list[str] = FileUtils.list_files(folder=fo, extension=".py", recursive=self.recursive)
            for file in files:
                fp : Path = Path(file)
                cn : str = fp.stem.replace(fp.suffix, "")
                c = ClassUtils.load_class(fp.absolute(), cn)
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