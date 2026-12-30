from __future__ import annotations
from abc import abstractmethod
from dataclasses import dataclass


from pydag.services.MappingService import MappingService


@dataclass
class WriteService(MappingService):
        
    @abstractmethod
    def write_to_sink(self):
        """ write logic from buffers to sink for specified addresses and n samples at once

        Args:
        
        """