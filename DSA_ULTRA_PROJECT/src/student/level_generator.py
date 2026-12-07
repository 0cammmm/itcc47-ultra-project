"""TODO: build a canonical level using the injected terrain generator."""
from src.api import LevelDefinition, LevelSpecification, TerrainGeneratorContract
import random
from collections import deque

from src.api import (
    GenerationFailure, Position, TerrainTopology,
    to_artifact_definition, to_character_definition, to_enemy_definition,
)
from src.student.artifact import Artifact
from src.student.character import Character
from src.student.enemy import Enemy

DIRECTIONS = ((-1, 0), (1, 0), (0, -1), (0, 1))


class LevelGenerator:
    """Use the supplied TerrainGeneratorContract; do not instantiate a replacement."""

    def __init__(self, terrain_generator: TerrainGeneratorContract) -> None:
        self._terrain_generator = terrain_generator

    def generate_level(self, specification: LevelSpecification, seed: int) -> LevelDefinition:
        # Preserve specification identities and seed; choose valid opposite endpoints.
        for attempt in range(specification.max_attempts):  # each retry asks for a new terrain
            terrain = self._terrain_generator.generate_terrain(specification.terrain_spec, seed + attempt)
            graph = self._graph(terrain.terrain_rows)
            ends = self._endpoints(specification, graph)
            placed = self._entities(specification, graph, ends, random.Random(seed + attempt)) if ends else None
            if placed:
                artifacts, enemies = placed
                return LevelDefinition(
                    level_id=specification.level_id, profile_id=specification.profile_id, seed=seed,
                    terrain=terrain, start=Position(*ends[0]), exit=Position(*ends[1]),
                    character=to_character_definition(Character(specification.agent_id)),
                    artifacts=tuple(map(to_artifact_definition, artifacts)),
                    enemies=tuple(map(to_enemy_definition, enemies)),
                )
        raise GenerationFailure("LevelGenerator", "No terrain satisfied the level specification.")

    # ---- graph helpers: the floor is an undirected graph of tiles ------------------------

    @staticmethod
    def _graph(rows):
        tiles = {(r, c) for r, line in enumerate(rows) for c, ch in enumerate(line) if ch == "."}
        return {(r, c): [(r + dr, c + dc) for dr, dc in DIRECTIONS if (r + dr, c + dc) in tiles]
                for r, c in tiles}

    @staticmethod
    def _bfs(graph, source, banned=frozenset()):
        """Breadth-first search: (moves, parent) for each tile reachable without a `banned` edge."""
        moves, parent, queue = {source: 0}, {source: None}, deque([source])
        while queue:
            here = queue.popleft()
            for there in graph[here]:
                if there not in moves and (here, there) not in banned:
                    moves[there], parent[there] = moves[here] + 1, here
                    queue.append(there)
        return moves, parent

    @classmethod
    def _has_alternate_route(cls, graph, start, goal):
        """True if some edge of a shortest route can be removed and the goal is still reachable."""
        parent, node, route = cls._bfs(graph, start)[1], goal, []
        while parent[node] is not None:
            route.append((parent[node], node))
            node = parent[node]
        return any(goal in cls._bfs(graph, start, {edge, edge[::-1]})[0] for edge in route)

    def _endpoints(self, spec, graph):
        """The most distant valid pair (opposite ends); ties go to the first tile in reading order."""
        need_leaves = spec.terrain_spec.topology is not TerrainTopology.GENERAL
        low, high = max(1, spec.min_route_moves), spec.max_route_moves
        if spec.require_alternate_path and sum(map(len, graph.values())) // 2 < len(graph):
            return None  # fewer edges than tiles: no cycle, so no second route
        by_distance = {}
        for start in sorted(graph):
            if need_leaves and len(graph[start]) != 1:
                continue
            for goal, d in self._bfs(graph, start)[0].items():
                if low <= d <= high and (not need_leaves or len(graph[goal]) == 1):
                    by_distance.setdefault(d, []).append((start, goal))
        for d in sorted(by_distance, reverse=True):
            for pair in by_distance[d]:
                if not spec.require_alternate_path or self._has_alternate_route(graph, *pair):
                    return pair
        return None

    def _entities(self, spec, graph, ends, rng):
        start, tiles = ends[0], sorted(graph)
        pool = tiles if spec.allow_entities_on_endpoints else [t for t in tiles if t not in ends]
        used = set()

        def scatter(count, candidates):
            free = candidates if spec.allow_entity_overlap else [t for t in candidates if t not in used]
            if not spec.allow_entity_overlap and len(free) < count:
                return None
            picks = rng.choices(free, k=count) if count and spec.allow_entity_overlap else rng.sample(free, count)
            used.update(picks)
            return picks

        enemy_tiles = scatter(spec.enemy_count, [t for t in pool if t != start])  # never on the start
        artifact_tiles = scatter(spec.artifact_count, pool)
        if enemy_tiles is None or artifact_tiles is None:
            return None
        artifacts = [Artifact(f"artifact-{i}", Position(*tile), rng.randint(spec.artifact_value_min, spec.artifact_value_max))
                     for i, tile in enumerate(artifact_tiles)]
        enemies = [Enemy(f"enemy-{i}", Position(*tile), rng.randint(spec.enemy_penalty_min, spec.enemy_penalty_max))
                   for i, tile in enumerate(enemy_tiles)]
        return artifacts, enemies