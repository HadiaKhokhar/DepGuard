"""Step recording shared by every algorithm.

The Algorithm Lab replays what the algorithm REALLY did. Each algorithm calls
recorder.add(...) at its real decision points. The recorder stops storing after
`limit` steps (so huge graphs do not create huge responses) but the algorithm
itself always runs to completion.
"""
from collections.abc import Sequence

MAX_TRACE_STEPS = 400
PREVIEW_SIZE = 30


class StepRecorder:
    def __init__(self, limit: int = MAX_TRACE_STEPS) -> None:
        self.limit = limit
        self.steps: list[dict] = []
        self.truncated = False

    @property
    def recording(self) -> bool:
        """True while there is room. Checking it first avoids building snapshots we would discard."""
        if len(self.steps) < self.limit:
            return True
        self.truncated = True
        return False

    def add(self, **step) -> None:
        if len(self.steps) < self.limit:
            self.steps.append(step)
        else:
            self.truncated = True


def preview(items: Sequence, size: int = PREVIEW_SIZE) -> list:
    """First `size` items, so a snapshot of a big queue stays small."""
    return list(items)[:size] if not hasattr(items, "maxlen") else list(items)[:size]
