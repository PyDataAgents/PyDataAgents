from dataclasses import dataclass, field
from typing import Tuple

from pydag.agents.Agent import Agent
from pydag.buffers.signals.SampledSignal import SampledSignal

@dataclass
class MotionProfile(SampledSignal):
    
    profile : str = field(default="trapezoidal", metadata={"description": ""})
    start_position : float = field(default=0.0)
    end_position : float = field(default=None)
    max_velocity : float = field(default=None)
    acceleration : float = field(default=None)
    deceleration : float = field(default=None)
    
    def _on_install(self, agent : Agent = None):        
        super()._on_install(agent)
        
    
    def sample(self) -> Tuple[float, float]:
        t, t = super().sample()
        
        return t, t