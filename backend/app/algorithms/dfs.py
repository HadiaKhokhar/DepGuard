"""Depth-First Search with an explicit stack (no recursion, so a very deep
dependency chain cannot crash Python's recursion limit).

DFS follows one chain as deep as it can, then backs up. We use three colours:
    white (not in `color`) = not seen    gray = on the current chain    black = finished
If DFS finds an edge to a GRAY node, that edge points back into the chain we are
currently on: that is a CYCLE.

Time O(V + E), Space O(V).

Also here: find_paths(), which lists several different root->package chains.
"""
from __future__ import annotations

from dataclasses import dataclass

from app.algorithms.graph import DirectedGraph
from app.algorithms.trace import PREVIEW_SIZE, StepRecorder

GRAY = 1
BLACK = 2


@dataclass
class DFSResult:
    order: list[str]          # discovery order
    finish_order: list[str]   # order in which nodes were finished
    parent: dict[str, str | None]
    cycles: list[list[str]]
    operations: int
    steps: list[dict]
    truncated: bool

    @property
    def visited_count(self) -> int:
        return len(self.order)


def dfs(
    graph: DirectedGraph,
    start: str,
    color: dict[str, int] | None = None,
    recorder: StepRecorder | None = None,
    max_cycles: int = 20,
) -> DFSResult:
    if not graph.has_node(start):
        raise KeyError(f"Start node is not in the graph: {start}")
    color = color if color is not None else {}
    rec = recorder if recorder is not None else StepRecorder()

    order: list[str] = []
    finish: list[str] = []
    parent: dict[str, str | None] = {start: None}
    cycles: list[list[str]] = []
    operations = 0

    def stack_view(stack):
        return [n for n, _ in stack[-PREVIEW_SIZE:]]

    color[start] = GRAY
    order.append(start)
    stack: list[tuple[str, int]] = [(start, 0)]   # (node, index of next child to try)
    if rec.recording:
        rec.add(op="visit", node=start, stack=[start], stack_size=1, visited_count=1)

    while stack:
        node, i = stack.pop()
        children = graph.neighbors(node)
        if i < len(children):
            stack.append((node, i + 1))   # come back to this node for its next child
            operations += 1
            child = children[i]
            state = color.get(child)
            if state is None:             # unseen: go deeper
                color[child] = GRAY
                parent[child] = node
                order.append(child)
                stack.append((child, 0))
                if rec.recording:
                    rec.add(op="visit", node=child, source=node, stack=stack_view(stack),
                            stack_size=len(stack), visited_count=len(order))
            elif state == GRAY:           # edge back into the current chain: cycle
                chain = [n for n, _ in stack]
                if len(cycles) < max_cycles:
                    cycles.append(chain[chain.index(child):] + [child])
                if rec.recording:
                    rec.add(op="back_edge", node=child, source=node, stack=stack_view(stack),
                            stack_size=len(stack), visited_count=len(order))
            elif rec.recording:           # already finished: nothing to do
                rec.add(op="skip", node=child, source=node, stack=stack_view(stack),
                        stack_size=len(stack), visited_count=len(order))
        else:                             # all children done
            color[node] = BLACK
            finish.append(node)
            operations += 1
            if rec.recording:
                rec.add(op="finish", node=node, stack=stack_view(stack),
                        stack_size=len(stack), visited_count=len(order))

    return DFSResult(order, finish, parent, cycles, operations, rec.steps, rec.truncated)


def detect_cycles(graph: DirectedGraph, max_cycles: int = 20) -> list[list[str]]:
    """Runs DFS from every unvisited node so cycles in disconnected parts are found too."""
    color: dict[str, int] = {}
    cycles: list[list[str]] = []
    for node in graph.nodes():
        if node in color:
            continue
        result = dfs(graph, node, color=color, recorder=StepRecorder(0),
                     max_cycles=max_cycles - len(cycles))
        cycles.extend(result.cycles)
        if len(cycles) >= max_cycles:
            break
    return cycles


def find_paths(
    graph: DirectedGraph,
    start: str,
    target: str,
    max_paths: int = 5,
    max_expansions: int = 100_000,
) -> tuple[list[list[str]], bool]:
    """Up to `max_paths` simple (cycle-free) paths from start to target.

    Returns (paths, complete). complete=False means a limit stopped the search,
    so more paths may exist. The number of paths in a graph can be exponential,
    which is why both limits exist.
    """
    if not graph.has_node(start) or not graph.has_node(target):
        return [], True
    if start == target:
        return [[start]], True

    paths: list[list[str]] = []
    path = [start]
    on_path = {start}
    iterators = [iter(graph.neighbors(start))]
    expansions = 0

    while iterators:
        if len(paths) >= max_paths or expansions >= max_expansions:
            return paths, False
        try:
            child = next(iterators[-1])
        except StopIteration:             # this node has no more children: back up
            iterators.pop()
            on_path.discard(path.pop())
            continue
        expansions += 1
        if child in on_path:              # would revisit the current chain: skip (cycle)
            continue
        if child == target:
            paths.append(path + [child])
            continue
        path.append(child)
        on_path.add(child)
        iterators.append(iter(graph.neighbors(child)))
    return paths, True
