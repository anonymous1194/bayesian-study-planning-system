"""Builds every figure used in REPORT.pdf from REAL program output (run tools/run_all.py first).
Needs: matplotlib.   Usage (from the project root):  python tools/make_figures.py"""
import datetime as dt, os, re, sys, textwrap
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.chdir(ROOT); sys.path.insert(0, ROOT)
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, Rectangle
import bn_model as bn
from calendar_api import MockCalendar
from planner import load_input
from demo import run_scenario, add_busy_life

OUT = "results/screenshots"; os.makedirs(OUT, exist_ok=True)
COL = {"Intense": "#d1495b", "Light": "#edae49", "Rest": "#00798c"}


def network_diagram():
    pos = {"D1": (0.0, 3.6), "D2": (0.0, 2.6), "D3": (0.0, 1.6), "Weakness": (2.7, 2.6), "Readiness": (5.6, 2.6),
           "Exam": (8.6, 2.6), "Action": (5.6, 4.5), "Days": (3.6, 0.5), "StressAfter": (8.6, 0.5),
           "Stress": (6.3, -0.9)}
    kind = {"D1": "ev", "D2": "ev", "D3": "ev", "Days": "ev", "Stress": "ev", "Action": "dec",
            "Weakness": "hid", "Readiness": "hid", "Exam": "q", "StressAfter": "q"}
    colr = {"ev": "#cfe8ff", "dec": "#ffe0b3", "hid": "#e6e6e6", "q": "#c8f0c8"}
    hw, hh = 0.8, 0.32
    def edge_point(c, toward):                      # where the line from centre c towards `toward` leaves the box
        dx, dy = toward[0] - c[0], toward[1] - c[1]
        t = min(hw / abs(dx) if dx else 1e9, hh / abs(dy) if dy else 1e9)
        return (c[0] + dx * t, c[1] + dy * t)
    fig, ax = plt.subplots(figsize=(10.5, 6.0)); ax.set_xlim(-1.1, 9.8); ax.set_ylim(-1.9, 5.2); ax.axis("off")
    for child, ps in bn.PARENTS.items():
        for p in ps:
            ax.annotate("", xy=edge_point(pos[child], pos[p]), xytext=edge_point(pos[p], pos[child]), zorder=1,
                        arrowprops=dict(arrowstyle="-|>", lw=1.5, color="#333", shrinkA=1, shrinkB=1, mutation_scale=14))
    for n, (x, y) in pos.items():
        ax.add_patch(FancyBboxPatch((x - hw, y - hh), 2 * hw, 2 * hh, boxstyle="round,pad=0.02", fc=colr[kind[n]],
                                    ec="#222", lw=2.4 if kind[n] == "q" else 1.1, zorder=3))
        ax.text(x, y + 0.07, n, ha="center", va="center", fontsize=10.5, weight="bold", zorder=4)
        ax.text(x, y - 0.16, "/".join(bn.STATES[n]), ha="center", va="center", fontsize=7, zorder=4)
    for lab, c, x in [("evidence", "ev", -1.0), ("decision (clamped to each candidate)", "dec", 1.1),
                      ("hidden", "hid", 4.6), ("QUERY (bold border)", "q", 6.0)]:
        ax.add_patch(Rectangle((x, -1.75), 0.28, 0.22, fc=colr[c], ec="#222")); ax.text(x + 0.38, -1.64, lab, va="center", fontsize=8.5)
    ax.set_title("Bayesian network (10 variables); D1-D3 = difficulty of the 3 concepts", fontsize=12)
    fig.tight_layout(); fig.savefig(f"{OUT}/network.png", dpi=170); plt.close(fig)


def decision_map(infer):
    fig, axes = plt.subplots(1, 2, figsize=(10.5, 3.9), sharey=True)
    days = list(range(12, 0, -1))
    for ax, st in zip(axes, bn.STRESS):
        for i, k in enumerate(range(4)):
            for j, d in enumerate(reversed(days)):
                b, _ = bn.best_action(infer, tuple(["Hard"] * k + ["Easy"] * (3 - k)), d, st)
                ax.add_patch(Rectangle((j, i), 1, 1, fc=COL[b], ec="white"))
                ax.text(j + .5, i + .5, b[0], ha="center", va="center", color="white", weight="bold", fontsize=9)
        ax.set_xlim(0, len(days)); ax.set_ylim(0, 4)
        ax.set_xticks([j + .5 for j in range(len(days))]); ax.set_xticklabels(list(reversed(days)), fontsize=8)
        ax.set_yticks([i + .5 for i in range(4)]); ax.set_yticklabels([f"{k} hard" for k in range(4)])
        ax.set_xlabel("days until exam"); ax.set_title(f"current stress = {st}")
    handles = [Rectangle((0, 0), 1, 1, fc=c) for c in COL.values()]
    fig.legend(handles, [f"{a} ({a[0]})" for a in COL], loc="lower center", ncol=3, frameon=False)
    fig.suptitle("Best action (max expected utility) for every combination of evidence", fontsize=11)
    fig.tight_layout(rect=(0, 0.07, 1, 0.95)); fig.savefig(f"{OUT}/decision_map.png", dpi=170); plt.close(fig)


