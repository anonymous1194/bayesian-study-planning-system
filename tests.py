"""Automated tests.  Run:  python tests.py     (verbose, standard library unittest only; pgmpy tests auto-skip
if pgmpy is not installed).  Results of a real run are stored in results/test_results.txt."""
import datetime as dt, itertools, math, os, tempfile, unittest, warnings
warnings.filterwarnings("ignore")
import bn_model as bn
import cpt_tables as T
from inference import brute_force_query
from calendar_api import MockCalendar, GoogleCalendarBackend, TAG, free_hours
from planner import StudyPlanner, Exam, InputError, load_input, parse_scenarios
from demo import run_scenario, add_busy_life

try:
    import pgmpy  # noqa: F401
    HAVE_PGMPY = True
except ImportError:
    HAVE_PGMPY = False

ALL_EVIDENCE = [dict(D1=a, D2=b, D3=c, Days=d, Stress=s, Action=act)
                for a, b, c in itertools.product(bn.DIFF, repeat=3)
                for d in bn.DAYS for s in bn.STRESS for act in bn.ACTIONS]
M = lambda v: {"a": v, "b": v, "c": v}          # 3 concepts with the same mastery


# ===================================================================================== Bayesian network ====
class TestModel(unittest.TestCase):
    def test_ten_vars_valid_cpts(self):
        net = bn.build_network()
        self.assertLessEqual(len(net["states"]), 10)
        self.assertEqual(len(net["states"]), 10)
        for node, arr in net["cpt"].items():                       # every CPT row is a distribution
            self.assertTrue((arr >= 0).all() and abs(arr.sum(axis=-1) - 1).max() < 1e-9, node)
        self.assertEqual(sum(n in ("D1", "D2", "D3") for n in net["states"]), 3)   # 3 concept-difficulty nodes
        # network is a DAG: every parent is declared and the structure can be topologically ordered
        seen = set()
        pending = dict(net["parents"])
        while pending:
            ready = [n for n, ps in pending.items() if all(p in seen for p in ps)]
            self.assertTrue(ready, "cycle in network")
            for n in ready:
                seen.add(n); pending.pop(n)

    def test_cpts_match_documented_design_parameters(self):
        for key, row in T.READINESS.items():
            for a, b in zip(row, T.derive_readiness(*key)):
                self.assertAlmostEqual(a, b, delta=0.011, msg=str(key))      # within one 2-decimal rounding step
        for key, p in T.STRESS_AFTER_HIGH.items():
            self.assertAlmostEqual(p, T.derive_stress_after_high(*key), delta=0.011, msg=str(key))

    def test_builtin_ve_equals_bruteforce_for_all_evidence(self):
        """Exact inference must agree with full-joint enumeration on every one of the 144 evidence settings."""
        net, ve = bn.build_network(), bn.make_inference("builtin")
        for ev in ALL_EVIDENCE:
            ref = brute_force_query(net, bn.QUERY_VARS, ev)
            q = ve.query(bn.QUERY_VARS, ev)
            for e, s in itertools.product(bn.EXAM, bn.STRESS):
                self.assertAlmostEqual(q.p(Exam=e, StressAfter=s), ref[(e, s)], places=10, msg=str(ev))

    @unittest.skipUnless(HAVE_PGMPY, "pgmpy not installed")
    def test_pgmpy_ve_and_bp_match_builtin(self):
        from pgmpy.inference import BeliefPropagation, VariableElimination
        m = bn.build_model()
        self.assertTrue(m.check_model())
        ev = {"D1": "Hard", "D2": "Hard", "D3": "Easy", "Days": "Few", "Stress": "High", "Action": "Intense"}
        a = VariableElimination(m).query(["Exam"], evidence=ev, show_progress=False).values
        b = BeliefPropagation(m).query(["Exam"], evidence=ev, show_progress=False).values
        self.assertTrue(all(abs(x - y) < 1e-9 for x, y in zip(a, b)))
        mine, pg = bn.make_inference("builtin"), bn.make_inference("pgmpy")
        for e in ALL_EVIDENCE[::7]:
            q1, q2 = mine.query(bn.QUERY_VARS, e), pg.query(bn.QUERY_VARS, e)
            for x, y in itertools.product(bn.EXAM, bn.STRESS):
                self.assertAlmostEqual(q1.p(Exam=x, StressAfter=y), q2.p(Exam=x, StressAfter=y), places=9)

    def test_joint_query_sums_to_one(self):
        q = bn.make_inference().query(bn.QUERY_VARS, ALL_EVIDENCE[10])
        self.assertAlmostEqual(sum(q.p(Exam=e, StressAfter=s) for e in bn.EXAM for s in bn.STRESS), 1.0)

    def test_eu_is_probability_weighted_utility(self):
        inf = bn.make_inference()
        r = bn.evaluate_actions(inf, ("Hard",) * 3, 2, "Low")["Intense"]
        self.assertAlmostEqual(r["EU"], 100 * r["p_good"] - 45 * r["p_stress_high"], places=9)
        self.assertEqual(bn.utility("Good", "Low"), 100); self.assertEqual(bn.utility("Poor", "High"), -45)
        self.assertEqual(bn.utility("Good", "High"), 55); self.assertEqual(bn.utility("Poor", "Low"), 0)

    def test_three_actions_and_adaptation(self):
        inf = bn.make_inference()
        chosen = set()
        for k in range(4):
            for st in bn.STRESS:
                for d in (9, 5, 2):
                    chosen.add(bn.best_action(inf, tuple(["Hard"] * k + ["Easy"] * (3 - k)), d, st)[0])
        self.assertEqual(chosen, {"Intense", "Light", "Rest"})
        self.assertEqual(bn.best_action(inf, ("Hard",) * 3, 2, "Low")[0], "Intense")   # struggling, near exam
        self.assertEqual(bn.best_action(inf, ("Easy",) * 3, 8, "Low")[0], "Rest")      # advanced, far away
        self.assertEqual(bn.best_action(inf, ("Easy", "Hard", "Easy"), 6, "Low")[0], "Light")  # one weak concept

    def test_stress_lowers_value_of_intense_and_raises_rest(self):
        inf = bn.make_inference()
        for diffs in itertools.product(bn.DIFF, repeat=3):
            for d in (9, 5, 2):
                lo, hi = (bn.evaluate_actions(inf, diffs, d, s) for s in ("Low", "High"))
                self.assertLess(hi["Intense"]["EU"], lo["Intense"]["EU"])
                self.assertGreater(hi["Intense"]["p_stress_high"], lo["Intense"]["p_stress_high"])

    def test_more_hard_concepts_lower_exam_success_under_rest(self):
        inf = bn.make_inference()
        pg = [bn.evaluate_actions(inf, tuple(["Hard"] * k + ["Easy"] * (3 - k)), 5, "Low")["Rest"]["p_good"]
              for k in range(4)]
        self.assertEqual(pg, sorted(pg, reverse=True))

    def test_tie_break_prefers_lower_stress(self):
        res = {"Intense": {"EU": 50.0, "p_stress_high": 0.8}, "Light": {"EU": 49.5, "p_stress_high": 0.4},
               "Rest": {"EU": 10.0, "p_stress_high": 0.1}}
        self.assertEqual(bn.choose(res), "Light")

    def test_days_bucket_and_mastery_threshold(self):
        self.assertEqual([bn.days_bucket(n) for n in (10, 8, 7, 3, 2, 1)], ["Many", "Many", "Some", "Some", "Few", "Few"])
        self.assertEqual((bn.mastery_to_difficulty(59.9), bn.mastery_to_difficulty(60)), ("Hard", "Easy"))


