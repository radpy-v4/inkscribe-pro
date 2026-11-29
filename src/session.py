"""Drawing-session state components, including bounded undo snapshots."""

class UndoManager:
    def __init__(self, limit=20):
        self.limit = limit
        self.snapshots = []

    def clear(self):
        self.snapshots = []

    def add(self, image, strokes):
        if image is None:
            return
        snapshot = (
            image.copy(),
            [list(points) for points in strokes],
        )
        self.snapshots.append(snapshot)
        if len(self.snapshots) > self.limit:
            self.snapshots.pop(0)

    def pop(self):
        return self.snapshots.pop() if self.snapshots else None

    def latest(self):
        return self.snapshots[-1] if self.snapshots else None
