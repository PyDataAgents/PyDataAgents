import numpy as np

from pydag.buffers.DictBuffer import DictBuffer
from pydag.nodes.buffers.LinkBufferAction import LinkBufferAction
from pydag.nodes.featureextraction.ProcessProfileAction import ProcessProfileAction

from dataclasses import dataclass, field
import math


@dataclass
class MotionProfile:

    # Configuration parameters
    start: float = 0.0
    target: float = 100.0

    max_velocity: float = 20.0
    acceleration: float = 10.0
    deceleration: float = 5.0

    # Calculated motion parameters
    distance: float = field(init=False)
    direction: float = field(init=False)
    peak_velocity: float = field(init=False)

    d_acc: float = field(init=False)
    d_const: float = field(init=False)
    d_dec: float = field(init=False)

    t_acc: float = field(init=False)
    t_const: float = field(init=False)
    t_dec: float = field(init=False)
    t_total: float = field(init=False)

    def __post_init__(self):
        self.calculate()

    def calculate(self):

        if self.max_velocity <= 0:
            raise ValueError("max_velocity must be positive")

        if self.acceleration <= 0:
            raise ValueError("acceleration must be positive")

        if self.deceleration <= 0:
            raise ValueError("deceleration must be positive")

        self.distance = abs(self.target - self.start)

        self.direction = (
            1.0 if self.target >= self.start else -1.0
        )

        a = self.acceleration
        d = self.deceleration

        # Maximum achievable velocity
        # Supports triangular and trapezoidal profiles
        self.peak_velocity = min(
            self.max_velocity,
            math.sqrt(
                2.0 * self.distance * a * d / (a + d)
            )
        )

        v = self.peak_velocity

        # Distances
        self.d_acc = v**2 / (2.0 * a)
        self.d_dec = v**2 / (2.0 * d)

        self.d_const = max(
            0.0,
            self.distance - self.d_acc - self.d_dec
        )

        # Phase durations
        self.t_acc = v / a
        self.t_dec = v / d

        self.t_const = (
            self.d_const / v if v > 0 else 0.0
        )

        self.t_total = (
            self.t_acc
            + self.t_const
            + self.t_dec
        )

    def evaluate(
        self, t: float
    ) -> tuple[float, float, float]:

        a = self.acceleration
        d = self.deceleration
        v = self.peak_velocity

        # Before movement
        if t < 0:
            return self.start, 0.0, 0.0

        # Movement completed
        if t >= self.t_total:
            return self.target, 0.0, 0.0

        # Phase 1: Acceleration
        if t < self.t_acc:

            position = 0.5 * a * t**2
            velocity = a * t
            acceleration = a

        # Phase 2: Constant velocity
        elif t < self.t_acc + self.t_const:

            dt = t - self.t_acc

            position = self.d_acc + v * dt
            velocity = v
            acceleration = 0.0

        # Phase 3: Deceleration
        else:

            remaining = self.t_total - t

            position = (
                self.distance
                - 0.5 * d * remaining**2
            )

            velocity = d * remaining
            acceleration = -d

        return (
            self.start + self.direction * position,
            self.direction * velocity,
            self.direction * acceleration
        )

    @property
    def profile_type(self) -> str:

        if self.distance == 0:
            return "stationary"

        if self.t_const > 1e-9:
            return "trapezoidal"

        return "triangular"

    def get_phase(self, t: float) -> str:

        if t < 0:
            return "idle"

        if t >= self.t_total:
            return "completed"

        if t < self.t_acc:
            return "acceleration"

        if t < self.t_acc + self.t_const:
            return "constant_velocity"

        return "deceleration"

def test_trapezoidal_profile():
    
    profile = MotionProfile(
        start=0.0,
        target=100.0,
        max_velocity=10.0,
        acceleration=40.0,
        deceleration=40.0
    )
    
    print(f"Profile: {profile.profile_type}")
    print(f"Peak velocity: {profile.peak_velocity:.2f}")
    print(f"Acceleration time: {profile.t_acc:.2f}")
    print(f"Constant time: {profile.t_const:.2f}")
    print(f"Deceleration time: {profile.t_dec:.2f}")
    print(f"Total time: {profile.t_total:.2f}")
    
    dt = 0.01

    times = np.append(
        np.arange(0, profile.t_total, dt),
        profile.t_total
    )
    
    buf = DictBuffer(index_enabled=False, timestamps_enabled=False)
    buf.install()
    
    for t in times:
        position, velocity, acceleration = profile.evaluate(t)
        buf.push({
            "time": t,
            "position": position,
            "velocity": velocity,
            "acceleration": acceleration,
            "phase": profile.get_phase(t)
        })
    
    lba = LinkBufferAction()
    lba.set_buffer(buf)
    lba.install()
    
    pa = ProcessProfileAction(input_keys=["time", "velocity"])
    pa.add_parent(lba)
    pa.install()
    
    pa.execute()
    
    print(pa.get_data())