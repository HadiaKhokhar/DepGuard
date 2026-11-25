import random

import pytest

from app.algorithms.baselines import insertion_sort, linear_search
from app.algorithms.bfs import bfs
from app.algorithms.binary_search import binary_search, is_sorted
from app.algorithms.dfs import detect_cycles, dfs, find_paths
from app.algorithms.graph import DirectedGraph
from app.algorithms.hashmap import PackageIndex
from app.algorithms.merge_sort import merge_sort, merge_sort_traced
from app.algorithms.priority_queue import MinHeap, finding_priority
from app.algorithms.topological_sort import topological_sort
from app.algorithms.trace import StepRecorder

TREE = [("P", "A"), ("P", "B"), ("A", "C"), ("A", "D"), ("D", "F"), ("B", "E")]


def build(edges, nodes=()):
    g = DirectedGraph()
    for n in nodes:
        g.add_node(n)
    for s, t in edges:
        g.add_edge(s, t)
    return g


# ---------------------------------------------------------------- graph
def test_empty_graph():
    g = DirectedGraph()
    assert g.node_count == 0 and g.edge_count == 0
    assert g.stats()["density"] == 0.0
    assert g.in_degrees() == {}


def test_duplicates_are_ignored():
    g = DirectedGraph()
    assert g.add_node("A") is True
    assert g.add_node("A") is False
    assert g.add_edge("A", "B") is True
    assert g.add_edge("A", "B") is False
    assert g.edge_count == 1 and g.neighbors("A") == ["B"]


def test_adjacency_list_and_degrees():
    g = build(TREE)
    assert g.adjacency_list()["A"] == ["C", "D"]
    assert g.in_degrees()["F"] == 1 and g.in_degrees()["P"] == 0
    assert g.stats()["leaf_nodes"] == 3       # C, F, E


def test_unknown_node_raises():
    with pytest.raises(KeyError):
        DirectedGraph().neighbors("nope")


# ---------------------------------------------------------------- bfs
def test_bfs_order_distance_and_path():
    r = bfs(build(TREE), "P", StepRecorder())
    assert r.order == ["P", "A", "B", "C", "D", "E", "F"]
    assert r.distance["F"] == 3
    assert r.path_to("F") == ["P", "A", "D", "F"]
    assert r.visited_count == 7
    assert r.operations == 7 + 6              # V dequeues + E edge checks


def test_bfs_single_node_and_unknown_start():
    r = bfs(build([], nodes=["X"]), "X")
    assert r.order == ["X"] and r.path_to("X") == ["X"]
    with pytest.raises(KeyError):
        bfs(build([], nodes=["X"]), "nope")


def test_bfs_disconnected_part_is_not_visited():
    g = build([("P", "A"), ("Z", "Y")])
    r = bfs(g, "P")
    assert set(r.order) == {"P", "A"}
    assert r.path_to("Y") is None


def test_bfs_finds_shortest_of_multiple_paths():
    g = build([("P", "A"), ("A", "T"), ("P", "B"), ("B", "C"), ("C", "T")])
    assert bfs(g, "P").path_to("T") == ["P", "A", "T"]


def test_bfs_terminates_on_cycle():
    g = build([("P", "A"), ("A", "B"), ("B", "A")])
    assert bfs(g, "P").visited_count == 3


def test_trace_is_limited_but_result_is_complete():
    g = build([("P", f"n{i}") for i in range(100)])
    r = bfs(g, "P", StepRecorder(limit=10))
    assert len(r.steps) == 10 and r.truncated is True
    assert r.visited_count == 101


# ---------------------------------------------------------------- dfs
def test_dfs_order_and_finish_order():
    r = dfs(build(TREE), "P")
    assert r.order == ["P", "A", "C", "D", "F", "B", "E"]
    assert r.finish_order.index("F") < r.finish_order.index("D") < r.finish_order.index("A")
    assert r.cycles == []


