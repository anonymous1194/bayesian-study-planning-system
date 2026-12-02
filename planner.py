"""
Study planner: takes upcoming exams (dates + per-concept mastery scores), asks the Bayes net which
action maximises expected utility for each exam, and writes the result to a calendar backend.
"""
import datetime as dt
import json
import math
from dataclasses import dataclass, field
import bn_model as bn
import calendar_api as cal_api

ACTION_HOURS = {"Intense": 5.0, "Light": 1.0, "Rest": 0.0}
MASTERY_PER_HOUR = 10.0      # simulation assumption: each focused hour adds 10 mastery points
MIN_CONCEPTS = 3


class InputError(ValueError):
    """Raised for invalid user input (bad mastery score, too few concepts, bad dates ...)."""


def _check_mastery(exam_name, mastery):
    if not isinstance(mastery, dict):
        raise InputError(f"exam '{exam_name}': 'mastery' must be an object {{concept: score}}")
    if len(mastery) < MIN_CONCEPTS:
        raise InputError(f"exam '{exam_name}': need mastery scores for at least {MIN_CONCEPTS} concepts "
                         f"(got {len(mastery)}: {sorted(mastery)})")
    for concept, score in mastery.items():
        if not isinstance(concept, str) or not concept.strip():
            raise InputError(f"exam '{exam_name}': concept names must be non-empty strings")
        if isinstance(score, bool) or not isinstance(score, (int, float)) or not math.isfinite(score):
            raise InputError(f"exam '{exam_name}': mastery of '{concept}' must be a number, got {score!r}")
        if not 0 <= score <= 100:
            raise InputError(f"exam '{exam_name}': mastery of '{concept}' must be between 0 and 100, got {score}")


@dataclass
class Exam:
    name: str
    date: dt.date
    mastery: dict = field(default_factory=dict)   # concept -> 0..100 (user input / quiz scores)

    def __post_init__(self):
        if not isinstance(self.name, str) or not self.name.strip():
            raise InputError("every exam needs a non-empty name")
        if not isinstance(self.date, dt.date):
            raise InputError(f"exam '{self.name}': date must be a date")
        _check_mastery(self.name, self.mastery)

    def top3(self):
        """The network models 3 concepts per exam: the 3 weakest ones (lowest mastery)."""
        return sorted(self.mastery, key=self.mastery.get)[:3]


def _parse_date(text, what):
    try:
        return dt.date.fromisoformat(text)
    except (TypeError, ValueError):
        raise InputError(f"{what}: '{text}' is not a valid YYYY-MM-DD date")


def parse_scenarios(data):
    """dict (parsed JSON) -> {scenario_name: dict(stress, start, exams=[Exam], busy=[...])} with validation."""
    if not isinstance(data, dict) or not isinstance(data.get("scenarios"), dict) or not data["scenarios"]:
        raise InputError("input must be an object with a non-empty 'scenarios' object")
    out = {}
    for name, sc in data["scenarios"].items():
        stress = sc.get("stress", "Low")
        if stress not in bn.STRESS:
            raise InputError(f"scenario '{name}': stress must be 'Low' or 'High', got {stress!r}")
        start = _parse_date(sc.get("start"), f"scenario '{name}' start")
        if not sc.get("exams"):
            raise InputError(f"scenario '{name}': needs at least one exam")
        exams = []
        for e in sc["exams"]:
            if not isinstance(e, dict) or "name" not in e or "mastery" not in e:
                raise InputError(f"scenario '{name}': each exam needs 'name', 'date' and 'mastery'")
            d = _parse_date(e.get("date"), f"scenario '{name}', exam '{e['name']}' date")
            if d <= start:
                raise InputError(f"scenario '{name}': exam '{e['name']}' ({d}) must be after the start date ({start})")
            exams.append(Exam(e["name"], d, dict(e["mastery"])))
        if len({e.name for e in exams}) != len(exams):
            raise InputError(f"scenario '{name}': exam names must be unique")
        out[name] = dict(stress=stress, start=start, exams=exams, busy=sc.get("busy"))
    return out


