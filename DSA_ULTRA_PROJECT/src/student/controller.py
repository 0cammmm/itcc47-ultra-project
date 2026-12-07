"""TODO: select one public action from each immutable world observation."""
from src.api import WorldAction, WorldSnapshot
from heapq import heappop, heappush
from itertools import count

from src.api import Position, WorldActionType

MOVES = {
    WorldActionType.MOVE_NORTH: (-1, 0), WorldActionType.MOVE_SOUTH: (1, 0),
    WorldActionType.MOVE_WEST: (0, -1), WorldActionType.MOVE_EAST: (0, 1),
}


class AgentController:
    """A new controller is constructed for each run; arrival still needs EXIT."""

    def __init__(self) -> None:
        self._plan = {}  # state key -> the action planned from that state

    def choose_action(self, state: WorldSnapshot, agent_id: str) -> WorldAction:
        # Return an exact WorldAction; illegal responses are rejected, not changed to WAIT.
        key = self._key(state, state.agent_position, state.collected_artifact_ids, state.defeated_enemy_ids)
        if key not in self._plan:  # first call, or the world left the plan: plan again
            self._plan = self._search(state)
        return self._plan.get(key, WorldAction.wait())

    @staticmethod
    def _key(state, position, collected, defeated, turn=None):
        """A state is where we stand and what changed; the clock only matters with patrols."""
        turn = state.turn if turn is None else turn
        return position, frozenset(collected), frozenset(defeated), turn if state.level.patrols else 0

    @staticmethod
    def _score(state, total_cost, points):
        """The framework's formula: base + points - rate * excess cost, and zero past the cutoff."""
        excess = max(0, total_cost - state.baseline_cost)
        if excess >= state.zero_score_excess:
            return 0
        return max(0, state.base_points + points - state.deduction_rate * excess)

    @staticmethod
    def _patrolled(level, turn, tile):
        """True if some patrol stands on `tile` at `turn`."""
        return any(p.positions[(p.initial_phase + turn) % p.period] == tile for p in level.patrols)

    def _search(self, state):
        """Dijkstra over (tile, artifacts collected, enemies defeated, clock): a greedy graph
        search whose table of cheapest costs is dynamic programming. The best finished state
        is the one with the highest final score, not just the cheapest exit."""
        level, terrain, allowed = state.level, state.terrain, set(state.allowed_actions)
        patrol_ids = {p.enemy_id for p in level.patrols}
        statics = [e for e in level.enemies if e.enemy_id not in patrol_ids]  # patrols cannot be engaged
        penalty = {e.enemy_id: e.encounter_penalty for e in statics}
        value = {a.artifact_id: a.value for a in level.artifacts}
        everything = sum(value.values())
        artifacts_at, enemies_at = {}, {}
        for a in level.artifacts:
            artifacts_at.setdefault(a.position, []).append(a.artifact_id)
        for e in statics:
            enemies_at.setdefault(e.position, []).append(e.enemy_id)
        last_turn = min(state.max_turns, state.deadline_turn or state.max_turns)  # no move may reach it
        cutoff = state.baseline_cost + state.zero_score_excess  # past this cost the score is 0

        start = self._key(state, state.agent_position, state.collected_artifact_ids, state.defeated_enemy_ids)
        cost0 = state.turn + sum(penalty.get(i, 0) for i in start[2])
        best_cost, parent, serial = {start: cost0}, {start: None}, count()
        queue, best = [(cost0, next(serial), state.turn, start)], None

        while queue:
            cost, _, turn, key = heappop(queue)
            if cost > best_cost[key]:
                continue
            tile, got, dead, _ = key
            if best and self._score(state, cost + 1, everything) <= best[0][0]:
                break  # pops come in rising cost: even every remaining point cannot beat `best`
            if tile == level.exit and WorldActionType.EXIT in allowed:  # finishing costs one more action
                ranking = (self._score(state, cost + 1, sum(value[i] for i in got)), -cost)
                if best is None or ranking > best[0]:
                    best = ranking, key

            def go(action, new_tile, new_got, new_dead, extra):
                """Queue the state `action` leads to, if no patrol or limit stops it."""
                if turn + 1 >= last_turn or self._patrolled(level, turn + 1, new_tile) or cost + extra >= cutoff:
                    return
                nxt = self._key(state, new_tile, new_got, new_dead, turn + 1)
                if cost + extra < best_cost.get(nxt, float("inf")):
                    best_cost[nxt], parent[nxt] = cost + extra, (key, action)
                    heappush(queue, (cost + extra, next(serial), turn + 1, nxt))

            for kind, (dr, dc) in MOVES.items():
                step = Position(tile.row + dr, tile.column + dc)
                if (kind in allowed and terrain.is_traversable(step) and not self._patrolled(level, turn, step)
                        and all(i in dead for i in enemies_at.get(step, ()))):
                    go(WorldAction(kind), step, got, dead, 1)
            if WorldActionType.COLLECT in allowed:
                for i in artifacts_at.get(tile, ()):
                    if i not in got:
                        go(WorldAction(WorldActionType.COLLECT, target_id=i), tile, got | {i}, dead, 1)
            if WorldActionType.ENGAGE in allowed:
                for e in statics:
                    if e.enemy_id not in dead and tile.manhattan_distance(e.position) == 1:
                        go(WorldAction(WorldActionType.ENGAGE, target_id=e.enemy_id), tile, got,
                           dead | {e.enemy_id}, 1 + e.encounter_penalty)
            if WorldActionType.WAIT in allowed and level.patrols:  # waiting only helps if something moves
                go(WorldAction.wait(), tile, got, dead, 1)

        plan = {}
        if best is not None:  # walk the parent links back to the start, recording each action
            key = best[1]
            plan[key] = WorldAction(WorldActionType.EXIT)
            while parent[key] is not None:
                key, action = parent[key]
                plan[key] = action
        return plan