def test_dfs_detects_cycle_and_self_loop():
    r = dfs(build([("A", "B"), ("B", "C"), ("C", "A")]), "A")
    assert r.cycles == [["A", "B", "C", "A"]]
    assert dfs(build([("A", "A")]), "A").cycles == [["A", "A"]]


def test_dfs_diamond_is_not_a_cycle():
    g = build([("P", "A"), ("P", "B"), ("A", "T"), ("B", "T")])
    assert dfs(g, "P").cycles == []


def test_detect_cycles_in_disconnected_component():
    g = build([("P", "A"), ("X", "Y"), ("Y", "X")])
    assert detect_cycles(g) == [["X", "Y", "X"]]
    assert detect_cycles(build(TREE)) == []
    assert detect_cycles(DirectedGraph()) == []


def test_dfs_deep_chain_does_not_hit_recursion_limit():
    g = build([(f"n{i}", f"n{i + 1}") for i in range(5000)])
    assert dfs(g, "n0", recorder=StepRecorder(0)).visited_count == 5001


def test_find_paths_multiple_and_limits():
    g = build([("P", "A"), ("P", "B"), ("A", "T"), ("B", "T")])
    paths, complete = find_paths(g, "P", "T")
    assert sorted(paths) == [["P", "A", "T"], ["P", "B", "T"]] and complete is True
    limited, complete = find_paths(g, "P", "T", max_paths=1)
    assert len(limited) == 1 and complete is False


def test_find_paths_none_and_cycle_safe():
    assert find_paths(build([("P", "A")], nodes=["T"]), "P", "T") == ([], True)
    g = build([("P", "A"), ("A", "P"), ("A", "T")])
    assert find_paths(g, "P", "T")[0] == [["P", "A", "T"]]
    assert find_paths(g, "P", "P")[0] == [["P"]]


# ---------------------------------------------------------------- topological sort
def test_topological_order_respects_every_edge():
    g = build(TREE)
    r = topological_sort(g)
    assert r.order == ["P", "A", "B", "C", "D", "E", "F"] and r.has_cycle is False
    position = {n: i for i, n in enumerate(r.order)}
    assert all(position[s] < position[t] for s, t in g.edges())


def test_topological_sort_reports_cycle():
    r = topological_sort(build([("R", "A"), ("A", "B"), ("B", "A")]))
    assert r.has_cycle is True
    assert r.order == ["R"] and r.remaining == ["A", "B"]


def test_topological_sort_empty_and_single():
    assert topological_sort(DirectedGraph()).order == []
    assert topological_sort(build([], nodes=["X"])).order == ["X"]


# ---------------------------------------------------------------- heap
def test_heap_pops_in_priority_order():
    h = MinHeap()
    for p in [5, 3, 8, 1, 9, 2]:
        h.push(p, f"i{p}")
    assert h.peek() == (1, "i1")
    assert [h.pop()[0] for _ in range(6)] == [1, 2, 3, 5, 8, 9]
    assert h.is_empty()


def test_heap_equal_priorities_are_fifo():
    h = MinHeap()
    for name in "abc":
        h.push(1, name)
    assert [h.pop()[1] for _ in range(3)] == ["a", "b", "c"]


def test_heap_empty_errors():
    with pytest.raises(IndexError):
        MinHeap().pop()
    with pytest.raises(IndexError):
        MinHeap().peek()


