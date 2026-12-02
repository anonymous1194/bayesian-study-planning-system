"""Regenerates CPTS.md straight from cpt_tables.py so the documented numbers can never drift from the model."""
import os, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.chdir(ROOT); sys.path.insert(0, ROOT)
import cpt_tables as T

L = []
w = L.append
w("# CPTs and parameter explanations\n")
w("Every number below is a literal value in `cpt_tables.py` (2 decimals). The two big tables (Readiness, StressAfter) were "
  "derived from the small set of **design parameters** listed in their sections; `tests.py` re-derives them from those "
  "parameters (`test_cpts_match_documented_design_parameters`) so this explanation and the model cannot disagree. "
  "All values are **handcrafted assumptions**, not learned from data - edit `cpt_tables.py` to re-tune.\n")
w("## Network and query\n")
w("```\nD1, D2, D3 -> Weakness\nWeakness, Days, Action -> Readiness -> Exam            (QUERY)\n"
  "Stress, Action, Days, Weakness -> StressAfter                         (QUERY)\n```\n")
w("* **Evidence** (observed at planning time): D1, D2, D3, Days, Stress.\n"
  "* **Decision**: Action - not observed; it is *clamped* to each candidate action in turn.\n"
  "* **Query**: the joint P(Exam, StressAfter | evidence, Action=a), answered by exact Variable Elimination.\n"
  "* **Utility**: U = 100*[Exam=Good] - 45*[StressAfter=High]; EU(a) = sum P(e,s | ..., a) U(e,s).\n")
w("## Priors (root nodes)\n")
w(f"* **D1, D2, D3** (difficulty of three concepts *for this student*): P(Hard) = {T.D_PRIOR_HARD}. At run time they are "
  "*evidence*, set from mastery scores: mastery < 60 => Hard, else Easy. The prior is only used if a concept is unobserved.")
w(f"* **Days** (days to exam): Many (> 7) / Some (3-7) / Few (<= 2) with prior {T.DAYS_PRIOR}. Evidence at run time.")
w(f"* **Stress** (current stress): P(High) = {T.STRESS_PRIOR_HIGH}. Evidence at run time.")
w("* **Action** (decision node): uniform 1/3 each; irrelevant at run time because it is clamped.\n")
w("## Weakness | D1, D2, D3\n")
w("Meaning: overall gap in understanding. Assumption: only the **number** of hard concepts matters (the concepts are "
  "exchangeable), and each extra hard concept shifts probability mass from Low to High weakness.\n")
w("| #Hard | P(Low) | P(Med) | P(High) |\n|---|---|---|---|")
for k, r in T.WEAKNESS_BY_NUM_HARD.items():
    w(f"| {k} | {r[0]} | {r[1]} | {r[2]} |")
w("\n## Readiness | Weakness, Action, Days\n")
w("Meaning: projected readiness on exam day (Low/Med/High). Score on a 0-3 scale:\n")
w("`score = start(Weakness) + later(Days) + gain(Action) * urgency(Days)`, then turned into Low/Med/High with a Gaussian "
  f"kernel centred at {T.R_CENTRES} (sigma {T.R_SIGMA}) and normalised.\n")
w("| Parameter | Values | Reasoning |\n|---|---|---|")
w(f"| start(Weakness) | {T.R_START} | a student with little weakness starts near ready, a very weak one starts near 0 |")
w(f"| later(Days) | {T.R_LATER} | more days left => more chances to study later |")
w(f"| gain(Action) | {T.R_GAIN} | an intense 5 h block helps most, a 1 h review a little, rest nothing |")
w(f"| urgency(Days) | {T.R_URGENCY} | with many days left skipping today can be made up (x0.6); with few it cannot (x1.4) |\n")
w("| Weakness | Action | Days | P(Low) | P(Med) | P(High) |\n|---|---|---|---|---|---|")
for (wk, a, d), r in T.READINESS.items():
    w(f"| {wk} | {a} | {d} | {r[0]} | {r[1]} | {r[2]} |")
w("\n## Exam | Readiness  (QUERY variable)\n")
w("| Readiness | P(Good) | P(Poor) |\n|---|---|---|")
for k, g in T.EXAM_GOOD.items():
    w(f"| {k} | {g} | {round(1 - g, 2)} |")
w("\nAssumption: even a fully prepared student can have a bad day (0.92, not 1.0) and an unprepared one can get lucky (0.15).\n")
w("## StressAfter | Stress, Action, Days, Weakness  (QUERY variable)\n")
w("Meaning: the student's stress after today's choice, **including last-minute cramming stress**. Logistic model:\n")
w(f"`z = {T.S_BIAS} + {T.S_HIGH_BONUS}*[Stress=High] + fatigue(Action)*(1 + {T.S_HIGH_FATIGUE_MULT}*[Stress=High]) + anxiety`, "
  "`P(High) = 1/(1+e^-z)`, with `anxiety = pressure(Days) * unprepared(Weakness) * relief(Action)`.\n")
w("| Parameter | Values | Reasoning |\n|---|---|---|")
w(f"| fatigue(Action) | {T.S_FATIGUE} | intense work strains you, rest recovers you; the strain is x1.5 if you were already stressed |")
w(f"| pressure(Days) | {T.S_DAYS_PRESSURE} | the closer the exam the stronger the \"I am not ready\" panic |")
w(f"| unprepared(Weakness) | {T.S_UNPREPARED} | panic only exists if there is something to be unprepared about |")
w(f"| relief(Action) | {T.S_RELIEF} | studying calms the panic (small multiplier); resting does not (large multiplier) |\n")
w("Consequences: resting with a weak grasp and few days left is stressful (the multiplier is large), and cramming is stressful "
  "too (fatigue is large) - exactly the trade-off the planner has to balance.\n")
w("| Stress | Action | Days | Weakness | P(High) | P(Low) |\n|---|---|---|---|---|---|")
for (s, a, d, wk), h in T.STRESS_AFTER_HIGH.items():
    w(f"| {s} | {a} | {d} | {wk} | {h} | {round(1 - h, 2)} |")
w("\n## Sensitivity of the utility weights\n")
w("`W_EXAM = 100`, `W_STRESS = 45` (`bn_model.py`): one stressed-out day costs 45% of the value of a good exam. Raising "
  "`W_STRESS` makes the planner choose Rest/Light more often; lowering it makes it choose Intense more often. "
  "`TIE_EPS = 1` makes the planner prefer the lower-stress action when two actions are within one utility point.\n")
open("CPTS.md", "w").write("\n".join(L) + "\n")
print("CPTS.md written")
