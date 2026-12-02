# CPTs and parameter explanations

The probability values used by the network are listed below and stored in `cpt_tables.py`. Some tables are written out directly, while the Readiness and StressAfter tables are generated from the smaller sets of parameters explained in those sections. The tests rebuild those tables and check that they still match the values used by the model.

These probabilities were chosen for this project. They are not learned from a dataset of real students, so they should be treated as modelling assumptions rather than measured facts.

## Network and query

```
D1, D2, D3 -> Weakness
Weakness, Days, Action -> Readiness -> Exam            (QUERY)
Stress, Action, Days, Weakness -> StressAfter                         (QUERY)
```

* **Evidence** (observed at planning time): D1, D2, D3, Days, Stress.
* **Decision**: Action - not observed; it is *clamped* to each candidate action in turn.
* **Query**: the joint P(Exam, StressAfter | evidence, Action=a), answered by exact Variable Elimination.
* **Utility**: U = 100*[Exam=Good] - 45*[StressAfter=High]; EU(a) = sum P(e,s | ..., a) U(e,s).

## Priors (root nodes)

* **D1, D2, D3** (difficulty of three concepts *for this student*): P(Hard) = 0.4. At run time they are *evidence*, set from mastery scores: mastery < 60 => Hard, else Easy. The prior is only used if a concept is unobserved.
* **Days** (days to exam): Many (> 7) / Some (3-7) / Few (<= 2) with prior (0.4, 0.4, 0.2). Evidence at run time.
* **Stress** (current stress): P(High) = 0.4. Evidence at run time.
* **Action** (decision node): uniform 1/3 each; irrelevant at run time because it is clamped.

## Weakness | D1, D2, D3

This variable gives the network an overall picture of the student's difficulty. For this version of the model, I use the number of Hard concepts rather than their names. As that number increases, the probability of High weakness increases.

| #Hard | P(Low) | P(Med) | P(High) |
|---|---|---|---|
| 0 | 0.85 | 0.14 | 0.01 |
| 1 | 0.35 | 0.5 | 0.15 |
| 2 | 0.08 | 0.42 | 0.5 |
| 3 | 0.02 | 0.18 | 0.8 |

## Readiness | Weakness, Action, Days

Readiness represents how prepared the student may be by exam day. The model first calculates a score from 0 to 3:

`score = start(Weakness) + later(Days) + gain(Action) * urgency(Days)`, then turned into Low/Med/High with a Gaussian kernel centred at (0.5, 1.5, 2.5) (sigma 0.6) and normalised.

| Parameter | Values | Reasoning |
|---|---|---|
| start(Weakness) | {'Low': 2.2, 'Med': 1.2, 'High': 0.4} | a student with little weakness starts near ready, a very weak one starts near 0 |
| later(Days) | {'Many': 0.9, 'Some': 0.5, 'Few': 0.0} | more days left => more chances to study later |
| gain(Action) | {'Intense': 1.3, 'Light': 0.6, 'Rest': 0.0} | an intense 5 h block helps most, a 1 h review a little, rest nothing |
| urgency(Days) | {'Many': 0.6, 'Some': 1.0, 'Few': 1.4} | with many days left skipping today can be made up (x0.6); with few it cannot (x1.4) |

| Weakness | Action | Days | P(Low) | P(Med) | P(High) |
|---|---|---|---|---|---|
| Low | Intense | Many | 0.0 | 0.01 | 0.99 |
| Low | Intense | Some | 0.0 | 0.0 | 1.0 |
| Low | Intense | Few | 0.0 | 0.0 | 1.0 |
| Low | Light | Many | 0.0 | 0.02 | 0.98 |
| Low | Light | Some | 0.0 | 0.03 | 0.97 |
| Low | Light | Few | 0.0 | 0.05 | 0.95 |
| Low | Rest | Many | 0.0 | 0.04 | 0.96 |
| Low | Rest | Some | 0.0 | 0.13 | 0.87 |
| Low | Rest | Few | 0.01 | 0.36 | 0.63 |
| Med | Intense | Many | 0.0 | 0.08 | 0.92 |
| Med | Intense | Some | 0.0 | 0.06 | 0.94 |
| Med | Intense | Few | 0.0 | 0.06 | 0.94 |
| Med | Light | Many | 0.0 | 0.22 | 0.78 |
| Med | Light | Some | 0.01 | 0.3 | 0.69 |
| Med | Light | Few | 0.03 | 0.46 | 0.51 |
| Med | Rest | Many | 0.02 | 0.42 | 0.56 |
| Med | Rest | Some | 0.09 | 0.63 | 0.28 |
| Med | Rest | Few | 0.34 | 0.59 | 0.07 |
| High | Intense | Many | 0.02 | 0.44 | 0.54 |
| High | Intense | Some | 0.01 | 0.36 | 0.63 |
| High | Intense | Few | 0.01 | 0.35 | 0.64 |
| High | Light | Many | 0.1 | 0.65 | 0.25 |
| High | Light | Some | 0.17 | 0.67 | 0.16 |
| High | Light | Few | 0.31 | 0.61 | 0.08 |
| High | Rest | Many | 0.28 | 0.63 | 0.09 |
| High | Rest | Some | 0.56 | 0.42 | 0.02 |
| High | Rest | Few | 0.84 | 0.16 | 0.0 |

## Exam | Readiness  (QUERY variable)

| Readiness | P(Good) | P(Poor) |
|---|---|---|
| Low | 0.15 | 0.85 |
| Med | 0.55 | 0.45 |
| High | 0.92 | 0.08 |

