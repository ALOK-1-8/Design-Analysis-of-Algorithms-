"""Launch the local Mini-Courier Planner dashboard."""
from __future__ import annotations

import json
import tempfile
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from app import benchmark, plan, read_graph, read_parcels

ROOT = Path(__file__).resolve().parent
PORT = 8765

PAGE = r'''<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Mini-Courier Planner Dashboard</title>
  <style>
    :root{--ink:#18324a;--muted:#64788b;--line:#dce5ec;--blue:#2878b5;--teal:#268a73;--paper:#fff;--bg:#f3f7fa;--soft:#eaf2f7}
    *{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--ink);font:15px/1.5 "Segoe UI",Arial,sans-serif}
    header{background:#15324b;color:#fff;padding:25px max(22px,calc((100vw - 1180px)/2));display:flex;align-items:center;justify-content:space-between;gap:20px}
    h1{font-size:25px;margin:0 0 3px}header p{margin:0;color:#cedce6}.badge{border:1px solid #85cbb5;color:#b8f0db;border-radius:20px;padding:5px 12px;font-size:12px;white-space:nowrap}
    main{max-width:1180px;margin:25px auto;padding:0 20px 45px}.grid{display:grid;grid-template-columns:330px minmax(0,1fr);gap:18px;align-items:start}.card{background:var(--paper);border:1px solid var(--line);border-radius:13px;padding:20px;box-shadow:0 4px 16px #17324a0a;margin-bottom:18px}
    h2{font-size:18px;margin:0 0 12px}h3{font-size:14px;margin:20px 0 8px;color:#37546d}.hint{color:var(--muted);font-size:13px;margin:0 0 15px}
    label{display:block;font-size:13px;font-weight:650;margin:14px 0 6px}.inputs{display:grid;grid-template-columns:1fr 1fr;gap:10px}.inputs label{margin-top:0}
    input{width:100%;border:1px solid #cbd8e2;border-radius:8px;padding:10px 11px;font:inherit;color:var(--ink);background:#fff}
    button{border:0;border-radius:8px;padding:10px 14px;color:#fff;background:var(--blue);font-weight:700;font:inherit;cursor:pointer}button:hover{filter:brightness(.94)}button.secondary{background:#e9f2f8;color:var(--ink);border:1px solid var(--line)}button:disabled{opacity:.55;cursor:wait}.wide{width:100%;margin-top:16px}
    .status{min-height:20px;margin-top:10px;color:#b44635;font-size:13px}.stats{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:10px}.stat{background:#f4f8fb;border:1px solid var(--line);border-radius:10px;padding:12px}.stat small{display:block;color:var(--muted);font-size:11px;text-transform:uppercase;letter-spacing:.05em}.stat strong{font-size:20px;display:block;margin-top:3px}
    .route{display:flex;flex-wrap:wrap;align-items:center;gap:8px;background:#eef7f4;padding:12px;border-radius:9px;color:#145b4c;font-weight:700}.stop{background:#fff;border:1px solid #cfe6dd;border-radius:18px;padding:5px 10px}.arrow{color:#61a28f}
    .table-wrap{overflow:auto}table{width:100%;border-collapse:collapse;font-size:13px}th{text-align:left;background:#eaf2f7;color:#304d66;font-weight:700}th,td{padding:9px 10px;border-bottom:1px solid var(--line);white-space:nowrap}tr.selected td:last-child{color:#19745f;font-weight:700}.pill{border-radius:12px;padding:3px 8px;background:#edf1f4;color:#526579;font-size:11px}.pill.yes{background:#e0f3ec;color:#176b54}
    .paths{display:grid;grid-template-columns:repeat(auto-fit,minmax(180px,1fr));gap:9px}.path{padding:11px;border:1px solid var(--line);border-radius:9px;background:#fbfdfe}.path b{display:block;margin-bottom:4px}.path span{font-size:13px;color:var(--muted)}
    .chart-wrap{overflow-x:auto}svg{width:100%;min-width:620px;height:auto;display:block}.legend{display:flex;gap:18px;flex-wrap:wrap;color:var(--muted);font-size:12px;margin:4px 0 14px}.key{display:flex;align-items:center;gap:6px}.swatch{width:18px;height:3px;border-radius:3px}
    .foot{color:var(--muted);font-size:12px;margin-top:12px}.loading{color:var(--muted);font-size:13px}
    @media(max-width:850px){.grid{grid-template-columns:1fr}.stats{grid-template-columns:repeat(2,minmax(0,1fr))}header{align-items:flex-start}}
  </style>
</head>
<body>
  <header><div><h1>Mini-Courier Planner</h1><p>Parcel packing, shortest paths, and route planning</p></div><span class="badge">Local dashboard</span></header>
  <main>
    <div class="grid">
      <section class="card">
        <h2>Build a delivery plan</h2>
        <p class="hint">Uses the included sample parcels and road graph.</p>
        <div class="inputs"><div><label for="capacity">Vehicle capacity (kg)</label><input id="capacity" type="number" min="0" max="5000" value="15"></div><div><label for="depot">Depot node</label><input id="depot" value="Depot" maxlength="40"></div></div>
        <button id="planButton" class="wide">Build plan</button><div id="planStatus" class="status" role="status"></div>
        <hr style="border:0;border-top:1px solid var(--line);margin:22px 0 18px">
        <h2>Performance experiment</h2><p class="hint">Synthetic test sizes: 10, 25, 50, 100, and 200 parcels.</p>
        <button id="benchButton" class="secondary wide">Run benchmark</button><div id="benchStatus" class="status" role="status"></div>
        <p class="foot">Times are measured on this machine and can vary between runs.</p>
      </section>
      <div>
        <section class="card"><h2>Current plan</h2><div id="summary" class="loading">Building the sample plan…</div>
          <h3>Approximate delivery tour</h3><div id="route" class="route">No route yet</div>
          <h3>Shortest paths from depot</h3><div id="paths" class="paths"></div>
          <h3>Parcel priority and packing</h3><div class="table-wrap"><table><thead><tr><th>Parcel</th><th>Deadline</th><th>Priority</th><th>Weight</th><th>Destination</th><th>Packed</th></tr></thead><tbody id="parcels"></tbody></table></div>
        </section>
        <section class="card"><h2>Runtime comparison</h2><div id="chart" class="chart-wrap"><p class="loading">Run the benchmark to draw the chart.</p></div><div id="benchTable" class="table-wrap"></div>
          <p class="foot">Dijkstra timings cover all graph sources for comparison. The route heuristic is nearest neighbor; it does not guarantee the shortest possible tour.</p>
        </section>
      </div>
    </div>
  </main>
<script>
const $=id=>document.getElementById(id);
function esc(x){return String(x).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));}
async function send(url,data){const r=await fetch(url,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(data)});const j=await r.json();if(!r.ok)throw new Error(j.error||'Request failed');return j;}
function renderPlan(d){const chosen=new Set(d.selected.map(p=>p.id));$('summary').innerHTML=`<div class="stats"><div class="stat"><small>Parcels selected</small><strong>${d.selected.length}</strong></div><div class="stat"><small>Packed weight</small><strong>${d.total_weight}/${d.capacity} kg</strong></div><div class="stat"><small>Priority value</small><strong>${d.value}</strong></div><div class="stat"><small>Tour distance</small><strong>${d.route_distance_km.toFixed(1)} km</strong></div></div>`;
  $('route').innerHTML=d.route.map((x,i)=>`${i?'<span class="arrow">→</span>':''}<span class="stop">${esc(x)}</span>`).join('');
  $('paths').innerHTML=Object.entries(d.shortest_paths).map(([label,path])=>{const dest=label.split('->').slice(1).join('->');return `<div class="path"><b>${esc(label)} · ${d.shortest_distances_km[dest].toFixed(1)} km</b><span>${path.map(esc).join(' → ')}</span></div>`}).join('')||'<span class="hint">No selected destinations.</span>';
  $('parcels').innerHTML=d.prioritized.map(p=>`<tr class="${chosen.has(p.id)?'selected':''}"><td>${esc(p.id)}</td><td>${p.deadline} h</td><td>${p.priority}</td><td>${p.weight} kg</td><td>${esc(p.destination)}</td><td><span class="pill ${chosen.has(p.id)?'yes':''}">${chosen.has(p.id)?'Selected':'Skipped'}</span></td></tr>`).join('');
}
const series=[['Merge sort','sort_seconds','#2878b5'],['0/1 knapsack','knapsack_seconds','#e07a32'],['Dijkstra all sources','all_sources_dijkstra_seconds','#268a73'],['Nearest neighbor','nearest_neighbor_seconds','#8b63a8']];
function renderBenchmark(rows){const w=980,h=360,L=76,R=22,T=18,B=75,plotH=h-T-B,plotW=w-L-R,min=1e-5,max=1e-1;let svg=`<svg viewBox="0 0 ${w} ${h}" role="img" aria-label="Runtime chart on logarithmic time scale">`;
  for(let e=-5;e<=-1;e++){const v=10**e,y=T+(Math.log10(max)-e)/(Math.log10(max)-Math.log10(min))*plotH;svg+=`<line x1="${L}" y1="${y}" x2="${w-R}" y2="${y}" stroke="#dce5ec"/><text x="${L-10}" y="${y+4}" text-anchor="end" font-size="12" fill="#64788b">${v.toExponential(0)}</text>`;}
  rows.forEach((row,i)=>{const x=L+i*plotW/(rows.length-1);svg+=`<text x="${x}" y="${T+plotH+22}" text-anchor="middle" font-size="13" fill="#37546d">${row.n}</text>`;});
  for(const [name,key,color] of series){const pts=rows.map((row,i)=>{const value=Math.max(min,Math.min(max,Number(row[key])));const x=L+i*plotW/(rows.length-1),y=T+(Math.log10(max)-Math.log10(value))/(Math.log10(max)-Math.log10(min))*plotH;return [x,y]});svg+=`<polyline fill="none" stroke="${color}" stroke-width="3" points="${pts.map(p=>p.join(',')).join(' ')}"/>`;for(const [x,y] of pts)svg+=`<circle cx="${x}" cy="${y}" r="4.5" fill="${color}"/>`;}
  svg+=`<text x="${L+plotW/2}" y="${h-8}" text-anchor="middle" font-size="13" fill="#64788b">Parcel count (graph has n+1 vertices)</text></svg>`;$('chart').innerHTML=svg;
  $('benchTable').innerHTML=`<table><thead><tr><th>Parcels</th><th>Vertices</th><th>Merge sort ms</th><th>Knapsack ms</th><th>Dijkstra ms</th><th>Nearest neighbor ms</th></tr></thead><tbody>${rows.map(r=>`<tr><td>${r.n}</td><td>${r.graph_vertices}</td><td>${(r.sort_seconds*1000).toFixed(3)}</td><td>${(r.knapsack_seconds*1000).toFixed(3)}</td><td>${(r.all_sources_dijkstra_seconds*1000).toFixed(3)}</td><td>${(r.nearest_neighbor_seconds*1000).toFixed(3)}</td></tr>`).join('')}</tbody></table>`;
  $('chart').insertAdjacentHTML('afterend',`<div class="legend">${series.map(([n,k,c])=>`<span class="key"><i class="swatch" style="background:${c}"></i>${n}</span>`).join('')}</div>`);
}
async function makePlan(){const b=$('planButton');b.disabled=true;$('planStatus').textContent='';try{const capacity=Number($('capacity').value),depot=$('depot').value.trim();if(!Number.isInteger(capacity)||capacity<0||capacity>5000)throw new Error('Capacity must be a whole number from 0 to 5,000 kg.');if(!depot)throw new Error('Enter the depot node.');renderPlan(await send('/api/plan',{capacity,depot}));}catch(e){$('planStatus').textContent=e.message;}finally{b.disabled=false;}}
async function makeBenchmark(){const b=$('benchButton');b.disabled=true;$('benchStatus').textContent='Running benchmark…';try{const data=await send('/api/benchmark',{});renderBenchmark(data.rows);$('benchStatus').textContent='Benchmark complete.';}catch(e){$('benchStatus').textContent=e.message;}finally{b.disabled=false;}}
$('planButton').addEventListener('click',makePlan);$('benchButton').addEventListener('click',makeBenchmark);makePlan();makeBenchmark();
</script>
</body>
</html>'''


