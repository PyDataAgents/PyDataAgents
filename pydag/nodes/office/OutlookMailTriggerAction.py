from dataclasses import dataclass


from pydag.nodes.ServiceNode import ServiceNode
from pydag.nodes.Action import Action
from pydag.nodes.BufferNode import BufferNode


@dataclass
class OutlookMailTriggerAction(BufferNode, ServiceNode, Action):
    pass