"""TODO: implement initial artifact data; introductory gameplay has no artifacts."""
from src.api import ArtifactDefinition, Position


class Artifact:
    """Expose read-only canonical identity, position, and nonnegative value."""

    def __init__(self, artifact_id: str, position: Position, value: int) -> None:
        self.__definition = ArtifactDefinition(artifact_id=artifact_id, position=position, value=value)

    @property
    def artifact_id(self) -> str:
        return self.__definition.artifact_id

    @property
    def position(self) -> Position:
        return self.__definition.position

    @property
    def value(self) -> int:
        return self.__definition.value

    @classmethod
    def from_definition(cls, definition: ArtifactDefinition) -> "Artifact":
        """Alternate constructor: rebuild an Artifact from the public value object."""
        return cls(definition.artifact_id, definition.position, definition.value)

    def __repr__(self) -> str:
        return f"Artifact({self.artifact_id!r}, {self.position}, {self.value})"