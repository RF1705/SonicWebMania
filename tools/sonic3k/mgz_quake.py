"""Deterministic Marble Garden earthquake preview (not verified Origins timing)."""

class Quake:
    def __init__(self):
        self.reset()

    def reset(self):
        self.start = None
        self.duration = 0
        self.amplitude = 0

    def trigger(self, clock, duration=60, amplitude=4):
        if not 1 <= duration <= 600 or not 1 <= amplitude <= 16:
            raise ValueError('Invalid earthquake parameters')
        self.start = clock
        self.duration = duration
        self.amplitude = amplitude

    def active(self, clock):
        return self.start is not None and 0 <= clock-self.start < self.duration

    def offset(self, clock):
        if not self.active(clock):
            return 0
        age = clock-self.start
        # Integer, deterministic shake, with a decreasing envelope.
        magnitude = (self.amplitude*(self.duration-age)+self.duration-1)//self.duration
        return magnitude if (age//2)%2 == 0 else -magnitude
