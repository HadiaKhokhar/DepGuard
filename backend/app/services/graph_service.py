"""Connects stored scan data to the DSA engine and shapes the API responses.

build_scan_graph() is a PURE function (no database), so it is easy to unit test.
load_graph() is the thin database wrapper around it.
"""
from dataclasses import dataclass
from typing import NamedTuple

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.algorithms.bfs import bfs
from app.algorithms.dfs import detect_cycles, dfs, find_paths
from app.algorithms.graph import DirectedGraph
from app.algorithms.hashmap import PackageIndex
from app.algorithms.merge_sort import merge_sort
from app.algorithms.topological_sort import topological_sort
from app.algorithms.trace import StepRecorder
from app.models import Dependency, DependencyEdge

ROOT_ID = "PROJECT"
ORDER_LIMIT = 500


class DepRow(NamedTuple):
    id: int
    key: str
    name: str
    version: str | None
    is_direct: bool
    scope: str


@dataclass
class ScanGraph:
    graph: DirectedGraph
    index: PackageIndex


def build_scan_graph(deps: list[DepRow], edges: list[tuple[int | None, int]]) -> ScanGraph:
    graph = DirectedGraph()
    index = PackageIndex()
    graph.add_node(ROOT_ID, kind="root", name="Project root", version=None,
                   is_direct=False, scope="production", db_id=None)

    key_by_id: dict[int, str] = {}
    for d in deps:
        key_by_id[d.id] = d.key
        graph.add_node(d.key, kind="package", name=d.name, version=d.version,
                       is_direct=d.is_direct, scope=d.scope, db_id=d.id)
        index.add(d.key, d.name, d.id)

    for parent_id, child_id in edges:
        source = ROOT_ID if parent_id is None else key_by_id.get(parent_id)
        target = key_by_id.get(child_id)
        if source is not None and target is not None:
            graph.add_edge(source, target)
    return ScanGraph(graph, index)


def load_graph(db: Session, scan_id: int) -> ScanGraph:
    rows = db.execute(
        select(Dependency.id, Dependency.package_key, Dependency.name,
               Dependency.resolved_version, Dependency.is_direct, Dependency.scope)
        .where(Dependency.scan_id == scan_id).order_by(Dependency.id)
    ).all()
    edge_rows = db.execute(
        select(DependencyEdge.parent_id, DependencyEdge.child_id)
        .where(DependencyEdge.scan_id == scan_id).order_by(DependencyEdge.id)
    ).all()
    return build_scan_graph([DepRow(*r) for r in rows], [(p, c) for p, c in edge_rows])


def node_info(sg: ScanGraph, key: str) -> dict:
    data = sg.graph.node_data(key)
    return {"key": key, "name": data.get("name"), "version": data.get("version")}


def resolve_node(sg: ScanGraph, text: str) -> str:
    """Accepts a package key ('lodash@4.17.21'), a plain name ('lodash') or 'PROJECT'."""
    raw = text.strip()
    for candidate in (raw, raw.lower()):
        if sg.graph.has_node(candidate):
            return candidate
    keys = sg.index.keys_for_name(raw)
    if keys:
        return keys[0]
    raise LookupError("That package is not in this scan's dependency graph.")


# ---- graph for Cytoscape ---------------------------------------------------
def graph_payload(sg: ScanGraph, max_nodes: int) -> dict:
    g = sg.graph
    result = bfs(g, ROOT_ID, StepRecorder(0))
    ordered = list(result.order)                 # BFS order: nearest-to-root first
    reached = set(ordered)
    ordered += [n for n in g.nodes() if n not in reached]
    included = ordered[:max_nodes]
    inside = set(included)

    nodes = []
    for key in included:
        data = g.node_data(key)
        version = data.get("version")
        name = data.get("name")
        nodes.append({
            "id": key,
            "label": "PROJECT" if key == ROOT_ID else (f"{name}@{version}" if version else name),
            "kind": data.get("kind", "package"),
            "name": name,
            "version": version,
            "is_direct": bool(data.get("is_direct")),
            "scope": data.get("scope"),
            "depth": result.distance.get(key),
            "db_id": data.get("db_id"),
        })
    edges = [{"source": s, "target": t} for s, t in g.edges() if s in inside and t in inside]

    cycles = detect_cycles(g, max_cycles=5)
    stats = {
        **g.stats(),
        "reachable_from_root": result.visited_count,
        "max_depth": max(result.distance.values(), default=0),
        "has_cycle": bool(cycles),
        "cycle_examples": cycles[:3],
    }
    return {"nodes": nodes, "edges": edges, "stats": stats,
            "total_nodes": g.node_count, "truncated": len(ordered) > max_nodes}


