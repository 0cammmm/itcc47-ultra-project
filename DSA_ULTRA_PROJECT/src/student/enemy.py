"""TODO: implement initial enemy data; introductory gameplay has no enemies."""
from src.api import EnemyDefinition, Position


class Enemy:
    """Expose read-only identity, position, and nonnegative encounter penalty."""

    def __init__(self, enemy_id: str, position: Position, encounter_penalty: int) -> None:
        self.__definition = EnemyDefinition(
            enemy_id=enemy_id, position=position, encounter_penalty=encounter_penalty)

    @property
    def enemy_id(self) -> str:
        return self.__definition.enemy_id

    @property
    def position(self) -> Position:
        return self.__definition.position

    @property
    def encounter_penalty(self) -> int:
        return self.__definition.encounter_penalty

    @classmethod
    def from_definition(cls, definition: EnemyDefinition) -> "Enemy":
        """Alternate constructor: rebuild an Enemy from the public value object."""
        return cls(definition.enemy_id, definition.position, definition.encounter_penalty)

    def __repr__(self) -> str:
        return f"Enemy({self.enemy_id!r}, {self.position}, {self.encounter_penalty})"