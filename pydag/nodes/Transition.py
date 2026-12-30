from abc import abstractmethod
import time


from pydag.agents.Agent import Agent
from pydag.agents.AgentStates import AgentElementState, NodeState
from pydag.nodes.Node import Node


class Transition(Node):
    """A `Transition` `Node` that defines conditions for state transitions in a state machine.
    """
    
    def _on_install(self, agent : Agent = None):
        return
    
    def _on_uninstall(self, agent : Agent = None): 
        return
        
    def check(self) -> bool:
        self._check_state(NodeState.EXECUTING)
        self._state = NodeState.EXECUTING
        result = self._on_check()
        self._state = AgentElementState.INSTALLED
        self._last_timestamp = time.time_ns()
        return result
      
    @abstractmethod
    def _on_check(self) -> bool:
        """ checking logic defined by each transition sub class 
        """

    def get_next_children(self) -> list[Node]:
        """Return children to activate after a successful check."""
        return self.get_children()
