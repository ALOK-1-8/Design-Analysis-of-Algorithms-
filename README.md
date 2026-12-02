# Mini-Courier Planner

**Student:** Ankita Yadav  
**Roll number:** 2501730006  
**Course:** Design & Analysis of Algorithms (ETCCDA302)  
**Institution:** K.R. Mangalam University, Gurugram, Haryana

## Goal

This Python prototype prioritizes parcels by delivery deadline, chooses a maximum-priority subset that fits one vehicle, computes shortest road paths, and creates a round-trip delivery order. The route is an approximation: each leg uses a shortest path, while the visit order uses nearest neighbor.

## Algorithms and complexity

| Component | Method | Time | Space |
|---|---|---:|---:|
| Parcel order | Stable merge sort, key `(deadline, -priority, id)` | O(n log n) | O(n) auxiliary |
| Box filling | 0/1 dynamic programming, integer capacity W | O(nW) | O(nW) |
| Single-source shortest path | Dijkstra with adjacency list and binary heap | O((V+E) log V) | O(V) |
| All required source paths | Repeated Dijkstra from each selected stop and depot | O(k(V+E) log V) | O(kV) stored distances |
| Stop order | Nearest-neighbor TSP heuristic | O(k²) | O(k) |

Here n is the number of parcels, W is capacity in integer kilograms, V and E are graph vertices and edges, and k is the number of distinct selected delivery points plus the depot. The knapsack method is pseudo-polynomial in W. Nearest neighbor is fast but does not guarantee the optimal traveling-salesperson tour.

## Data model and design

- Each parcel has a unique ID, destination node, integer weight in kg, integer priority points, and a deadline hour from the start of the planning horizon.
- Roads are undirected positive-distance edges in a CSV file. The graph uses adjacency dictionaries.
- Priority ordering uses a hand-implemented stable merge sort: earliest deadline first, then higher priority, then parcel ID for reproducibility.
- The packing objective is to maximize the sum of priority points subject to vehicle capacity. Deadlines order the dispatch list; they are not a second knapsack objective.
- The route starts and ends at `Depot`. Duplicate destination stops are visited once. Every route leg is a Dijkstra shortest path; the displayed stop sequence is selected by nearest neighbor using those distances.

## Run

Python 3.10 or later; no third-party packages are required.

```bash
python app.py
python dashboard.py
python app.py --capacity 12 --output results/plan.json
python app.py --parcels data/sample_parcels.csv --roads data/sample_roads.csv --depot Depot
python app.py --benchmark --output results/runtime.csv
```

The included benchmark uses deterministic synthetic instances at 10, 25, 50, 100, and 200 parcels and writes observed timings. Timings depend on the machine and are evidence from one local run, not universal performance claims. The benchmark graph is a connected sparse ring with additional random roads.

### Local dashboard

Run `python dashboard.py`, then open `http://127.0.0.1:8765` in a browser. The dashboard uses the included sample files and provides a capacity and depot control, an earliest-deadline parcel table, the 0/1 knapsack selection, Dijkstra paths, the nearest-neighbor closed tour, and a runtime chart for five generated input sizes. It uses Python's standard library and runs only on the local computer. Press Ctrl+C in the terminal to stop it.

![Dashboard view with the sample parcel plan and runtime comparison](results/dashboard_screenshot.png)

## Sample result

The included data has eight parcels, a 15 kg capacity, and four delivery districts. Run `python app.py` to see the selected parcels, shortest paths, and approximate tour. Generated output and benchmark files are included under `results/`.

## Submission report

The accompanying `Mini_Courier_Planner_Report.docx` and `Mini_Courier_Planner.pdf` summarize the design, algorithm choices, sample results, performance experiment, limitations, and execution steps.

## Validation and limitations

Input checks reject duplicate IDs, non-positive weights/priorities, non-positive road distances, unknown destinations, disconnected required stops, and negative capacity. The sample is intentionally small so the selected set and route can be traced by hand. A real dispatch system would also need parcel volume, service times, vehicle limits, traffic, promised delivery windows, and route optimization beyond nearest neighbor. For larger capacities, use a sparse/map-based knapsack approach or another constrained-selection formulation.