# ---- algorithm reports (used by the Algorithm Lab) --------------------------
def _complexity(sg: ScanGraph, time: str, space: str) -> dict:
    return {"time": time, "space": space, "V": sg.graph.node_count, "E": sg.graph.edge_count}


def bfs_report(sg: ScanGraph, target: str | None) -> dict:
    result = bfs(sg.graph, ROOT_ID, StepRecorder())
    report = {
        "algorithm": "bfs",
        "start": ROOT_ID,
        "traversal_order": result.order[:ORDER_LIMIT],
        "order_truncated": len(result.order) > ORDER_LIMIT,
        "visited_count": result.visited_count,
        "max_depth": max(result.distance.values(), default=0),
        "operations": result.operations,
        "steps": result.steps,
        "steps_truncated": result.truncated,
        "complexity": _complexity(sg, "O(V + E)", "O(V)"),
        "target": None,
        "shortest_path": None,
    }
    if target:
        key = resolve_node(sg, target)
        path = result.path_to(key)
        report["target"] = key
        report["shortest_path"] = [node_info(sg, k) for k in path] if path else None
        report["path_length"] = len(path) - 1 if path else None
    return report


def dfs_report(sg: ScanGraph) -> dict:
    result = dfs(sg.graph, ROOT_ID, recorder=StepRecorder())
    return {
        "algorithm": "dfs",
        "start": ROOT_ID,
        "traversal_order": result.order[:ORDER_LIMIT],
        "order_truncated": len(result.order) > ORDER_LIMIT,
        "visited_count": result.visited_count,
        "operations": result.operations,
        "cycles": result.cycles,
        "has_cycle": bool(result.cycles),
        "steps": result.steps,
        "steps_truncated": result.truncated,
        "complexity": _complexity(sg, "O(V + E)", "O(V)"),
    }


def topo_report(sg: ScanGraph) -> dict:
    result = topological_sort(sg.graph, StepRecorder())
    return {
        "algorithm": "topological_sort",
        "order": result.order[:ORDER_LIMIT],
        "order_truncated": len(result.order) > ORDER_LIMIT,
        "output_count": len(result.order),
        "has_cycle": result.has_cycle,
        "remaining_count": len(result.remaining),
        "remaining": result.remaining[:50],
        "initial_indegrees": dict(list(result.initial_indegrees.items())[:50]),
        "install_order_preview": list(reversed(result.order))[:50],
        "operations": result.operations,
        "steps": result.steps,
        "steps_truncated": result.truncated,
        "complexity": _complexity(sg, "O(V + E)", "O(V)"),
    }


def package_paths(sg: ScanGraph, key: str, max_paths: int = 5) -> dict:
    """Shortest path (BFS) plus other root->package chains (DFS), sorted by length (merge sort)."""
    result = bfs(sg.graph, ROOT_ID, StepRecorder(0))
    shortest = result.path_to(key)
    paths, complete = find_paths(sg.graph, ROOT_ID, key, max_paths=max_paths)
    paths = merge_sort(paths, key=len)
    return {
        "target": node_info(sg, key),
        "reachable": shortest is not None,
        "shortest_path": [node_info(sg, k) for k in shortest] if shortest else None,
        "paths": [[node_info(sg, k) for k in p] for p in paths],
        "paths_complete": complete,
        "max_paths": max_paths,
    }
