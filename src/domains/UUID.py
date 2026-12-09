import uuid

class UUID:
    def __init__(self, id: str):
        self._id = id if self._validate(id) else None

    def _validate(self, id: str):
        try:
            uuid.UUID(str(id))
            return True
        except:
            return False

    @property
    def id(self) -> str | None:
        return self._id