"""
python demo.py                         # run all scenarios in scenarios.json on the offline MockCalendar
python demo.py --input my_exams.json   # same format, your own exam dates + concept mastery
python demo.py --google                # write to your real Google Calendar (needs credentials.json)
python demo.py --engine pgmpy          # use pgmpy's Variable Elimination instead of the built-in one
Writes one .ics per scenario into ./out/
"""
import argparse, copy, datetime as dt, os, sys
import bn_model as bn
from calendar_api import MockCalendar, GoogleCalendarBackend
from planner import StudyPlanner, load_input, InputError

DEFAULT_BUSY = [{"title": "Lecture", "start": "10:00", "end": "12:00"},
                {"title": "Part-time work", "start": "17:00", "end": "19:00"}]


def snapshot_table(infer):
    print("=== Snapshot: best action vs. concept difficulties (hard = mastery < 60) ===")
    print(f"{'#hard':<6}{'stress':<8}{'days':<6}{'best':<9}" + "".join(f"EU({a:<7}) " for a in bn.ACTIONS)
          + " P(good) P(stress hi)")
    for k in range(4):
        diffs = tuple(["Hard"] * k + ["Easy"] * (3 - k))
        for st in bn.STRESS:
            for d in (9, 5, 2):
                b, r = bn.best_action(infer, diffs, d, st)
                print(f"{k:<6}{st:<8}{d:<6}{b:<9}" + "".join(f"{r[a]['EU']:<12.1f}" for a in bn.ACTIONS)
                      + f"{r[b]['p_good']:.2f}    {r[b]['p_stress_high']:.2f}")


def add_busy_life(cal, start, days, busy=None):
    h = lambda t: dt.timedelta(hours=int(t[:2]), minutes=int(t[3:]))
    for d in range(days):
        day = dt.datetime.combine(start + dt.timedelta(days=d), dt.time(0))
        for b in (busy or DEFAULT_BUSY):
            cal.create_event(b["title"], day + h(b["start"]), day + h(b["end"]))


def run_scenario(name, sc, calendar, engine=None, verbose=True):
    """Simulates day-by-day planning until the last exam. Returns a summary dict (also used by tests)."""
    planner = StudyPlanner(calendar, engine)
    exams = copy.deepcopy(sc["exams"])
    stress, day, last = sc["stress"], sc["start"], max(e.date for e in exams)
    say = print if verbose else (lambda *a, **k: None)
    say(f"\n=== {name} ===")
    for e in exams:
        say(f"  exam: {e.name} on {e.date}  mastery: {e.mastery}")
    seq, total, warnings, first = [], 0.0, [], None
    while day < last:
        plan = planner.plan_day(day, exams, stress)
        if first is None:
            first = plan
        say(f"  {day:%a %b %d}  stress={stress:<4}" + ("   -> REST DAY (planner events cleared)" if plan.rest_day else ""))
        for d in plan.decisions:
            eu = "  ".join(f"{a[0]}={d.results[a]['EU']:5.1f}" for a in bn.ACTIONS)
            placed = f"{d.placed_h:.0f}h placed" if d.action != "Rest" else "no study"
            say(f"      {d.exam.name:<16} {d.days_left:>2}d left, {d.diffs.count('Hard')} hard | EU {eu} "
                f"| chosen: {d.action:<7} ({placed})")
        for w in plan.warnings:
            say(f"      !! SHORTFALL: {w}")
        warnings += plan.warnings
        seq.append("".join(d.action[0] for d in plan.decisions) or "-")
        total += sum(plan.hours.values())
        for d in plan.decisions:                              # simulated progress from scheduled study
            planner.apply_progress(d.exam, d.placed_h)
        stress, day = plan.next_stress, day + dt.timedelta(days=1)
    say(f"  -> actions/day (I=Intense L=Light R=Rest; one letter per exam): {' '.join(seq)} | total scheduled {total:.0f}h")
    say("  -> final mastery: " + "; ".join(f"{e.name}: {e.mastery}" for e in exams))
    return dict(name=name, seq=seq, total=total, warnings=warnings, first=first, exams=exams)


def adaptation_table(summaries):
    print("\n=== Adaptation summary: first-day decision per scenario (EU of every action) ===")
    print(f"{'scenario':<52}{'exam':<16}{'days':<5}{'hard':<5}{'stress':<7}{'EU I / L / R':<26}{'chosen'}")
    for s in summaries:
        for d in s["first"].decisions:
            eu = " / ".join(f"{d.results[a]['EU']:5.1f}" for a in bn.ACTIONS)
            print(f"{s['name'][:51]:<52}{d.exam.name[:15]:<16}{d.days_left:<5}{d.diffs.count('Hard'):<5}"
                  f"{s['first'].stress:<7}{eu:<26}{d.action}")
    print("\n=== Whole-plan summary ===")
    for s in summaries:
        print(f"{s['name'][:51]:<52}{' '.join(s['seq']):<40} {s['total']:.0f}h scheduled, "
              f"{len(s['warnings'])} shortfall warning(s)")


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", default="scenarios.json")
    ap.add_argument("--google", action="store_true", help="use the live Google Calendar API")
    ap.add_argument("--tz", default="America/Vancouver", help="time zone for --google")
    ap.add_argument("--engine", choices=["builtin", "pgmpy"], default=None, help="inference engine (default builtin)")
    ap.add_argument("--out", default="out", help="folder for the exported .ics files")
    args = ap.parse_args(argv)
    try:
        scenarios = load_input(args.input)
    except (InputError, OSError) as err:
        print(f"Input error: {err}", file=sys.stderr)
        return 2
    try:
        infer = bn.make_inference(args.engine)
    except ImportError as err:
        print(f"Engine error: {err}. Install it (pip install pgmpy) or omit --engine.", file=sys.stderr)
        return 2
    print(f"Inference engine: {infer.name}")
    snapshot_table(infer)
    os.makedirs(args.out, exist_ok=True)
    summaries = []
    for i, (name, sc) in enumerate(scenarios.items()):
        cal = GoogleCalendarBackend(tz=args.tz) if args.google else MockCalendar()
        if not args.google:
            add_busy_life(cal, sc["start"], (max(e.date for e in sc["exams"]) - sc["start"]).days + 1, sc.get("busy"))
        summaries.append(run_scenario(name, sc, cal, args.engine))
        if not args.google:
            cal.export_ics(os.path.join(args.out, f"scenario_{i + 1}.ics"))
    adaptation_table(summaries)
    if not args.google:
        print(f"\nWrote {args.out}/scenario_*.ics (import into Google/Apple/Outlook calendar).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
