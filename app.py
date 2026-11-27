"""Mini-Courier Planner: parcel selection and delivery route planning."""
from __future__ import annotations

import argparse
import csv
import heapq
import json
import math
import random
import time
from pathlib import Path


def read_parcels(path: Path) -> list[dict]:
    with path.open(newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    parcels = []
    seen = set()
    for row in rows:
        p = {"id": row["id"], "destination": row["destination"],
             "weight": int(row["weight"]), "priority": int(row["priority"]),
             "deadline": int(row["deadline_hour"])}
        if p["id"] in seen or p["weight"] <= 0 or p["priority"] <= 0:
            raise ValueError("Parcel IDs must be unique; weight and priority must be positive")
        seen.add(p["id"])
        parcels.append(p)
    return parcels


def read_graph(path: Path) -> dict[str, dict[str, float]]:
    graph: dict[str, dict[str, float]] = {}
    with path.open(newline="", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            a, b, d = row["from"], row["to"], float(row["distance_km"])
            if d <= 0:
                raise ValueError("Road distances must be positive")
            graph.setdefault(a, {})[b] = d
            graph.setdefault(b, {})[a] = d
    return graph


def dijkstra(graph: dict[str, dict[str, float]], source: str):
    """Return shortest distances and predecessors using a min-heap."""
    dist = {node: math.inf for node in graph}
    prev: dict[str, str | None] = {node: None for node in graph}
    dist[source] = 0.0
    queue = [(0.0, source)]
    while queue:
        cost, node = heapq.heappop(queue)
        if cost != dist[node]:
            continue
        for neighbor, edge in graph[node].items():
            candidate = cost + edge
            if candidate < dist[neighbor]:
                dist[neighbor] = candidate
                prev[neighbor] = node
                heapq.heappush(queue, (candidate, neighbor))
    return dist, prev


def path_to(prev: dict[str, str | None], target: str) -> list[str]:
    path, node = [], target
    while node is not None:
        path.append(node)
        node = prev[node]
    return list(reversed(path))


def knapsack(parcels: list[dict], capacity: int):
    """0/1 knapsack maximizing priority points, with deterministic reconstruction."""
    n = len(parcels)
    dp = [[0] * (capacity + 1) for _ in range(n + 1)]
    for i, p in enumerate(parcels, 1):
        for cap in range(capacity + 1):
            dp[i][cap] = dp[i - 1][cap]
            if p["weight"] <= cap:
                dp[i][cap] = max(dp[i][cap], dp[i - 1][cap - p["weight"]] + p["priority"])
    chosen, cap = [], capacity
    for i in range(n, 0, -1):
        if dp[i][cap] != dp[i - 1][cap]:
            p = parcels[i - 1]
            chosen.append(p)
            cap -= p["weight"]
    chosen.reverse()
    return chosen, dp[n][capacity]


def merge_sort_parcels(parcels: list[dict]) -> list[dict]:
    """Stable merge sort by deadline, descending priority, and parcel ID."""
    if len(parcels) <= 1:
        return parcels[:]
    mid = len(parcels) // 2
    left = merge_sort_parcels(parcels[:mid])
    right = merge_sort_parcels(parcels[mid:])
    merged, i, j = [], 0, 0
    key = lambda p: (p["deadline"], -p["priority"], p["id"])
    while i < len(left) and j < len(right):
        if key(left[i]) <= key(right[j]):
            merged.append(left[i]); i += 1
        else:
            merged.append(right[j]); j += 1
    return merged + left[i:] + right[j:]


def nearest_neighbor(tour_nodes: list[str], distances: dict[str, dict[str, float]], depot: str):
    unvisited = set(tour_nodes) - {depot}
    route, current, length = [depot], depot, 0.0
    while unvisited:
        nxt = min(unvisited, key=lambda node: (distances[current][node], node))
        length += distances[current][nxt]
        route.append(nxt)
        unvisited.remove(nxt)
        current = nxt
    if current != depot:
        length += distances[current][depot]
        route.append(depot)
    return route, length


def plan(parcels, graph, capacity, depot):
    if depot not in graph:
        raise ValueError(f"Depot {depot!r} is not in the road graph")
    unknown = sorted({p["destination"] for p in parcels} - set(graph))
    if unknown:
        raise ValueError(f"Parcel destinations absent from graph: {unknown}")
    prioritized = merge_sort_parcels(parcels)
    packed, value = knapsack(parcels, capacity)
    selected_destinations = sorted({p["destination"] for p in packed})
    needed = {depot, *selected_destinations}
    shortest, paths = {}, {}
    for source in needed:
        ds, prev = dijkstra(graph, source)
        shortest[source] = ds
        paths[source] = prev
    for a in needed:
        for b in needed:
            if math.isinf(shortest[a][b]):
                raise ValueError(f"No road path connects {a} and {b}")
    route, distance = nearest_neighbor(list(needed), shortest, depot)
    return {"prioritized": prioritized, "selected": packed, "value": value,
            "total_weight": sum(p["weight"] for p in packed), "capacity": capacity,
            "route": route, "route_distance_km": distance,
            "shortest_paths": {f"{depot}->{n}": path_to(paths[depot], n) for n in selected_destinations},
            "shortest_distances_km": {n: shortest[depot][n] for n in selected_destinations}}


def print_plan(result):
    print("MINI-COURIER PLANNER")
    print("Priority order (earliest deadline first):")
    for p in result["prioritized"]:
        print(f'  {p["id"]}: deadline {p["deadline"]}h, priority {p["priority"]}, {p["weight"]} kg')
    print(f'\nPacked parcels: {", ".join(p["id"] for p in result["selected"]) or "none"}')
    print(f'Packing: {result["total_weight"]}/{result["capacity"]} kg; priority value {result["value"]}')
    print("\nShortest paths from depot:")
    for label, route in result["shortest_paths"].items():
        destination = label.split("->", 1)[1]
        print(f'  {label}: {" -> ".join(route)} ({result["shortest_distances_km"][destination]:.1f} km)')
    print(f'\nNearest-neighbor tour: {" -> ".join(result["route"])}')
    print(f'Estimated tour distance: {result["route_distance_km"]:.1f} km')


def benchmark(output: Path, seed=2501730006):
    """Generate repeatable synthetic instances; timings are illustrative local runs."""
    rng = random.Random(seed)
    records = []
    for n in (10, 25, 50, 100, 200):
        parcels = [{"id": f"P{i:03}", "destination": f"D{i:03}",
                    "weight": rng.randint(1, 10), "priority": rng.randint(1, 100),
                    "deadline": rng.randint(1, 48)} for i in range(n)]
        cap = max(10, n * 3)
        t0 = time.perf_counter(); merge_sort_parcels(parcels); sort_s = time.perf_counter()-t0
        t0 = time.perf_counter(); knapsack(parcels, cap); dp_s = time.perf_counter()-t0
        # Sparse connected ring plus random extra roads, giving Dijkstra a realistic adjacency-list input.
        nodes = ["Depot"] + [f"D{i:03}" for i in range(n)]
        graph = {node: {} for node in nodes}
        for i in range(len(nodes)):
            a, b = nodes[i], nodes[(i+1) % len(nodes)]
            w = rng.randint(2, 20); graph[a][b] = w; graph[b][a] = w
        for _ in range(2*n):
            a, b = rng.sample(nodes, 2); w = rng.randint(3, 35)
            graph[a][b] = min(graph[a].get(b, math.inf), w); graph[b][a] = graph[a][b]
        t0 = time.perf_counter(); distances = {node: dijkstra(graph, node)[0] for node in nodes}; dij_s = time.perf_counter()-t0
        t0 = time.perf_counter(); nearest_neighbor(nodes, distances, "Depot"); nn_s = time.perf_counter()-t0
        records.append({"n": n, "graph_vertices": len(nodes), "graph_edges": sum(map(len, graph.values()))//2,
                        "sort_seconds": sort_s, "knapsack_seconds": dp_s,
                        "all_sources_dijkstra_seconds": dij_s, "nearest_neighbor_seconds": nn_s})
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=records[0].keys()); writer.writeheader(); writer.writerows(records)
    return records


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--parcels", type=Path, default=Path(__file__).parent / "data" / "sample_parcels.csv")
    parser.add_argument("--roads", type=Path, default=Path(__file__).parent / "data" / "sample_roads.csv")
    parser.add_argument("--capacity", type=int, default=15)
    parser.add_argument("--depot", default="Depot")
    parser.add_argument("--benchmark", action="store_true", help="run scalable synthetic timing experiment")
    parser.add_argument("--output", type=Path, help="write JSON result")
    args = parser.parse_args()
    if args.capacity < 0:
        parser.error("--capacity must be non-negative")
    if args.benchmark:
        out = args.output or Path(__file__).parent / "results" / "runtime.csv"
        print(json.dumps(benchmark(out), indent=2)); print(f"Wrote {out}"); return
    result = plan(read_parcels(args.parcels), read_graph(args.roads), args.capacity, args.depot)
    print_plan(result)
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json.dumps(result, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
