from pydag.services.ServiceException import ServiceException
from pydag.services.WriteService import WriteService
from pydag.services.ObserverException import ObserverException
from pydag.services.MappingObserver import MappingObserver


class WriteMappingObserver(MappingObserver):
    """ `MappingObserver` for writing to sinks

    Args:
        MappingObserver (_type_): _description_
    """
    
    def __post_init__(self):
        #self._mapping : WriteService = self._mapping
        pass

    def observe(self):
        try:
            if isinstance(self._mapping, WriteService):
                self._mapping.write_to_sink()
        except ServiceException as e:
            raise ObserverException(f"Could not execute write_to_sink on {self._mapping.__class__.__name__}:\n\t{e.message}") from e

    def unobserve(self):
        pass