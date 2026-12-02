"""Runs the tests and the demo and stores the REAL output (nothing is typed in by hand):
     results/test_results.txt, results/scenario_results.txt, out/scenario_*.ics
Usage (from the project root):  python tools/run_all.py"""
import datetime, os, platform, subprocess, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.chdir(ROOT)
os.makedirs("results", exist_ok=True)


def run(cmd, outfile):
    p = subprocess.run([sys.executable] + cmd, capture_output=True, text=True)
    header = (f"# command : python {' '.join(cmd)}\n# python  : {platform.python_version()} on {platform.system()}\n"
              f"# run at  : {datetime.datetime.now():%Y-%m-%d %H:%M:%S}\n# exit    : {p.returncode}\n\n")
    with open(outfile, "w") as fh:
        fh.write(header + p.stdout + (("\n--- stderr ---\n" + p.stderr) if p.stderr.strip() else ""))
    print(f"{outfile}: exit code {p.returncode}")
    return p.returncode


rc = run(["tests.py"], "results/test_results.txt")
rc |= run(["demo.py"], "results/scenario_results.txt")
sys.exit(rc)