class DashboardHandler(BaseHTTPRequestHandler):
    def _send_json(self, status: int, payload: dict) -> None:
        body = json.dumps(payload).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self) -> None:
        if self.path not in ("/", "/index.html"):
            self.send_error(404)
            return
        body = PAGE.encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def do_POST(self) -> None:
        length = int(self.headers.get("Content-Length", "0"))
        if length > 4096:
            self._send_json(413, {"error": "Request is too large."})
            return
        try:
            data = json.loads(self.rfile.read(length) or b"{}")
            if self.path == "/api/plan":
                capacity = int(data.get("capacity", 15))
                depot = str(data.get("depot", "Depot")).strip()
                if capacity < 0 or capacity > 5000:
                    raise ValueError("Capacity must be between 0 and 5,000 kg.")
                if not depot or len(depot) > 40:
                    raise ValueError("Enter a depot node of 1 to 40 characters.")
                parcels = read_parcels(ROOT / "data" / "sample_parcels.csv")
                graph = read_graph(ROOT / "data" / "sample_roads.csv")
                self._send_json(200, plan(parcels, graph, capacity, depot))
            elif self.path == "/api/benchmark":
                with tempfile.TemporaryDirectory() as temp:
                    records = benchmark(Path(temp) / "runtime.csv")
                self._send_json(200, {"rows": records})
            else:
                self._send_json(404, {"error": "Unknown dashboard action."})
        except (ValueError, TypeError, json.JSONDecodeError) as exc:
            self._send_json(400, {"error": str(exc)})
        except Exception as exc:
            self._send_json(500, {"error": str(exc)})

    def log_message(self, format: str, *args) -> None:
        print(f"{self.log_date_time_string()} {format % args}")


def main() -> None:
    server = ThreadingHTTPServer(("127.0.0.1", PORT), DashboardHandler)
    print(f"Mini-Courier Planner dashboard running at http://127.0.0.1:{PORT}")
    print("Press Ctrl+C to stop the local server.")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nDashboard stopped.")
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