def test_heap_invariant_holds_for_random_data():
    rng = random.Random(7)
    h = MinHeap()
    for _ in range(200):
        h.push(rng.randint(0, 50), None)
        assert all(
            (h._data[(i - 1) // 2][0], h._data[(i - 1) // 2][1]) <= (h._data[i][0], h._data[i][1])
            for i in range(1, len(h))
        )


def test_finding_priority_orders_severity_then_risk():
    h = MinHeap()
    h.push(finding_priority("low", 9.0), "low")
    h.push(finding_priority("critical", 1.0), "crit-low-risk")
    h.push(finding_priority("high", 8.0), "high")
    h.push(finding_priority("critical", 9.5), "crit-high-risk")
    h.push(finding_priority("weird", 9.9), "unknown")
    assert [h.pop()[1] for _ in range(5)] == ["crit-high-risk", "crit-low-risk", "high", "low", "unknown"]


# ---------------------------------------------------------------- merge sort
@pytest.mark.parametrize("data", [[], [1], [2, 1], [3, 3, 3], [5, 4, 3, 2, 1], [1, 2, 3, 4, 5]])
def test_merge_sort_small_cases(data):
    assert merge_sort(data) == sorted(data)
    assert merge_sort(data, reverse=True) == sorted(data, reverse=True)


def test_merge_sort_matches_builtin_on_random_data():
    rng = random.Random(1)
    data = [rng.randint(0, 1000) for _ in range(500)]
    assert merge_sort(data) == sorted(data)
    assert merge_sort(data, reverse=True) == sorted(data, reverse=True)


def test_merge_sort_is_stable_both_directions():
    items = [("a", 1), ("b", 1), ("c", 0), ("d", 1)]
    assert merge_sort(items, key=lambda x: x[1]) == [("c", 0), ("a", 1), ("b", 1), ("d", 1)]
    assert merge_sort(items, key=lambda x: x[1], reverse=True) == [("a", 1), ("b", 1), ("d", 1), ("c", 0)]


def test_merge_sort_does_not_modify_input_and_counts_comparisons():
    data = list(range(64, 0, -1))
    copy = list(data)
    result = merge_sort_traced(data, recorder=StepRecorder())
    assert data == copy and result.items == sorted(copy)
    assert 0 < result.comparisons <= 64 * 6
    assert {s["op"] for s in result.steps} == {"split", "merge"}


# ---------------------------------------------------------------- binary search
def test_binary_search_found_everywhere():
    data = [1, 3, 5, 7, 9, 11]
    for i, value in enumerate(data):
        assert binary_search(data, value).index == i


def test_binary_search_not_found_empty_single():
    assert binary_search([1, 3, 5], 4).found is False
    assert binary_search([], 1).index == -1
    assert binary_search([7], 7).index == 0
    assert binary_search([7], 8).found is False


def test_binary_search_strings_and_key():
    names = ["a@1", "b@1", "c@1", "d@1"]
    assert binary_search(names, "c@1").index == 2
    pairs = [(1, "x"), (4, "y"), (9, "z")]
    assert binary_search(pairs, 4, key=lambda p: p[0]).index == 1


def test_binary_search_is_logarithmic():
    data = list(range(1000))
    assert binary_search(data, 999).comparisons <= 10
    assert binary_search(data, -5).comparisons <= 10


def test_binary_search_verify_rejects_unsorted():
    assert is_sorted([1, 2, 2, 3]) and not is_sorted([2, 1])
    with pytest.raises(ValueError):
        binary_search([3, 1, 2], 1, verify=True)


def test_binary_search_steps_show_range_shrinking():
    steps = binary_search(list(range(100)), 70, recorder=StepRecorder()).steps
    assert steps[0]["low"] == 0 and steps[0]["high"] == 99
    assert steps[-1]["result"] == "found"


# ---------------------------------------------------------------- hashmap + baselines
def test_package_index_dedup_and_name_lookup():
    idx = PackageIndex()
    assert idx.add("d@1.0.0", "d", 1) is True
    assert idx.add("d@1.0.0", "d", 2) is False
    assert idx.add("d@2.0.0", "D", 3) is True
    assert len(idx) == 2 and "d@1.0.0" in idx and idx.get("d@1.0.0") == 1
    assert idx.keys_for_name("d") == ["d@1.0.0", "d@2.0.0"]
    assert idx.keys_for_name("missing") == []


def test_baselines_match_expected():
    rng = random.Random(3)
    data = [rng.randint(0, 100) for _ in range(100)]
    assert insertion_sort(data)[0] == sorted(data)
    assert insertion_sort(sorted(data))[1] == 99          # already sorted: n - 1 comparisons
    assert linear_search([4, 5, 6], 6) == (2, 3)
    assert linear_search([4, 5, 6], 9) == (-1, 3)
