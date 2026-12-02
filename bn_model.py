"""
Bayesian study-planner model (10 variables) + expected-utility decision rule.

Structure (arrows = parents -> child)
  D1, D2, D3 (concept difficulty)         -> Weakness
  Weakness, Days, Action                  -> Readiness
  Readiness                               -> Exam            (QUERY)
  Stress, Action, Days, Weakness          -> StressAfter     (QUERY)

Evidence : D1, D2, D3 (from mastery scores), Days (to exam), Stress (current)
Decision : Action in {Intense, Light, Rest}  (clamped to each candidate in turn)
Query    : joint P(Exam, StressAfter | evidence, Action=a)  -- exact Variable Elimination
All CPT numbers are literal tables in cpt_tables.py (explained in CPTS.md).

Inference engines (same results, selectable):
  "builtin" (default) - inference.VariableElimination, no extra dependency
  "pgmpy"             - pgmpy VariableElimination (pip install pgmpy); also used by tests as a cross-check
"""
import itertools
import os
import numpy as np
import cpt_tables as T
from inference import VariableElimination as BuiltinVE, brute_force_query

DIFF = ["Easy", "Hard"]
WEAK = ["Low", "Med", "High"]
DAYS = ["Many", "Some", "Few"]
STRESS = ["Low", "High"]
ACTIONS = ["Intense", "Light", "Rest"]
READY = ["Low", "Med", "High"]
EXAM = ["Good", "Poor"]

# Utility U(Exam, StressAfter) = W_EXAM*[Exam=Good] - W_STRESS*[StressAfter=High]
W_EXAM = 100.0
W_STRESS = 45.0
TIE_EPS = 1.0   # if two actions are within 1 EU point, prefer the one with lower P(StressAfter=High)

MASTERY_HARD_BELOW = 60   # mastery score (0-100) below this => concept counts as "Hard" for this student

STATES = {"D1": DIFF, "D2": DIFF, "D3": DIFF, "Days": DAYS, "Stress": STRESS, "Action": ACTIONS,
          "Weakness": WEAK, "Readiness": READY, "Exam": EXAM, "StressAfter": STRESS}
PARENTS = {"D1": [], "D2": [], "D3": [], "Days": [], "Stress": [], "Action": [],
           "Weakness": ["D1", "D2", "D3"],
           "Readiness": ["Weakness", "Action", "Days"],
           "Exam": ["Readiness"],
           "StressAfter": ["Stress", "Action", "Days", "Weakness"]}
QUERY_VARS = ["Exam", "StressAfter"]
EVIDENCE_VARS = ["D1", "D2", "D3", "Days", "Stress"]


def _cpt_array(node):
    """P(node | parents) as an ndarray with axes (parent_1..parent_k, node), built from cpt_tables.py."""
    par = PARENTS[node]
    shape = [len(STATES[p]) for p in par] + [len(STATES[node])]
    arr = np.zeros(shape)
    if node in ("D1", "D2", "D3"):
        arr[:] = [1 - T.D_PRIOR_HARD, T.D_PRIOR_HARD]
    elif node == "Days":
        arr[:] = T.DAYS_PRIOR
    elif node == "Stress":
        arr[:] = [1 - T.STRESS_PRIOR_HIGH, T.STRESS_PRIOR_HIGH]
    elif node == "Action":
        arr[:] = [1 / 3] * 3
    else:
        for combo in itertools.product(*[range(len(STATES[p])) for p in par]):
            vals = [STATES[p][i] for p, i in zip(par, combo)]
            if node == "Weakness":
                arr[combo] = T.WEAKNESS_BY_NUM_HARD[sum(v == "Hard" for v in vals)]
            elif node == "Readiness":
                arr[combo] = T.READINESS[tuple(vals)]
            elif node == "Exam":
                g = T.EXAM_GOOD[vals[0]]
                arr[combo] = [g, 1 - g]
            elif node == "StressAfter":
                h = T.STRESS_AFTER_HIGH[tuple(vals)]
                arr[combo] = [1 - h, h]
    return arr


