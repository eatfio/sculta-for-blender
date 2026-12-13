"""Latest-only debounce queue with generations that survive model invalidation."""

from dataclasses import dataclass
from time import monotonic


@dataclass
class Request:
    model: str
    revision: int
    due: float
    started: float
    payload: dict


class Scheduler:
    def __init__(self, clock=monotonic):
        self.clock = clock
        self.sequence = 0
        self.pending = {}
        self.current = {}

    def submit(self, model, payload, debounce_ms=150):
        self.sequence += 1
        now = self.clock()
        request = Request(model, self.sequence, now + debounce_ms / 1000, now, payload)
        self.pending[model] = request
        self.current[model] = request.revision
        return request

    def invalidate(self, model=None):
        if model is None:
            self.pending.clear()
            self.current.clear()
        else:
            self.pending.pop(model, None)
            self.current.pop(model, None)

    def is_current(self, request):
        return self.current.get(request.model) == request.revision

    def take(self):
        now = self.clock()
        ready = [request for request in self.pending.values() if request.due <= now]
        if ready:
            request = min(ready, key=lambda item: item.due)
            self.pending.pop(request.model)
            return request
        return None
