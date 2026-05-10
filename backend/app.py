import sys
import webbrowser
import threading
from pathlib import Path

from flask import Flask, jsonify, request, render_template_string
from flask_cors import CORS

BACKEND_DIR = Path(__file__).resolve().parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from simulation import CitySimulation
app = Flask(__name__)
CORS(app)
sim = None


HOME_HTML = """
<!doctype html>
<html lang="en">
<head>
    <meta charset="utf-8" />
    <meta name="viewport" content="width=device-width, initial-scale=1" />
    <title>CityMind Backend Dashboard</title>
    <style>
        :root {
            --bg: #071226;
            --card: #101f38;
            --muted: #93a7c7;
            --text: #e7efff;
            --accent: #39c2a4;
            --warn: #f59e0b;
            --danger: #ef4444;
        }
        * { box-sizing: border-box; }
        body {
            margin: 0;
            min-height: 100vh;
            font-family: Segoe UI, Tahoma, Arial, sans-serif;
            color: var(--text);
            background:
                radial-gradient(circle at 15% 20%, rgba(57, 194, 164, 0.16), transparent 36%),
                radial-gradient(circle at 85% 10%, rgba(59, 130, 246, 0.18), transparent 32%),
                linear-gradient(160deg, #050d1d 0%, #071226 50%, #0d1b35 100%);
            display: grid;
            place-items: center;
            padding: 20px;
        }
        .panel {
            width: min(1100px, 96vw);
            background: rgba(16, 31, 56, 0.9);
            border: 1px solid rgba(147, 167, 199, 0.2);
            border-radius: 16px;
            padding: 20px;
            box-shadow: 0 20px 40px rgba(0, 0, 0, 0.35);
        }
        h1 {
            margin: 0 0 8px;
            letter-spacing: 0.4px;
        }
        .sub {
            color: var(--muted);
            margin-bottom: 16px;
        }
        .row {
            display: flex;
            flex-wrap: wrap;
            gap: 10px;
            margin-bottom: 14px;
        }
        button {
            border: 0;
            border-radius: 10px;
            padding: 10px 14px;
            font-weight: 600;
            cursor: pointer;
            color: #071226;
            background: #d7e7ff;
            transition: transform 0.15s ease, opacity 0.15s ease;
        }
        button:hover { transform: translateY(-1px); opacity: 0.95; }
        button.primary { background: var(--accent); }
        button.warn { background: var(--warn); }
        button.danger { background: var(--danger); color: #fff; }
        .grid {
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(180px, 1fr));
            gap: 10px;
            margin-bottom: 14px;
        }
        .card {
            background: rgba(7, 18, 38, 0.7);
            border: 1px solid rgba(147, 167, 199, 0.2);
            border-radius: 12px;
            padding: 12px;
        }
        .label { color: var(--muted); font-size: 12px; }
        .value { font-size: 22px; font-weight: 700; margin-top: 4px; }
        .log {
            margin-top: 10px;
            width: 100%;
            min-height: 180px;
            max-height: 320px;
            overflow: auto;
            background: #040a15;
            border: 1px solid rgba(147, 167, 199, 0.24);
            border-radius: 10px;
            padding: 12px;
            white-space: pre-wrap;
            color: #c6d5f3;
            font: 12px/1.45 Consolas, Monaco, monospace;
        }
        .tip {
            margin-top: 10px;
            color: var(--muted);
            font-size: 13px;
        }
    </style>
</head>
<body>
    <main class="panel">
        <h1>CityMind Backend Dashboard</h1>
        <div class="sub">This page runs directly from Flask and controls the city simulation API.</div>

        <div class="row">
            <button class="primary" onclick="runAction('/api/init')">Initialize City</button>
            <button class="warn" onclick="runAction('/api/step')">Run One Step</button>
            <button onclick="runAction('/api/simulate')">Run Full Simulation</button>
            <button class="danger" onclick="runAction('/api/reset')">Reset</button>
            <button onclick="refreshState()">Refresh State</button>
        </div>

        <section class="grid">
            <article class="card"><div class="label">Simulation Step</div><div class="value" id="step">-</div></article>
            <article class="card"><div class="label">Total Nodes</div><div class="value" id="nodes">-</div></article>
            <article class="card"><div class="label">Total Roads</div><div class="value" id="roads">-</div></article>
            <article class="card"><div class="label">Blocked Roads</div><div class="value" id="blocked">-</div></article>
            <article class="card"><div class="label">Ambulances</div><div class="value" id="ambulances">-</div></article>
            <article class="card"><div class="label">Rescued Civilians</div><div class="value" id="rescued">-</div></article>
        </section>

        <div class="log" id="stateLog">Loading state...</div>
        <div class="tip">If you want the full React 3D frontend, install Node.js and run the frontend app separately.</div>
    </main>

    <script>
        function updateSummary(state) {
            const roads = state.roads || [];
            const blocked = roads.filter(r => r.blocked).length;
            document.getElementById('step').textContent = state.simulation_step ?? 0;
            document.getElementById('nodes').textContent = (state.nodes || []).length;
            document.getElementById('roads').textContent = roads.length;
            document.getElementById('blocked').textContent = blocked;
            document.getElementById('ambulances').textContent = (state.ambulance_positions || []).length;
            document.getElementById('rescued').textContent = (state.rescued_civilians || []).length;
            document.getElementById('stateLog').textContent = JSON.stringify(state, null, 2);
        }

        async function refreshState() {
            try {
                const res = await fetch('/api/state');
                const data = await res.json();
                updateSummary(data);
            } catch (err) {
                document.getElementById('stateLog').textContent = 'Error loading state: ' + err;
            }
        }

        async function runAction(endpoint) {
            try {
                const res = await fetch(endpoint, {
                    method: 'POST',
                    headers: { 'Content-Type': 'application/json' }
                });
                const data = await res.json();
                if (data && data.state) {
                    updateSummary(data.state);
                } else {
                    await refreshState();
                }
            } catch (err) {
                document.getElementById('stateLog').textContent = 'Action failed: ' + err;
            }
        }

        refreshState();
    </script>
</body>
</html>
"""


