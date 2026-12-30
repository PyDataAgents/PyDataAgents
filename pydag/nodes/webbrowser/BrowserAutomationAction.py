from dataclasses import dataclass


from pydag.nodes.NodeException import NodeException
from pydag.agents.Agent import Agent
from pydag.services.webbrowser.BrowserAutomationService import BrowserAutomationService
from pydag.nodes.Action import Action
from pydag.nodes.ServiceNode import ServiceNode


@dataclass
class BrowserAutomationAction(ServiceNode, Action):
      
    def _on_install(self, agent : Agent = None):
        ServiceNode._on_install(self, agent)
        if not isinstance(self._service, BrowserAutomationService):
            raise NodeException("the specified " + self._service.cname() + " is not of instance " +  BrowserAutomationService.cname())