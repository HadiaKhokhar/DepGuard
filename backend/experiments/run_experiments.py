"""Performance experiments for DepGuard's data structures and algorithms.

Run from backend/ with the venv active:
    python -m experiments.run_experiments               (synthetic graphs only)
    python -m experiments.run_experiments --scan-id 17  (also measure a REAL scan)

Every number is MEASURED by this script and written to docs/performance_results.md
and docs/performance_results.json. Nothing is typed in by hand.
  - Operation counts are deterministic (same on every machine).
  - Times depend on this computer; they are the median of several runs.
Synthetic graphs: a layered DAG; node i points to 1-5 random nodes among the next 60
(seed 1), plus PROJECT -> the first 10 nodes. V = nodes, E = edges actually stored.
"""
import argparse
import json
import platform
import random
import statistics
import sys
import time
from pathlib import Path

from app.algorithms.baselines import insertion_sort, linear_search
from app.algorithms.bfs import bfs
from app.algorithms.binary_search import binary_search
from app.algorithms.dfs import dfs
from app.algorithms.graph import DirectedGraph
from app.algorithms.merge_sort import merge_sort_traced
from app.algorithms.trace import StepRecorder

GRAPH_SIZES = [1_000, 5_000, 10_000, 20_000, 50_000]
SEARCH_SIZES = [100, 1_000, 10_000, 100_000]
SORT_SIZES = [100, 500, 1_000, 2_000, 4_000]
MERGE_ONLY_SIZES = [8_000, 16_000, 32_000]
SEARCH_TARGETS = 200


def median_ms(fn, repeat=5):
    times = []
    for _ in range(repeat):
        start = time.perf_counter()
        fn()
        times.append((time.perf_counter() - start) * 1000)
    return statistics.median(times)


def synthetic_edges(n, seed=1):
    rng = random.Random(seed)
    edges = [("PROJECT", f"n{i}") for i in range(min(10, n))]
    for i in range(n - 1):
        for _ in range(rng.randint(1, 5)):
            edges.append((f"n{i}", f"n{rng.randint(i + 1, min(n - 1, i + 60))}"))
    return edges


def build_graph(edges):
    g = DirectedGraph()
    for s, t in edges:
        g.add_edge(s, t)
    return g


def exp_graph_construction():
    rows = []
    for n in GRAPH_SIZES:
        edges = synthetic_edges(n)
        g = build_graph(edges)
        rows.append({"V": g.node_count, "E": g.edge_count, "build_ms": round(median_ms(lambda: build_graph(edges)), 2)})
    return rows


def exp_bfs_dfs(graphs):
    rows = []
    for n, g in graphs:
        b = bfs(g, "PROJECT", StepRecorder(0))
        d = dfs(g, "PROJECT", recorder=StepRecorder(0))
        rows.append({
            "V": g.node_count, "E": g.edge_count, "visited": b.visited_count,
            "bfs_operations": b.operations, "dfs_operations": d.operations,
            "bfs_ms": round(median_ms(lambda: bfs(g, "PROJECT", StepRecorder(0))), 2),
            "dfs_ms": round(median_ms(lambda: dfs(g, "PROJECT", recorder=StepRecorder(0))), 2),
        })
    return rows


def exp_search():
    rows = []
    rng = random.Random(2)
    for n in SEARCH_SIZES:
        data = [f"pkg{i:07d}@1.0.0" for i in range(n)]            # already sorted
        targets = [data[rng.randrange(n)] for _ in range(SEARCH_TARGETS)]
        lin = [linear_search(data, t)[1] for t in targets]
        binary = [binary_search(data, t, recorder=StepRecorder(0)).comparisons for t in targets]
        rows.append({
            "n": n, "targets": SEARCH_TARGETS,
            "linear_avg_comparisons": round(statistics.mean(lin), 1),
            "binary_avg_comparisons": round(statistics.mean(binary), 1),
            "linear_ms": round(median_ms(lambda: [linear_search(data, t) for t in targets], 3), 2),
            "binary_ms": round(median_ms(lambda: [binary_search(data, t, recorder=StepRecorder(0)) for t in targets], 3), 2),
        })
    return rows


def exp_sort():
    rows = []
    for n in SORT_SIZES + MERGE_ONLY_SIZES:
        rng = random.Random(n)
        data = [rng.randint(0, 10 * n) for _ in range(n)]
        row = {"n": n, "merge_comparisons": merge_sort_traced(data).comparisons,
               "merge_ms": round(median_ms(lambda: merge_sort_traced(data), 3), 2)}
        if n in SORT_SIZES:
            row["insertion_comparisons"] = insertion_sort(data)[1]
            row["insertion_ms"] = round(median_ms(lambda: insertion_sort(data), 3), 2)
        rows.append(row)
    return rows


