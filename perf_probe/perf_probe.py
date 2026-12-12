"""Timing probe for /calculate. Usage:
  python perf_probe.py exe   <sample_input.json>   -> times the RUNNING program (127.0.0.1:8765)
  python perf_probe.py repo  <sample_input.json>   -> run from backend/ : profiles the same request in-process
"""
import json, sys, time, urllib.request
mode, path = sys.argv[1], sys.argv[2]
body = open(path, "rb").read()
if mode == "exe":
    for i in range(3):
        t = time.perf_counter()
        r = urllib.request.urlopen(urllib.request.Request("http://127.0.0.1:8765/calculate", data=body, headers={"Content-Type": "application/json"}), timeout=300)
        data = r.read()
        print(f"run {i+1}: {time.perf_counter()-t:.2f}s, {len(data)/1e6:.1f} MB, status {r.status}")
else:
    import cProfile, pstats, io
    sys.path.insert(0, ".")
    from fastapi.testclient import TestClient
    from app.main import app
    c = TestClient(app)
    c.post("/calculate", content=body, headers={"Content-Type": "application/json"})  # warm-up
    for i in range(2):
        t = time.perf_counter(); r = c.post("/calculate", content=body, headers={"Content-Type": "application/json"}); print(f"in-process run {i+1}: {time.perf_counter()-t:.2f}s status {r.status_code}")
    pr = cProfile.Profile(); pr.enable()
    c.post("/calculate", content=body, headers={"Content-Type": "application/json"})
    pr.disable(); s = io.StringIO(); pstats.Stats(pr, stream=s).sort_stats("cumulative").print_stats(35); print(s.getvalue()[:9000])
    s = io.StringIO(); pstats.Stats(pr, stream=s).sort_stats("tottime").print_stats(25); print(s.getvalue()[:7000])
