from app.services import graph_service as gs
from app.services import lab_service
from app.services.dependency_service import extract_dependencies
from app.tests.test_parsers import NPM_V3, PKG


def scan_graph():
    result = extract_dependencies({"package.json": PKG, "package-lock.json": NPM_V3})
    ids = {key: i for i, key in enumerate(result.packages, start=1)}
    deps = [
        gs.DepRow(ids[k], k, r.name, r.version, r.is_direct, r.scope)
        for k, r in result.packages.items()
    ]
    edges = [(None if p is None else ids[p], ids[c]) for (p, c) in result.edges]
    return gs.build_scan_graph(deps, edges)


def test_graph_matches_extraction():
    sg = scan_graph()
    stats = sg.graph.stats()
    assert stats["nodes"] == 6 and stats["edges"] == 5       # 5 packages + PROJECT; 3 root edges + 2
    assert sg.graph.neighbors("PROJECT") == ["a@1.0.0", "b@2.0.0", "c@3.0.0"]


def test_shortest_path_picks_the_correct_copy():
    report = gs.bfs_report(scan_graph(), "d@2.0.0")
    assert [n["key"] for n in report["shortest_path"]] == ["PROJECT", "b@2.0.0", "d@2.0.0"]
    assert report["path_length"] == 2 and report["visited_count"] == 6


def test_target_can_be_a_plain_name():
    report = gs.bfs_report(scan_graph(), "a")
    assert report["target"] == "a@1.0.0"


def test_unknown_target_raises_lookup_error():
    try:
        gs.bfs_report(scan_graph(), "nope")
    except LookupError:
        return
    raise AssertionError("expected LookupError")


def test_dfs_and_topo_reports_on_acyclic_graph():
    sg = scan_graph()
    assert gs.dfs_report(sg)["has_cycle"] is False
    topo = gs.topo_report(sg)
    assert topo["has_cycle"] is False and topo["output_count"] == 6


def test_package_paths():
    out = gs.package_paths(scan_graph(), "d@1.0.0")
    assert out["reachable"] and out["paths_complete"]
    assert [n["name"] for n in out["paths"][0]] == ["Project root", "a", "d"]


def test_graph_payload_and_truncation():
    sg = scan_graph()
    full = gs.graph_payload(sg, 100)
    assert len(full["nodes"]) == 6 and len(full["edges"]) == 5 and full["truncated"] is False
    depth = {n["id"]: n["depth"] for n in full["nodes"]}
    assert depth["PROJECT"] == 0 and depth["d@1.0.0"] == 2
    small = gs.graph_payload(sg, 3)
    assert small["truncated"] is True and len(small["nodes"]) == 3 and len(small["edges"]) == 2


def test_lab_heap_merge_sort_binary_search():
    sg = scan_graph()
    heap = lab_service.heap_lab(sg, 4)
    assert heap["extraction_order"] == ["a@1.0.0", "b@2.0.0", "c@3.0.0", "d@1.0.0"]
    assert len(heap["steps"]) == 8

    ms = lab_service.merge_sort_lab(sg, 5, reverse=False)
    assert ms["sorted"] == sorted(ms["original"])

    found = lab_service.binary_search_lab(sg, "D@2.0.0")      # input is normalized
    assert found["found"] is True and found["index"] >= 0
    missing = lab_service.binary_search_lab(sg, "zzz@9.9.9")
    assert missing["found"] is False