# ===================================================================================== input validation ====
class TestValidation(unittest.TestCase):
    D = dt.date(2026, 12, 10)

    def test_invalid_mastery_scores_rejected(self):
        for bad in (-1, 101, 100.5, "high", None, True, float("nan"), float("inf"), [50]):
            with self.assertRaises(InputError, msg=repr(bad)):
                Exam("X", self.D, {"a": bad, "b": 50, "c": 50})

    def test_boundary_scores_accepted(self):
        Exam("X", self.D, {"a": 0, "b": 100, "c": 59.5})

    def test_missing_concepts_rejected(self):
        for m in ({}, {"a": 50}, {"a": 50, "b": 50}):
            with self.assertRaises(InputError):
                Exam("X", self.D, m)
        with self.assertRaises(InputError):
            Exam("X", self.D, [1, 2, 3])
        with self.assertRaises(InputError):
            Exam("X", self.D, {"": 50, "b": 50, "c": 50})

    def test_more_than_three_concepts_use_the_three_weakest(self):
        e = Exam("X", self.D, {"a": 90, "b": 10, "c": 80, "d": 20, "e": 30})
        self.assertEqual(e.top3(), ["b", "d", "e"])

    def test_bad_exam_and_scenario_fields_rejected(self):
        ok = {"scenarios": {"s": {"start": "2026-12-02", "stress": "Low",
              "exams": [{"name": "E", "date": "2026-12-09", "mastery": M(50)}]}}}
        self.assertIn("s", parse_scenarios(ok))
        import copy
        def broken(path_fn):
            d = copy.deepcopy(ok); path_fn(d["scenarios"]["s"]); return d
        cases = [lambda s: s.update(stress="Medium"), lambda s: s.update(start="12/02/2026"),
                 lambda s: s["exams"][0].update(date="2026-12-01"),      # exam before start
                 lambda s: s["exams"][0].update(date="2026-12-02"),      # exam on start day
                 lambda s: s["exams"][0].update(date="not-a-date"),
                 lambda s: s.update(exams=[]),
                 lambda s: s["exams"].append(dict(s["exams"][0])),       # duplicate exam name
                 lambda s: s["exams"][0].update(mastery={"a": 1, "b": 2})]
        for c in cases:
            with self.assertRaises(InputError):
                parse_scenarios(broken(c))
        for bad in ({}, {"scenarios": {}}, {"scenarios": []}, []):
            with self.assertRaises(InputError):
                parse_scenarios(bad)

    def test_bad_json_file(self):
        with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False) as fh:
            fh.write("{not json")
        try:
            with self.assertRaises(InputError):
                load_input(fh.name)
        finally:
            os.unlink(fh.name)

    def test_input_file_loads_multiple_exams(self):
        sc = load_input("scenarios.json")
        self.assertGreaterEqual(max(len(s["exams"]) for s in sc.values()), 2)


