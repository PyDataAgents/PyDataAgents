from __future__ import annotations

from pydag.services.PublishService import PublishService
from pydag.services.ServiceException import ServiceException
from pydag.services.ObserverException import ObserverException
from pydag.services.MappingObserver import MappingObserver


class PublishMappingObserver(MappingObserver):
    
    def __post_init__(self):
        #self._mapping : PublishService = self._mapping
        pass
    
    def observe(self):
        try:
            if isinstance(self._mapping, PublishService):
                self._mapping.publish(self)
        except ServiceException as e:
            raise ObserverException(f"Could not execute publish on {self._mapping.__class__.__name__}:\n\t{e.message}") from e
    
    def unobserve(self):
        if isinstance(self._mapping, PublishService):
            self._mapping.unpublish()