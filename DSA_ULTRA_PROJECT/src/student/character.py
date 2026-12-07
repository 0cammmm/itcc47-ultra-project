"""TODO: implement your character's immutable, canonical public identity."""
from src.api import CharacterDefinition


class Character:
    """Character(agent_id); expose a read-only str agent_id property."""

    def __init__(self, agent_id: str) -> None:
        # Validate using public canonical values and retain your own state.
        self.__definition = CharacterDefinition(agent_id)  # composition: wrap the validated public value

    @property
    def agent_id(self) -> str:
        return self.__definition.agent_id

    @classmethod
    def from_definition(cls, definition: CharacterDefinition) -> "Character":
        """Alternate constructor: rebuild a Character from the public value object."""
        return cls(definition.agent_id)

    def __repr__(self) -> str:
        return f"Character({self.agent_id!r})"