# ============================================================================== calendar and scheduling ====
def day0(): return dt.date(2026, 12, 2)


class CalendarCase(unittest.TestCase):
    def setUp(self):
        self.start = day0()
        self.cal = MockCalendar()
        d0 = dt.datetime.combine(self.start, dt.time(0))
        self.cal.create_event("Lecture", d0 + dt.timedelta(hours=10), d0 + dt.timedelta(hours=12))
        self.cal.create_event("Work", d0 + dt.timedelta(hours=17), d0 + dt.timedelta(hours=19))

    def block(self, title, h0, h1):
        d0 = dt.datetime.combine(self.start, dt.time(0))
        self.cal.create_event(title, d0 + dt.timedelta(hours=h0), d0 + dt.timedelta(hours=h1))

    def exam(self, m, days=3, name="Final"):
        return Exam(name, self.start + dt.timedelta(days=days), dict(m))

    def timed(self):
        return sorted((e for e in self.cal.list_events(self.start) if not e.get("all_day")), key=lambda e: e["start"])


class TestCalendarPlanning(CalendarCase):
    def test_intense_block_is_5h_and_avoids_busy_events(self):
        plan = StudyPlanner(self.cal).plan_day(self.start, [self.exam(M(20), 2)], "Low")
        self.assertEqual(plan.decisions[0].action, "Intense")
        self.assertAlmostEqual(plan.hours["Final"], 5.0)
        self.assertEqual(plan.warnings, [])
        ev = self.timed()
        for x, y in zip(ev, ev[1:]):
            self.assertLessEqual(x["end"], y["start"])             # no overlaps at all
        self.assertEqual(sum(e["title"] in ("Lecture", "Work") for e in ev), 2)   # user's events untouched
        self.assertTrue(all(dt.time(8) <= e["start"].time() and e["end"].time() <= dt.time(22) for e in ev))

    def test_light_review_is_one_hour(self):
        plan = StudyPlanner(self.cal).plan_day(self.start, [self.exam({"a": 85, "b": 40, "c": 88}, 6)], "Low")
        self.assertEqual(plan.decisions[0].action, "Light")
        self.assertAlmostEqual(plan.hours["Final"], 1.0)

    def test_rest_day_clears_planner_events_but_not_user_events(self):
        p = StudyPlanner(self.cal)
        p.plan_day(self.start, [self.exam(M(20), 2)], "Low")                      # creates study events
        plan = p.plan_day(self.start, [self.exam(M(95), 9)], "Low")               # replan -> rest
        titles = [e["title"] for e in self.cal.list_events(self.start)]
        self.assertTrue(plan.rest_day)
        self.assertTrue(any("Rest day" in t for t in titles))
        self.assertFalse(any("MANDATORY" in t or "Light review" in t for t in titles))
        self.assertIn("Lecture", titles); self.assertIn("Work", titles)

    def test_shortfall_is_reported_when_free_time_is_insufficient(self):
        self.block("Lab", 12, 20)                       # leaves 8-10 (2h) and 20-22 (2h) = 4h free < 5h
        self.assertAlmostEqual(free_hours(self.cal, self.start), 4.0)
        plan = StudyPlanner(self.cal).plan_day(self.start, [self.exam(M(20), 2)], "Low")
        d = plan.decisions[0]
        self.assertEqual(d.action, "Intense")
        self.assertAlmostEqual(d.placed_h, 4.0); self.assertAlmostEqual(d.shortfall_h, 1.0)
        self.assertEqual(len(plan.warnings), 1)
        self.assertIn("short by 1.0h", plan.warnings[0])

    def test_no_free_time_places_nothing_and_warns(self):
        self.block("Everything", 8, 22)
        plan = StudyPlanner(self.cal).plan_day(self.start, [self.exam(M(20), 2)], "Low")
        self.assertEqual(plan.decisions[0].placed_h, 0.0)
        self.assertAlmostEqual(plan.decisions[0].shortfall_h, 5.0)
        self.assertEqual(len(plan.warnings), 1)

    def test_small_gaps_below_45_min_are_not_used(self):
        self.block("Class", 8, 9.5); self.block("Class2", 10.25, 22)     # only a 45-min gap 9:30-10:15 + 10:00 lecture
        ev_before = len(self.timed())
        StudyPlanner(self.cal).plan_day(self.start, [self.exam({"a": 85, "b": 40, "c": 88}, 6)], "Low")
        for e in self.timed():
            if e["title"].startswith(TAG):
                self.assertGreaterEqual(e["end"] - e["start"], dt.timedelta(minutes=45))
        self.assertGreaterEqual(len(self.timed()), ev_before)

    def test_light_review_fits_a_final_remainder_below_45_min(self):
        from calendar_api import schedule_block
        cal = MockCalendar()
        d0 = dt.datetime.combine(self.start, dt.time(0))
        cal.create_event("busy", d0 + dt.timedelta(hours=8, minutes=30), d0 + dt.timedelta(hours=22))   # 30-min gap
        self.assertEqual(schedule_block(cal, self.start, 0.5, "x"), [(d0 + dt.timedelta(hours=8), d0 + dt.timedelta(hours=8, minutes=30))])

    def test_two_exams_compete_for_free_time_nearest_first(self):
        self.block("Lab", 12, 17)                        # free: 8-10 (2h), 19-22 (3h) = 5h in total
        near = self.exam(M(20), 2, "Near")
        far = self.exam(M(20), 4, "Far")
        plan = StudyPlanner(self.cal).plan_day(self.start, [far, near], "Low")
        by = {d.exam.name: d for d in plan.decisions}
        self.assertEqual([d.exam.name for d in plan.decisions], ["Near", "Far"])     # sorted by date
        self.assertEqual((by["Near"].action, by["Far"].action), ("Intense", "Intense"))
        self.assertAlmostEqual(by["Near"].placed_h, 5.0)                             # nearest exam gets first pick
        self.assertAlmostEqual(by["Far"].placed_h, 0.0)
        self.assertEqual(len(plan.warnings), 1); self.assertIn("Far", plan.warnings[0])
        ev = self.timed()
        for x, y in zip(ev, ev[1:]):
            self.assertLessEqual(x["end"], y["start"])

    def test_two_exams_rest_day_only_if_all_say_rest(self):
        p = StudyPlanner(self.cal)
        plan = p.plan_day(self.start, [self.exam(M(95), 9, "A"), self.exam(M(20), 9, "B")], "Low")
        self.assertFalse(plan.rest_day)                                   # B is struggling -> not a rest day
        plan = p.plan_day(self.start, [self.exam(M(95), 9, "A"), self.exam(M(95), 11, "B")], "Low")
        self.assertTrue(plan.rest_day)

    def test_past_exams_are_ignored(self):
        plan = StudyPlanner(self.cal).plan_day(self.start, [Exam("old", self.start, M(10))], "Low")
        self.assertEqual(plan.decisions, [])
        self.assertFalse(plan.rest_day)

    def test_replanning_is_idempotent(self):
        p = StudyPlanner(self.cal)
        for _ in range(3):
            p.plan_day(self.start, [self.exam(M(20), 2)], "Low")
        self.assertAlmostEqual(sum((e["end"] - e["start"]).total_seconds() for e in self.timed()
                                   if e["title"].startswith(TAG)) / 3600, 5.0)

    def test_ics_export_is_well_formed_and_escaped(self):
        StudyPlanner(self.cal).plan_day(self.start, [self.exam(M(20), 2)], "Low")
        with tempfile.TemporaryDirectory() as td:
            path = os.path.join(td, "x.ics")
            self.cal.export_ics(path)
            with open(path, newline="") as fh:
                txt = fh.read()
        self.assertTrue(txt.startswith("BEGIN:VCALENDAR") and txt.rstrip().endswith("END:VCALENDAR"))
        self.assertEqual(txt.count("BEGIN:VEVENT"), txt.count("END:VEVENT"))
        self.assertIn("MANDATORY intensive block", txt)
        self.assertNotIn("(a, b, c)", txt)                    # commas inside text must be escaped
        self.assertIn("(a\\, b\\, c)", txt)


