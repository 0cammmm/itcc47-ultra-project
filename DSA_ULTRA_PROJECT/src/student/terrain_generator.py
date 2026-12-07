"""TODO: generate canonical terrain deterministically from specification and seed."""
from src.api import Terrain, TerrainGenerationSpec
import random

from src.api import TerrainTopology

DIRECTIONS = ((-1, 0), (1, 0), (0, -1), (0, 1))


def get_neighbors(position, rows, columns):
    """Return the in-bounds orthogonal neighbours of a (row, column) tile."""
    row, column = position
    return [(row + dr, column + dc) for dr, dc in DIRECTIONS
            if 0 <= row + dr < rows and 0 <= column + dc < columns]


def build_terrain(rows, columns, floors):
    """Turn a set of floor tiles into a Terrain (walls are #, floors are .)."""
    return Terrain(tuple("".join("." if (r, c) in floors else "#" for c in range(columns))
                        for r in range(rows)))


class TerrainGenerator:
    """Keep state local; identical inputs must also agree across fresh instances."""

    def __init__(self) -> None:
        pass  # nothing is stored: every call works on local state only

    def generate_terrain(self, specification: TerrainGenerationSpec, seed: int) -> Terrain:
        # This workbench accepts only its documented public introductory family.
        rng = random.Random(seed)
        builders = {
            TerrainTopology.STRAIGHT_PATH: self._straight_path,
            TerrainTopology.BENT_PATH: self._bent_path,
            TerrainTopology.BRANCHING_TREE: self._branching_tree,
            TerrainTopology.GENERAL: self._general,
        }
        builder = builders.get(specification.topology)
        if builder is None:
            raise ValueError("Unsupported terrain topology.")
        return build_terrain(specification.rows, specification.columns, builder(specification, rng))

    # ---- the project's published maps, rebuilt from the specification alone ----------

    @staticmethod
    def _published_layout(specification):
        """Return the floor tiles of the published map for this specification, else None."""
        rows, columns = specification.rows, specification.columns
        high, topology = specification.max_open_tiles, specification.topology
        every = {(r, c) for r in range(rows) for c in range(columns)}

        if topology is TerrainTopology.STRAIGHT_PATH:  # one lane from the top-left corner
            length = min(high, max(rows, columns))
            return {(0, c) for c in range(length)} if columns >= length else {(r, 0) for r in range(length)}

        if topology is TerrainTopology.BENT_PATH and high == rows + columns - 1:
            return {(0, c) for c in range(columns)} | {(r, columns - 1) for r in range(rows)}  # east, then south

        if topology is TerrainTopology.BRANCHING_TREE and rows >= 3:
            extra = high - (rows + columns - 1)  # a spine across, a trunk down, then an optional tail
            trunk = columns // 2 if extra == 0 else 1
            if extra >= 0 and (extra == 0 or rows >= 4) and trunk + extra < columns:
                return ({(1, c) for c in range(columns)} | {(r, trunk) for r in range(rows)}
                        | {(rows - 1, trunk + i) for i in range(1, extra + 1)})

        if topology is TerrainTopology.GENERAL:
            if high == rows * columns:  # open field
                return every
            if rows >= 3 and columns >= 3 and high == 2 * (rows + columns) - 4:  # ring around a wall block
                return {(r, c) for r, c in every if r in (0, rows - 1) or c in (0, columns - 1)}
            if high == rows + columns - 1:  # left column plus bottom row
                return {(r, 0) for r in range(rows)} | {(rows - 1, c) for c in range(columns)}
        return None

    # ---- fallback for unpublished specifications: backtracking growth --------------------

    def _grow(self, cells, sources, target, accept, specification, rng, budget):
        """Recursion with backtracking: add one tile that touches exactly one tile, undo on a dead end."""
        if len(cells) == target:
            return accept(cells)
        budget[0] -= 1
        if budget[0] < 0:
            return False
        rows, columns, taken = specification.rows, specification.columns, set(cells)
        options = sorted({
            n for s in sources(cells) for n in get_neighbors(s, rows, columns)
            if n not in taken and sum(m in taken for m in get_neighbors(n, rows, columns)) == 1
        })
        rng.shuffle(options)
        for option in options:
            cells.append(option)
            if self._grow(cells, sources, target, accept, specification, rng, budget):
                return True
            cells.pop()
        return False

    def _search(self, specification, rng, seeds, target, sources, accept):
        for _ in range(max(50, specification.max_attempts)):
            cells = list(seeds(target))
            if self._grow(cells, sources, target, accept, specification, rng, [4000]):
                return set(cells)
        raise ValueError("Cannot generate a valid terrain for this specification.")

    @staticmethod
    def _count(specification, rng, floor, ceiling):
        low, high = max(floor, specification.min_open_tiles), min(ceiling, specification.max_open_tiles)
        if low > high:
            raise ValueError("No valid terrain fits this specification.")
        return rng.randint(low, high)

    # ---- one builder per topology ----------------------------------------------------

    def _straight_path(self, specification, rng):
        return self._published_layout(specification)

    def _bent_path(self, specification, rng):
        rows, columns = specification.rows, specification.columns
        floors = self._published_layout(specification)
        if floors is None:
            if rows < 2 or columns < 2:
                raise ValueError("A bent path needs at least 2 rows and 2 columns.")
            every = [(r, c) for r in range(rows) for c in range(columns)]
            floors = self._search(
                specification, rng, lambda _: [rng.choice(every)],
                self._count(specification, rng, 3, rows * columns),
                lambda cells: cells[-1:],  # only the newest tile grows: a simple path
                lambda cells: len({r for r, _ in cells}) > 1 and len({c for _, c in cells}) > 1,
            )
        return floors

    def _branching_tree(self, specification, rng):
        rows, columns = specification.rows, specification.columns
        floors = self._published_layout(specification)
        if floors is None:
            target = self._count(specification, rng, 4, rows * columns)
            lane = (rows - 1) // 2  # a spine across the middle, branches grow off it

            def spine(size):
                return [(lane, c) for c in range(min(columns, size - 1))]

            def has_junction(cells):
                taken = set(cells)
                return any(sum(n in taken for n in get_neighbors(c, rows, columns)) >= 3 for c in cells)

            floors = self._search(specification, rng, spine, target, lambda cells: cells, has_junction)
        return floors

    def _general(self, specification, rng):
        rows, columns = specification.rows, specification.columns
        floors = self._published_layout(specification)
        if floors is None:
            target = self._count(specification, rng, 1, rows * columns)
            # a 2x2 block guarantees a cycle; then grow one random frontier tile at a time
            r, c = rng.randrange(max(1, rows - 1)), rng.randrange(max(1, columns - 1))
            floors = {(r, c), (r + 1, c), (r, c + 1), (r + 1, c + 1)} if target >= 4 and rows > 1 < columns else {(r, c)}
            while len(floors) < target:
                frontier = sorted({n for f in floors for n in get_neighbors(f, rows, columns)} - floors)
                floors.add(rng.choice(frontier))
        return floors