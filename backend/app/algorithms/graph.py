"""Directed graph stored as an ADJACENCY LIST.

    PROJECT -> [A, B]
    A       -> [C, D]
    D       -> [F]
    B       -> [E]

Why an adjacency list (not a matrix)? A dependency graph is sparse: E is close to V,
not V*V. A list uses O(V + E) memory and visiting all neighbours of a node costs only
its out-degree. A V x V matrix would waste O(V^2) memory.

Duplicate handling uses a set of (source, target) pairs: checking "is this edge
already stored?" is O(1) on average (hash lookup), so an edge is never stored twice.
This module knows nothing about Cytoscape or the database.
"""
from __future__ import annotations


class DirectedGraph:
    def __init__(self) -> None:
        self._adj: dict[str, list[str]] = {}      # node -> list of children
        self._data: dict[str, dict] = {}          # node -> metadata
        self._edges: set[tuple[str, str]] = set()  # duplicate detection

    # ---- building ---------------------------------------------------------
    def add_node(self, node_id: str, **data) -> bool:
        """Adds a node. Returns True if it was new, False if it already existed."""
        if node_id in self._adj:
            self._data[node_id].update({k: v for k, v in data.items() if v is not None})
            return False
        self._adj[node_id] = []
        self._data[node_id] = dict(data)
        return True

    def add_edge(self, source: str, target: str) -> bool:
        """Adds source -> target (creating missing nodes). Returns False for a duplicate."""
        self.add_node(source)
        self.add_node(target)
        edge = (source, target)
        if edge in self._edges:
            return False
        self._edges.add(edge)
        self._adj[source].append(target)
        return True

    # ---- lookup -----------------------------------------------------------
    def has_node(self, node_id: str) -> bool:
        return node_id in self._adj

    def node_data(self, node_id: str) -> dict:
        return self._data[node_id]

    def neighbors(self, node_id: str) -> list[str]:
        """Children of a node. Returns the internal list: do not modify it."""
        return self._adj[node_id]

    def adjacency_list(self) -> dict[str, list[str]]:
        return {n: list(c) for n, c in self._adj.items()}

    def nodes(self) -> list[str]:
        return list(self._adj)

    def edges(self) -> list[tuple[str, str]]:
        return [(s, t) for s, children in self._adj.items() for t in children]

    @property
    def node_count(self) -> int:
        return len(self._adj)

    @property
    def edge_count(self) -> int:
        return len(self._edges)

    def out_degree(self, node_id: str) -> int:
        return len(self._adj[node_id])

    def in_degrees(self) -> dict[str, int]:
        """How many edges point INTO each node. O(V + E)."""
        degree = {n: 0 for n in self._adj}
        for children in self._adj.values():
            for child in children:
                degree[child] += 1
        return degree

    def stats(self) -> dict:
        v, e = self.node_count, self.edge_count
        out = [len(c) for c in self._adj.values()]
        return {
            "nodes": v,
            "edges": e,
            "leaf_nodes": sum(1 for d in out if d == 0),
            "max_out_degree": max(out, default=0),
            "average_out_degree": round(e / v, 3) if v else 0.0,
            "density": round(e / (v * (v - 1)), 6) if v > 1 else 0.0,
        }