def get_sim():
    """Get or create the global simulation instance."""
    global sim
    if sim is None:
        sim = CitySimulation(rows=10, cols=10)
    return sim


@app.route('/')
def index():
    return render_template_string(HOME_HTML)


@app.route('/api/init', methods=['POST'])
def api_init():
    global sim
    sim = CitySimulation(rows=10, cols=10)
    success = sim.initialize()
    return jsonify({
        'success': success,
        'state': sim.get_state()
    })


@app.route('/api/state', methods=['GET'])
def api_state():
    s = get_sim()
    return jsonify(s.get_state())


@app.route('/api/step', methods=['POST'])
def api_step():
    s = get_sim()
    if not s.initialized:
        s.initialize()
    success = s.run_step()
    return jsonify({
        'success': success,
        'state': s.get_state()
    })


@app.route('/api/simulate', methods=['POST'])
def api_simulate():
    s = get_sim()
    if not s.initialized:
        s.initialize()
    s.run_full_simulation()
    return jsonify({
        'success': True,
        'state': s.get_state()
    })


@app.route('/api/block_road', methods=['POST'])
def api_block_road():
    s = get_sim()
    data = request.get_json()
    pos1 = tuple(data['from'])
    pos2 = tuple(data['to'])
    s.graph.block_road(pos1, pos2, "manual block")
    if s.router:
        s.router.handle_road_block(pos1, pos2)
    return jsonify({'success': True, 'state': s.get_state()})


@app.route('/api/reset', methods=['POST'])
def api_reset():
    global sim
    sim = None
    return jsonify({'success': True})


def open_browser():
    webbrowser.open("http://127.0.0.1:5000")


if __name__ == '__main__':
    print("\n" + "=" * 60)
    print("   CityMind — Intelligent City Management System")
    print("   Opening browser automatically...")
    print("=" * 60 + "\n")

    # Open browser after 1.5 seconds (gives Flask time to start)
    threading.Timer(1.5, open_browser).start()

    app.run(debug=False, port=5000)
