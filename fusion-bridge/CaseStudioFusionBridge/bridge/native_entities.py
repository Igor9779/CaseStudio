"""Run-local bindings for declared operations and their Fusion entities."""

from dataclasses import dataclass, field


class NativeError(RuntimeError):
    pass


def require(condition, message):
    if not condition:
        raise NativeError(message)


@dataclass
class NativeEntities:
    primary: object
    attachments: dict = field(default_factory=dict)
    request_id: str = ""


class EntityRegistry:
    def __init__(self, request_id):
        self.request_id = request_id
        self._rows = {}

    def record(self, operation, binding):
        require(operation not in self._rows, f"Duplicate native binding {operation}.")
        require(binding.request_id == self.request_id, f"Native binding {operation} is from another run.")
        require(binding.primary is not None and binding.primary.isValid,
                f"Operation {operation} returned an invalid entity.")
        self._rows[operation] = binding

    def resolve(self, operation):
        binding = self._rows.get(operation)
        require(binding is not None and binding.primary.isValid,
                f"Native dependency {operation} is missing or no longer valid.")
        return binding

    def consume(self, operation):
        del self._rows[operation]
