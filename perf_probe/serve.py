"""Serve the repo's backend + built frontend on 127.0.0.1:8799 with an empty TEMP cases folder (no user data).
Run from backend/:  python ../perf_probe/serve.py"""
import sys, tempfile, json
from pathlib import Path
sys.path.insert(0, ".")
from fastapi.staticfiles import StaticFiles
import uvicorn
from app import cases
cases.CASES_DIR = Path(tempfile.mkdtemp(prefix="cw-perf-cases-"))
cases.ensure_cases_dir()
inp = json.loads((Path(__file__).parent / "case_input.json").read_text(encoding="utf-8"))
cases.save_case("11111111-1111-4111-8111-111111111111", inp, cache=None)
from app.main import app
app.mount("/", StaticFiles(directory=str(Path("..") / "frontend" / "dist"), html=True), name="frontend")
print("cases dir:", cases.CASES_DIR, flush=True)
uvicorn.run(app, host="127.0.0.1", port=8799, log_level="warning")