class TestAdaptationAcrossScenarios(unittest.TestCase):
    def test_scenarios_json_produces_different_behaviour(self):
        sc = load_input("scenarios.json")
        by = {}
        for name, s in sc.items():
            cal = MockCalendar(); add_busy_life(cal, s["start"], 20, s.get("busy"))
            by[name] = run_scenario(name, s, cal, verbose=False)
        names = list(by)
        first = {n: by[n]["first"].decisions[0].action for n in names}
        self.assertEqual(first[names[0]], "Light")       # struggling, calm, 10 days out: steady light prep
        self.assertEqual(first[names[1]], "Rest")        # advanced
        self.assertEqual(first[names[3]], "Rest")        # struggling AND burnt out: recover first
        self.assertEqual(first[names[4]], "Intense")     # two exams: the weak one gets the intense block
        self.assertGreaterEqual(len(set(first.values())), 3)           # all three actions appear on day 1
        self.assertGreater(by[names[0]]["total"], by[names[1]]["total"])   # struggling studies more than advanced
        self.assertTrue(by[names[5]]["warnings"])        # packed calendar -> shortfall warnings surfaced
        self.assertFalse(by[names[0]]["warnings"])


# ===================================================================================== Google backend ====
class FakeReq:
    def __init__(self, v): self.v = v
    def execute(self): return self.v