def eu_bars(summaries):
    items = [(s["name"], d) for s in summaries for d in s["first"].decisions]
    n = len(items); cols = 4; rows = (n + cols - 1) // cols
    fig, axes = plt.subplots(rows, cols, figsize=(11, 2.9 * rows), squeeze=False)
    for ax in axes.flat: ax.axis("off")
    for ax, (name, d) in zip(axes.flat, items):
        ax.axis("on")
        vals = [d.results[a]["EU"] for a in bn.ACTIONS]
        bars = ax.bar(bn.ACTIONS, vals, color=[COL[a] for a in bn.ACTIONS])
        for b, v, a in zip(bars, vals, bn.ACTIONS):
            ax.text(b.get_x() + b.get_width() / 2, v + 1, f"{v:.1f}", ha="center", fontsize=8,
                    weight="bold" if a == d.action else None)
            if a == d.action: b.set_edgecolor("black"); b.set_linewidth(2)
        ax.set_ylim(0, 100); ax.tick_params(labelsize=8)
        ax.set_title("\n".join(textwrap.wrap(f"{name.split('(')[0].strip()} - {d.exam.name}", 30)) +
                     f"\n{d.days_left}d, {d.diffs.count('Hard')} hard, stress {  [s for s in [summaries[[x['name'] for x in summaries].index(name)]['first'].stress]][0]}", fontsize=8)
    fig.suptitle("Expected utility of all three actions on day 1 (outlined = chosen)", fontsize=11)
    fig.tight_layout(rect=(0, 0, 1, 0.96)); fig.savefig(f"{OUT}/eu_day1.png", dpi=170); plt.close(fig)


def plan_strips(summaries):
    fig, ax = plt.subplots(figsize=(10.5, 0.55 * sum(len(s["exams"]) for s in summaries) + 1.4))
    y = 0; labels = []
    for s in summaries:
        for k, e in enumerate(s["exams"]):
            for i, token in enumerate(s["seq"]):
                if len(token) <= k: continue
                a = {"I": "Intense", "L": "Light", "R": "Rest"}[token[k]]
                ax.add_patch(Rectangle((i, -y), 0.92, 0.8, fc=COL[a])); ax.text(i + .46, -y + .4, a[0], ha="center", va="center", color="white", weight="bold", fontsize=8)
            labels.append((-y + .4, f"{s['name'].split('(')[0].strip()[:34]} / {e.name[:10]}")); y += 1
        y += 0.4
    ax.set_yticks([l[0] for l in labels]); ax.set_yticklabels([l[1] for l in labels], fontsize=7.5)
    ax.set_xlim(0, max(len(s["seq"]) for s in summaries)); ax.set_ylim(-y, 1); ax.set_xlabel("planning day (day 0 = start date)")
    ax.legend([Rectangle((0, 0), 1, 1, fc=c) for c in COL.values()], list(COL), ncol=3, loc="upper center",
              bbox_to_anchor=(0.5, -0.18), frameon=False)
    ax.set_title("Daily action chosen for each exam in each scenario"); fig.tight_layout()
    fig.savefig(f"{OUT}/plans.png", dpi=170); plt.close(fig)


def terminal_capture(text, path, title, max_lines=None, width=118, fs=6.6):
    lines = []
    for l in text.splitlines():
        lines += textwrap.wrap(l, width, subsequent_indent="      ", replace_whitespace=False) or [""]
    if max_lines: lines = lines[:max_lines]
    h = 0.115 * len(lines) + 0.7
    fig = plt.figure(figsize=(10.6, h), facecolor="#1e1e1e"); fig.text(0.015, 1 - 0.28 / h, title, color="#9aa", fontsize=8, family="monospace", va="top")
    for i, l in enumerate(lines):
        c = "#ff8b8b" if "SHORTFALL" in l else ("#8be28b" if "OK" in l and "ok" not in l.lower()[:2] else "#e6e6e6")
        fig.text(0.015, 1 - (0.6 + 0.115 * i) / h, l, color=c, fontsize=fs, family="monospace", va="top")
    fig.savefig(path, dpi=170, facecolor="#1e1e1e"); plt.close(fig)


def parse_ics(path):
    txt = open(path).read().replace("\r\n", "\n"); ev = []
    for blk in txt.split("BEGIN:VEVENT")[1:]:
        g = lambda k: re.search(rf"^{k}[^:\n]*:(.*)$", blk, re.M).group(1)
        allday = "DTSTART;VALUE=DATE" in blk
        f = lambda s: dt.datetime.strptime(s, "%Y%m%d" if allday else "%Y%m%dT%H%M%S")
        ev.append(dict(title=g("SUMMARY").replace("\\,", ","), start=f(g("DTSTART")), end=f(g("DTEND")), all_day=allday))
    return ev