Assumption: even a fully prepared student can have a bad day (0.92, not 1.0) and an unprepared one can get lucky (0.15).

## StressAfter | Stress, Action, Days, Weakness  (QUERY variable)

This variable estimates the student's stress after taking the selected action. It includes both the strain of studying and the worry that can come from feeling unprepared as the exam gets closer. The probability is calculated with a logistic model:

`z = -1.0 + 1.0*[Stress=High] + fatigue(Action)*(1 + 0.5*[Stress=High]) + anxiety`, `P(High) = 1/(1+e^-z)`, with `anxiety = pressure(Days) * unprepared(Weakness) * relief(Action)`.

| Parameter | Values | Reasoning |
|---|---|---|
| fatigue(Action) | {'Intense': 1.4, 'Light': 0.2, 'Rest': -1.0} | intense work strains you, rest recovers you; the strain is x1.5 if you were already stressed |
| pressure(Days) | {'Many': 0.2, 'Some': 0.6, 'Few': 1.4} | the closer the exam the stronger the "I am not ready" panic |
| unprepared(Weakness) | {'Low': 0.0, 'Med': 0.5, 'High': 1.0} | panic only exists if there is something to be unprepared about |
| relief(Action) | {'Intense': 0.3, 'Light': 0.7, 'Rest': 1.2} | studying calms the panic (small multiplier); resting does not (large multiplier) |

This setup means that resting can still be stressful when the student has several weak concepts and the exam is close. An intense session can also increase stress because of its fatigue value. The planner has to compare these two effects rather than assuming that studying is always better or that resting is always better.

| Stress | Action | Days | Weakness | P(High) | P(Low) |
|---|---|---|---|---|---|
| Low | Intense | Many | Low | 0.6 | 0.4 |
| Low | Intense | Many | Med | 0.61 | 0.39 |
| Low | Intense | Many | High | 0.61 | 0.39 |
| Low | Intense | Some | Low | 0.6 | 0.4 |
| Low | Intense | Some | Med | 0.62 | 0.38 |
| Low | Intense | Some | High | 0.64 | 0.36 |
| Low | Intense | Few | Low | 0.6 | 0.4 |
| Low | Intense | Few | Med | 0.65 | 0.35 |
| Low | Intense | Few | High | 0.69 | 0.31 |
| Low | Light | Many | Low | 0.31 | 0.69 |
| Low | Light | Many | Med | 0.33 | 0.67 |
| Low | Light | Many | High | 0.34 | 0.66 |
| Low | Light | Some | Low | 0.31 | 0.69 |
| Low | Light | Some | Med | 0.36 | 0.64 |
| Low | Light | Some | High | 0.41 | 0.59 |
| Low | Light | Few | Low | 0.31 | 0.69 |
| Low | Light | Few | Med | 0.42 | 0.58 |
| Low | Light | Few | High | 0.54 | 0.46 |
| Low | Rest | Many | Low | 0.12 | 0.88 |
| Low | Rest | Many | Med | 0.13 | 0.87 |
| Low | Rest | Many | High | 0.15 | 0.85 |
| Low | Rest | Some | Low | 0.12 | 0.88 |
| Low | Rest | Some | Med | 0.16 | 0.84 |
| Low | Rest | Some | High | 0.22 | 0.78 |
| Low | Rest | Few | Low | 0.12 | 0.88 |
| Low | Rest | Few | Med | 0.24 | 0.76 |
| Low | Rest | Few | High | 0.42 | 0.58 |
| High | Intense | Many | Low | 0.89 | 0.11 |
| High | Intense | Many | Med | 0.89 | 0.11 |
| High | Intense | Many | High | 0.9 | 0.1 |
| High | Intense | Some | Low | 0.89 | 0.11 |
| High | Intense | Some | Med | 0.9 | 0.1 |
| High | Intense | Some | High | 0.91 | 0.09 |
| High | Intense | Few | Low | 0.89 | 0.11 |
| High | Intense | Few | Med | 0.91 | 0.09 |
| High | Intense | Few | High | 0.93 | 0.07 |
| High | Light | Many | Low | 0.57 | 0.43 |
| High | Light | Many | Med | 0.59 | 0.41 |
| High | Light | Many | High | 0.61 | 0.39 |
| High | Light | Some | Low | 0.57 | 0.43 |
| High | Light | Some | Med | 0.62 | 0.38 |
| High | Light | Some | High | 0.67 | 0.33 |
| High | Light | Few | Low | 0.57 | 0.43 |
| High | Light | Few | Med | 0.69 | 0.31 |
| High | Light | Few | High | 0.78 | 0.22 |
| High | Rest | Many | Low | 0.18 | 0.82 |
| High | Rest | Many | Med | 0.2 | 0.8 |
| High | Rest | Many | High | 0.22 | 0.78 |
| High | Rest | Some | Low | 0.18 | 0.82 |
| High | Rest | Some | Med | 0.24 | 0.76 |
| High | Rest | Some | High | 0.31 | 0.69 |
| High | Rest | Few | Low | 0.18 | 0.82 |
| High | Rest | Few | Med | 0.34 | 0.66 |
| High | Rest | Few | High | 0.54 | 0.46 |

## Sensitivity of the utility weights

`W_EXAM = 100`, `W_STRESS = 45` (`bn_model.py`): one stressed-out day costs 45% of the value of a good exam. Raising `W_STRESS` makes the planner choose Rest/Light more often; lowering it makes it choose Intense more often. `TIE_EPS = 1` makes the planner prefer the lower-stress action when two actions are within one utility point.

