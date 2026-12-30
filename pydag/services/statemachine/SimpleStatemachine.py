from __future__ import annotations
from dataclasses import dataclass


from pydag.services.ObserverException import ObserverException
from pydag.agents.Agent import Agent
from pydag.nodes.Transition import Transition
from pydag.services.statemachine.StatemachineService import StatemachineService
from pydag.services.Observer import Observer
from pydag.nodes.Action import Action


class SimpleStatemachineObserver(Observer):

    def __init__(self, service: SimpleStatemachine):
        super().__init__()
        self._service : SimpleStatemachine = service

    def observe(self):
        for node in self._service.nodes.values():
            try:
                if node.is_active():
                    if isinstance(node, Action):
                        node.execute()
                    if isinstance(node, Transition):
                        if node.check():
                            continue
                        else:
                            break
            except Exception as e:
                raise ObserverException(f"Error processing node '{node.name}': {str(e)}") from e
    
    def unobserve(self):
        return

@dataclass
class SimpleStatemachine(StatemachineService):
    
    def _on_install(self, agent : Agent = None):
        super()._on_install(agent)
        observer = SimpleStatemachineObserver(self)
        self.add_observer(observer)       