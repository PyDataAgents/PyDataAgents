from dataclasses import dataclass, field

import resend

from pydag.agents.Agent import Agent
from pydag.nodes.Action import Action
from pydag.nodes.BufferNode import BufferNode
from pydag.nodes.NodeException import NodeException

@dataclass
class ResendAction(BufferNode, Action):
    """ An `Action` that sends a email using the resend cloud service https://resend.com/ """
    
    api_key : str = field(default=None, metadata={"description": "application/platform api key"})
    send_from : str = field(default="onboarding@resend.dev", metadata={"description": "email address used as the sender"})
    send_to : str | list[str] = field(default=None, metadata={"description": "email address or list of email addresses used as recipients"})
    subject : str = field(default=None, metadata={"description": "subject of the email"})
    body : str = field(default="", metadata={"description": "HTML body of the email"})
    
    def _on_install(self, agent : Agent = None):
        super()._on_install(agent)
        resend.api_key = self.api_key
    
    def _on_execute(self):        
        if self.send_from is not None and self.send_to is not None and self.subject is not None:
            r = resend.Emails.send({
                "from": self.send_from,
                "to": self.send_to,
                "subject": self.subject,
                "html": self.body
            })
            if "id" not in r:
                raise NodeException("resend mail was not sent succesfully")