def calendar_week(ics, first_day, ndays, path, title):
    ev = parse_ics(ics); fig, ax = plt.subplots(figsize=(10.6, 5.6))
    for i in range(ndays):
        day = first_day + dt.timedelta(days=i)
        ax.add_patch(Rectangle((i, 8), 1, 14, fc="#fafafa", ec="#bbb"))
        for e in ev:
            if e["start"].date() != day: continue
            if e["all_day"]:
                ax.add_patch(Rectangle((i + .03, 7.55), .94, .38, fc=COL["Rest"], ec="none", clip_on=False))
                ax.text(i + .5, 7.74, "REST DAY", ha="center", va="center", color="white", fontsize=7, weight="bold"); continue
            s = e["start"].hour + e["start"].minute / 60; t = e["end"].hour + e["end"].minute / 60
            pl = e["title"].startswith("[StudyPlanner]")
            c = COL["Intense"] if "MANDATORY" in e["title"] else (COL["Light"] if pl else "#9aa5b1")
            ax.add_patch(Rectangle((i + .04, s), .92, t - s, fc=c, ec="white"))
            lab = e["title"].replace("[StudyPlanner] ", "").replace("MANDATORY intensive block", "INTENSE").replace("Light review", "Light")
            ax.text(i + .5, (s + t) / 2, "\n".join(textwrap.wrap(lab.split("(")[0], 14)), ha="center", va="center", fontsize=6.2, color="white" if pl else "black")
    ax.set_xlim(0, ndays); ax.set_ylim(22, 7.4)
    ax.set_xticks([i + .5 for i in range(ndays)]); ax.set_xticklabels([f"{(first_day + dt.timedelta(days=i)):%a %b %d}" for i in range(ndays)], fontsize=8)
    ax.xaxis.tick_top(); ax.set_yticks(range(8, 23, 2)); ax.set_yticklabels([f"{h}:00" for h in range(8, 23, 2)], fontsize=7)
    ax.set_title(title, fontsize=10, pad=24); fig.tight_layout(); fig.savefig(path, dpi=170); plt.close(fig)


if __name__ == "__main__":
    infer = bn.make_inference()
    network_diagram(); decision_map(infer)
    summaries = []
    for name, s in load_input("scenarios.json").items():
        cal = MockCalendar(); add_busy_life(cal, s["start"], (max(e.date for e in s["exams"]) - s["start"]).days + 1, s.get("busy"))
        summaries.append(run_scenario(name, s, cal, verbose=False))
    eu_bars(summaries); plan_strips(summaries)
    res = open("results/scenario_results.txt").read(); tst = open("results/test_results.txt").read()
    terminal_capture("\n".join(res.splitlines()[:28]), f"{OUT}/terminal_snapshot.png", "$ python demo.py   (part 1: decision snapshot)")
    body = res.split("=== Struggling student")[1].split("=== Advanced")[0]
    terminal_capture("=== Struggling student" + body, f"{OUT}/terminal_scenario1.png", "$ python demo.py   (scenario 1)")
    body = res.split("=== Struggling but calendar is packed")[1].split("=== Adaptation")[0]
    terminal_capture("=== Struggling but calendar is packed" + body, f"{OUT}/terminal_shortfall.png", "$ python demo.py   (scenario 6: shortfall reporting)")
    adapt = "=== Adaptation" + res.split("=== Adaptation")[1]
    terminal_capture(adapt, f"{OUT}/terminal_adaptation.png", "$ python demo.py   (final summary)", width=130, fs=6.2)
    t = [l for l in tst.splitlines() if " ... " in l or l.startswith(("Ran", "OK", "FAILED"))]
    t = [re.sub(r"\(__main__\.(\w+)\.\w+\)", r"[\1]", l) for l in t]
    terminal_capture("\n".join(t), f"{OUT}/terminal_tests.png", "$ python tests.py", width=130, fs=6.2)
    calendar_week("out/scenario_1.ics", dt.date(2026, 12, 2), 7, f"{OUT}/calendar_scenario1.png", "Scenario 1 (struggling, calm) - calendar contents of out/scenario_1.ics, Dec 2-8")
    calendar_week("out/scenario_2.ics", dt.date(2026, 12, 2), 7, f"{OUT}/calendar_scenario2.png", "Scenario 2 (advanced) - out/scenario_2.ics, Dec 2-8")
    calendar_week("out/scenario_6.ics", dt.date(2026, 12, 2), 4, f"{OUT}/calendar_scenario6.png", "Scenario 6 (packed calendar) - out/scenario_6.ics: 2h of 5h placed each day")
    print("figures written to", OUT)