def build_network():
    """Engine-independent description of the Bayes net: states, parents and every CPT as an ndarray."""
    net = {"states": STATES, "parents": PARENTS, "cpt": {n: _cpt_array(n) for n in STATES}}
    for n, a in net["cpt"].items():                       # every CPT row must be a distribution
        assert np.allclose(a.sum(axis=-1), 1.0), f"CPT of {n} does not sum to 1"
    return net


# --------------------------------------------------------------------------------- pgmpy (optional) ----
def build_model():
    """pgmpy version of the same network (only needed with engine='pgmpy' / for the cross-check test)."""
    from pgmpy.models import DiscreteBayesianNetwork
    from pgmpy.factors.discrete import TabularCPD
    net = build_network()
    m = DiscreteBayesianNetwork([(p, n) for n, ps in PARENTS.items() for p in ps])
    cpds = []
    for n in STATES:
        par = PARENTS[n]
        card = len(STATES[n])
        vals = net["cpt"][n].reshape(-1, card).T          # (node card, prod parent cards)
        cpds.append(TabularCPD(n, card, vals, evidence=par or None,
                               evidence_card=[len(STATES[p]) for p in par] or None,
                               state_names={k: STATES[k] for k in [n] + par}))
    m.add_cpds(*cpds)
    assert m.check_model()
    return m


class _PgmpyEngine:
    name = "pgmpy VariableElimination"

    class _Joint:
        def __init__(self, q): self.q = q
        def p(self, **assign): return float(self.q.get_value(**assign))

    def __init__(self):
        from pgmpy.inference import VariableElimination
        self.ve = VariableElimination(build_model())

    def query(self, variables, evidence=None):
        import warnings
        warnings.filterwarnings("ignore")
        return self._Joint(self.ve.query(variables, evidence=evidence or {}, show_progress=False))


def make_inference(engine=None):
    """engine: 'builtin' (default), 'pgmpy', or None -> env var BAYES_ENGINE, else 'builtin'."""
    engine = engine or os.environ.get("BAYES_ENGINE", "builtin")
    if engine == "pgmpy":
        return _PgmpyEngine()
    if engine != "builtin":
        raise ValueError(f"unknown engine {engine!r} (use 'builtin' or 'pgmpy')")
    return BuiltinVE(build_network())


# -------------------------------------------------------------------------------------- decisions ----
def utility(exam, stress_after):
    return W_EXAM * (exam == "Good") - W_STRESS * (stress_after == "High")


def days_bucket(n):
    return "Many" if n > 7 else ("Some" if n >= 3 else "Few")


def mastery_to_difficulty(mastery):
    return "Hard" if mastery < MASTERY_HARD_BELOW else "Easy"


def evaluate_actions(infer, diffs, days_left, stress):
    """{action: {EU, p_good, p_stress_high}}: query the joint P(Exam, StressAfter | evidence, Action=a),
    then EU(a) = sum_{e,s} P(e,s | ...) * U(e,s)."""
    evidence = {"D1": diffs[0], "D2": diffs[1], "D3": diffs[2],
                "Days": days_bucket(days_left), "Stress": stress}
    out = {}
    for a in ACTIONS:
        q = infer.query(QUERY_VARS, evidence={**evidence, "Action": a})
        eu = pg = ps = 0.0
        for e in EXAM:
            for s in STRESS:
                p = q.p(Exam=e, StressAfter=s)
                eu += p * utility(e, s); pg += p * (e == "Good"); ps += p * (s == "High")
        out[a] = {"EU": eu, "p_good": pg, "p_stress_high": ps}
    return out


def choose(results):
    """argmax EU; ties (within TIE_EPS) go to the lower-stress action."""
    top = max(r["EU"] for r in results.values())
    near = [a for a, r in results.items() if top - r["EU"] <= TIE_EPS]
    return min(near, key=lambda a: results[a]["p_stress_high"])


def best_action(infer, diffs, days_left, stress):
    res = evaluate_actions(infer, diffs, days_left, stress)
    return choose(res), res