def real_scan(scan_id):
    from sqlalchemy import func, select

    from app.database.session import SessionLocal
    from app.models import Dependency, Finding
    from app.services.graph_service import ROOT_ID, load_graph

    with SessionLocal() as db:
        sg = load_graph(db, scan_id)
        deps = db.scalar(select(func.count()).select_from(Dependency).where(Dependency.scan_id == scan_id))
        findings = db.scalar(select(func.count()).select_from(Finding).where(Finding.scan_id == scan_id))
    g = sg.graph
    b = bfs(g, ROOT_ID, StepRecorder(0))
    d = dfs(g, ROOT_ID, recorder=StepRecorder(0))
    return {"scan_id": scan_id, "dependencies": deps, "findings": findings, "V": g.node_count, "E": g.edge_count,
            "bfs_operations": b.operations, "dfs_operations": d.operations,
            "bfs_ms": round(median_ms(lambda: bfs(g, ROOT_ID, StepRecorder(0)), 9), 3),
            "dfs_ms": round(median_ms(lambda: dfs(g, ROOT_ID, recorder=StepRecorder(0)), 9), 3)}


def md_table(rows, columns):
    head = "| " + " | ".join(columns.values()) + " |\n|" + "---|" * len(columns) + "\n"
    body = "".join("| " + " | ".join(str(r.get(k, "n/a")) for k in columns) + " |\n" for r in rows)
    return head + body


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--scan-id", type=int, default=None)
    args = parser.parse_args()

    print("Building synthetic graphs...", flush=True)
    graphs = [(n, build_graph(synthetic_edges(n))) for n in GRAPH_SIZES]
    print("Graph construction...", flush=True)
    construction = exp_graph_construction()
    print("BFS vs DFS...", flush=True)
    traversal = exp_bfs_dfs(graphs)
    print("Linear vs binary search...", flush=True)
    search = exp_search()
    print("Insertion sort vs merge sort (insertion is O(n^2), be patient)...", flush=True)
    sorting = exp_sort()
    real = real_scan(args.scan_id) if args.scan_id else None

    env = {"python": sys.version.split()[0], "platform": platform.platform(), "processor": platform.processor() or "unknown"}
    results = {"environment": env, "graph_construction": construction, "bfs_vs_dfs": traversal,
               "search": search, "sorting": sorting, "real_scan": real}

    docs = Path(__file__).resolve().parents[2] / "docs"
    docs.mkdir(exist_ok=True)
    (docs / "performance_results.json").write_text(json.dumps(results, indent=2))

    text = "# DepGuard performance experiments\n\n"
    text += ("Generated by `python -m experiments.run_experiments`. All values are measured, not estimated.\n"
             "Operation counts are deterministic; times depend on the machine and are medians of several runs.\n\n"
             f"Environment: Python {env['python']}, {env['platform']}.\n\n"
             "Synthetic graphs are layered DAGs (seed 1): node i points to 1-5 random nodes among the next 60, "
             "plus PROJECT pointing to the first 10 nodes. V is the node count and E the stored edge count.\n\n")
    text += "## 1. Graph construction (adjacency list)\n\n" + md_table(construction, {"V": "V", "E": "E", "build_ms": "Build time (ms)"})
    text += "\n## 2. BFS vs DFS from PROJECT\n\n" + md_table(traversal, {
        "V": "V", "E": "E", "visited": "Visited", "bfs_operations": "BFS ops", "dfs_operations": "DFS ops",
        "bfs_ms": "BFS ms", "dfs_ms": "DFS ms"})
    text += "\n## 3. Linear search vs binary search (sorted package index)\n\n" + md_table(search, {
        "n": "n", "targets": "Targets", "linear_avg_comparisons": "Linear avg comparisons",
        "binary_avg_comparisons": "Binary avg comparisons", "linear_ms": "Linear total ms", "binary_ms": "Binary total ms"})
    text += "\n## 4. Insertion sort vs merge sort (random integers)\n\n" + md_table(sorting, {
        "n": "n", "insertion_comparisons": "Insertion comparisons", "merge_comparisons": "Merge comparisons",
        "insertion_ms": "Insertion ms", "merge_ms": "Merge ms"})
    text += "\n(`n/a` = insertion sort was not run at that size because it is O(n^2).)\n"
    if real:
        text += "\n## 5. A real DepGuard scan\n\n" + md_table([real], {
            "scan_id": "Scan", "dependencies": "Dependencies", "findings": "Findings", "V": "V", "E": "E",
            "bfs_operations": "BFS ops", "dfs_operations": "DFS ops", "bfs_ms": "BFS ms", "dfs_ms": "DFS ms"})
    (docs / "performance_results.md").write_text(text)
    print("\n" + text)
    print(f"Written to {docs / 'performance_results.md'}")


if __name__ == "__main__":
    main()