def load_input(path):
    """JSON file -> scenarios.  See scenarios.json for the format."""
    try:
        with open(path) as fh:
            data = json.load(fh)
    except json.JSONDecodeError as err:
        raise InputError(f"{path} is not valid JSON: {err}")
    return parse_scenarios(data)


@dataclass
class Decision:
    exam: Exam
    action: str
    results: dict          # {action: {EU, p_good, p_stress_high}} for ALL three actions
    concepts: list
    diffs: tuple
    days_left: int
    requested_h: float = 0.0
    placed_h: float = 0.0

    @property
    def shortfall_h(self):
        return max(0.0, self.requested_h - self.placed_h)


@dataclass
class DayPlan:
    day: dt.date
    stress: str
    decisions: list
    rest_day: bool
    next_stress: str
    warnings: list = field(default_factory=list)

    @property
    def hours(self):
        return {d.exam.name: d.placed_h for d in self.decisions}


class StudyPlanner:
    def __init__(self, calendar, engine=None):
        self.cal = calendar
        self.infer = bn.make_inference(engine)

    def decide(self, exam, today, stress):
        """Run the Bayes-net inference for one exam. Returns a Decision (with EU of all three actions)."""
        concepts = exam.top3()
        diffs = tuple(bn.mastery_to_difficulty(exam.mastery[c]) for c in concepts)
        days_left = (exam.date - today).days
        res = bn.evaluate_actions(self.infer, diffs, days_left, stress)
        return Decision(exam, bn.choose(res), res, concepts, diffs, days_left)

    def plan_day(self, today, exams, stress):
        """One planning step: decide per upcoming exam, then write ONE consistent day to the calendar.
        Reports (never hides) any shortfall when the free time cannot hold the requested study hours."""
        upcoming = sorted((e for e in exams if e.date > today), key=lambda e: e.date)
        cal_api.clear_planner_events(self.cal, today)              # replan the day from scratch
        decisions = [self.decide(ex, today, stress) for ex in upcoming]
        warnings = []
        working = [d for d in decisions if d.action != "Rest"]
        rest_day = False
        if not working:
            if decisions:
                cal_api.create_rest_day(self.cal, today)           # action (iii): clear the day
                rest_day = True
        else:
            for d in working:                                      # nearest exam gets first pick of free time
                hard = [c for c, x in zip(d.concepts, d.diffs) if x == "Hard"] or d.concepts
                kind = "MANDATORY intensive block" if d.action == "Intense" else "Light review"
                title = f"{cal_api.TAG} {kind}: {d.exam.name} ({', '.join(hard)})"
                d.requested_h = ACTION_HOURS[d.action]
                spans = cal_api.schedule_block(self.cal, today, d.requested_h, title,
                                               f"Focus (weakest first): {', '.join(hard)}")
                d.placed_h = sum((e - s).total_seconds() for s, e in spans) / 3600
                if d.shortfall_h > 1e-9:
                    warnings.append(f"{d.exam.name}: {d.action} wanted {d.requested_h:.0f}h but only "
                                    f"{d.placed_h:.1f}h fit in the free time on {today:%a %b %d} "
                                    f"(short by {d.shortfall_h:.1f}h) - free up time or move commitments")
        # student-level stress carries over: worst predicted stress among the chosen actions
        nxt = "High" if decisions and max(d.results[d.action]["p_stress_high"] for d in decisions) > 0.5 else "Low"
        return DayPlan(today, stress, decisions, rest_day, nxt, warnings)

    @staticmethod
    def apply_progress(exam, hours):
        """Simulation only: each study hour raises the currently-weakest concept by MASTERY_PER_HOUR."""
        for _ in range(int(round(hours))):
            weakest = min(exam.mastery, key=exam.mastery.get)
            exam.mastery[weakest] = min(100.0, exam.mastery[weakest] + MASTERY_PER_HOUR)