class FakeEvents:
    def __init__(self): self.calls = []
    def list(self, **kw): self.calls.append(("list", kw)); return FakeReq({"items": [
        {"id": "x1", "summary": "Lecture", "start": {"dateTime": "2026-12-02T10:00:00-07:00"},
         "end": {"dateTime": "2026-12-02T12:00:00-07:00"}},
        {"id": "x2", "summary": "Birthday", "start": {"date": "2026-12-02"}, "end": {"date": "2026-12-03"}}]})
    def insert(self, **kw): self.calls.append(("insert", kw)); return FakeReq({"id": "new1"})
    def delete(self, **kw): self.calls.append(("delete", kw)); return FakeReq({})

class FakeService:
    def __init__(self): self.ev = FakeEvents()
    def events(self): return self.ev


class TestGoogleBackend(unittest.TestCase):
    def test_google_calls(self):
        svc = FakeService()
        g = GoogleCalendarBackend(service=svc, tz="Etc/GMT+7")      # fixed UTC-7 so the test never depends on DST rules
        evs = g.list_events(dt.date(2026, 12, 2))
        self.assertEqual(evs[0]["start"].hour, 10)       # "10:00-07:00" read back as 10:00 local, naive datetime
        self.assertEqual(evs[0]["end"].hour, 12)
        self.assertEqual(len(evs), 2); self.assertTrue(evs[1]["all_day"])
        g.create_event(f"{TAG} test", dt.datetime(2026, 12, 2, 8), dt.datetime(2026, 12, 2, 13), "d")
        g.create_event("rest", dt.datetime(2026, 12, 2), dt.datetime(2026, 12, 2), all_day=True)
        g.delete_event("new1")
        kinds = [c[0] for c in svc.ev.calls]
        self.assertEqual(kinds, ["list", "insert", "insert", "delete"])
        self.assertIn("dateTime", svc.ev.calls[1][1]["body"]["start"])
        self.assertEqual(svc.ev.calls[2][1]["body"]["start"], {"date": "2026-12-02"})
        self.assertEqual(svc.ev.calls[3][1]["eventId"], "new1")

    def test_planner_runs_end_to_end_on_google_interface(self):
        svc = FakeService()
        p = StudyPlanner(GoogleCalendarBackend(service=svc))
        plan = p.plan_day(dt.date(2026, 12, 2), [Exam("F", dt.date(2026, 12, 4), M(10))], "Low")
        self.assertEqual(plan.decisions[0].action, "Intense")
        inserts = [c for c in svc.ev.calls if c[0] == "insert"]
        self.assertTrue(inserts and all(c[1]["body"]["summary"].startswith(TAG) for c in inserts))
        self.assertAlmostEqual(plan.decisions[0].placed_h, 5.0)


if __name__ == "__main__":
    unittest.main(verbosity=2)
