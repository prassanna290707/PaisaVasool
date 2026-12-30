"""Makes the online copy of the app: a small folder that a free web host can run.

Run:  python make_online.py                 makes the folder PaisaVasool_Online next to this project
      python make_online.py D:\\some\\folder   makes it somewhere else
Then, inside that folder:  npx vercel --prod

It holds the page, the planner and the agents' saved findings (findings.pkl). It does not hold the dataset, titles,
descriptions, the trained models or any key. The folder is outside the project, so it never gets into GitHub.
"""
import json
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "Planner"))
FILES = ["App/app.py", "Planner/planner.py", "Planner/findings.py", "Planner/findings.pkl", "Planner/reasons.py", "Planner/disagreements.py", "Planner/language.py",
         "Planner/plan_results_headset.json", "Planner/range_results.json", "Planner/sponsored_effect.json", "Campaign_Auditor/brand_fit.py", "Trend_Scout/topics.py"]
NEEDS = ("pandas", "numpy", "scipy", "fastapi")
# The libraries bring 40 MB of their own tests. Without them the online copy is small enough to start fast.
SLIM = """import shutil
from importlib.util import find_spec
from pathlib import Path
for name in ("pandas", "scipy"):
    for tests in list(Path(find_spec(name).origin).parent.rglob("tests")):
        shutil.rmtree(tests, ignore_errors=True)
"""
TRY = """import main, App.app as a
p = a.make_plan(a.Ask(brief=a.Brief(sample="headset")))
print(f"Test plan: {len(p['picks'])} creators, Rs {p['spent']:,}, {p['expected'] / 1e7:.2f} crore views, {p['seconds']} seconds")"""


def main():
    from findings import load
    load()                                   # makes findings.pkl again if a model or the data is newer
    out = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT.parent / "PaisaVasool_Online"
    out.mkdir(parents=True, exist_ok=True)
    for old in ("App", "Planner", "Campaign_Auditor", "Trend_Scout"):
        shutil.rmtree(out / old, ignore_errors=True)
    for f in FILES:
        (out / f).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(ROOT / f, out / f)
    shutil.copytree(ROOT / "App" / "web" / "dist", out / "App" / "web" / "dist")
    write = lambda name, text: (out / name).write_text(text, encoding="utf-8", newline="\n")
    write("App/settings.json", json.dumps({"model_at": "online"}))
    write("main.py", "from App.app import app  # noqa: F401\n")
    write("requirements.txt", "\n".join(x for x in (ROOT / "requirements.txt").read_text(encoding="utf-8").splitlines() if x.startswith(NEEDS)) + "\n")
    write("slim.py", SLIM)
    write(".python-version", "3.12\n")
    write(".vercelignore", "__pycache__\n.env*\n")
    write("vercel.json", json.dumps({"$schema": "https://openapi.vercel.sh/vercel.json", "regions": ["bom1"], "buildCommand": "python slim.py", "functions": {"main.py": {"maxDuration": 60}}}, indent=2) + "\n")
    if subprocess.run([sys.executable, "-B", "-c", TRY], cwd=out).returncode:
        sys.exit("The online copy did not make a plan. Nothing should be uploaded yet.")
    size = sum(f.stat().st_size for f in out.rglob("*") if f.is_file()) / 1e6
    print(f"Ready: {out} ({size:.1f} MB)\nNext:  cd \"{out}\"   then   npx vercel --prod")


if __name__ == "__main__":
    main()
