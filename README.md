# Bayesian Study Planner (1-person option)

**Course:** COSC 329 Final  
**Prepared by:** Samuel Mwanduka

A calendar-integrated study planner. It takes **upcoming exam dates and per-concept mastery scores**, models the
situation with a handcrafted **Bayesian network** (concept difficulty, current stress, days to exam, ...), computes the
**expected utility** of three actions with exact inference, picks the best one, and **writes it to a calendar**
(offline `.ics` calendar or the real Google Calendar API).

| Action | Calendar effect |
|---|---|
| **Intense** | 5-hour *mandatory* study block today, split across the free gaps around your existing events |
| **Light** | 1-hour review session |
| **Rest** | planner events for the day are cleared and an all-day "Rest day" event is added |

Documents: **REPORT.pdf** (full report), **CPTS.md** (every probability and parameter explained),
`results/` (real test and demo output + screenshots), `out/` (generated `.ics` calendars).

## Quick start

```bash
pip install -r requirements.txt        # only numpy is needed for everything below
python tests.py                        # 33 automated tests
python demo.py                         # all 6 scenarios from scenarios.json, offline calendar, writes out/*.ics
python demo.py --input my_exams.json   # your own exam dates + concept mastery (same format as scenarios.json)
python demo.py --engine pgmpy          # same decisions using pgmpy's Variable Elimination (pip install pgmpy)
python demo.py --google                # live Google Calendar (see "Google Calendar setup")
python tools/run_all.py                # re-run tests + demo and store the output in results/
```

Developed and tested with Python 3.12 (needs 3.9+ for `zoneinfo`). Optional packages are listed in `requirements.txt`.

## Architecture

```
 scenarios.json / my_exams.json            (exam dates, mastery 0-100 per concept, current stress)
          |  planner.load_input()  -> validation (InputError on bad scores, <3 concepts, bad dates ...)
          v
   +--------------+  mastery<60 -> D1,D2,D3 = Hard/Easy     +-------------------------------+
   | planner.py   |  days left   -> Days = Many/Some/Few   | bn_model.py  (10-variable BN) |
   | StudyPlanner | -------------------------------------> |  cpt_tables.py (handcrafted)  |
   |  .plan_day() |  evidence + Action=a for a in 3 actions |  inference.py (Variable Elim.)|
   |              | <------------------------------------- |  query P(Exam, StressAfter|..) |
   +------+-------+   EU(a) = sum P(e,s) * U(e,s)           +-------------------------------+
          | argmax EU  (tie within 1 point -> lower stress)
          v
   calendar_api.py  --  CalendarBackend interface  --  MockCalendar (.ics)  |  GoogleCalendarBackend (API v3)
          |  Intense: schedule_block(5h) | Light: schedule_block(1h) | Rest: clear planner events + all-day event
          v
   calendar events tagged "[StudyPlanner]"  (your own events are never modified);  shortfall warnings if time is short
```

| File | Role |
|---|---|
| `bn_model.py` | network structure, CPT arrays, utility function, expected-utility decision rule |
| `cpt_tables.py` | handcrafted CPT literals + the design parameters they were derived from |
| `inference.py` | built-in exact Variable Elimination + a brute-force enumerator used as a test oracle |
| `planner.py` | input validation, per-exam decisions, daily plan, shortfall detection, progress simulation |
| `calendar_api.py` | `MockCalendar` (+ `.ics` export), `GoogleCalendarBackend`, free-time search, block scheduling |
| `demo.py` | runs all scenarios day by day and prints every action's expected utility |
| `tests.py` | 33 automated tests |
| `tools/` | `run_all.py` (store real results), `make_figures.py`, `make_report.py`, `make_cpts_md.py`, `make_readme.py` |

## Execution flow: student input -> calendar event

1. **Input.** Exam name, date, mastery (0-100) for >= 3 concepts, and the student's current stress (`Low`/`High`).
2. **Evidence.** For each upcoming exam the 3 weakest concepts become `D1,D2,D3` (mastery < 60 => `Hard`); days left
   become `Days` (`Many` > 7, `Some` 3-7, `Few` <= 2); stress is `Stress`.
3. **Inference.** For each action `a` the planner clamps `Action=a` and asks the Bayes net for the joint
   `P(Exam, StressAfter | evidence, Action=a)` (exact Variable Elimination).
4. **Decision.** `EU(a) = sum_(e,s) P(e,s) * U(e,s)` with `U = 100*[Exam=Good] - 45*[StressAfter=High]`;
   the action with maximum EU wins (ties within 1 EU point go to the lower-stress action).
5. **Calendar.** Free gaps (08:00-22:00 around your events) are searched; the 5 h / 1 h block is created, or the day is
   cleared and marked as a rest day. If the free time cannot hold the requested hours the planner **reports the shortfall**.
6. **Next day.** Planning is repeated every day with updated mastery, days left and predicted stress (the demo simulates
   the progress; in real use you would enter new quiz scores).

## Input format (`scenarios.json`)

```json
{"scenarios": {"My term": {
    "start": "2026-12-02", "stress": "Low",
    "busy": [{"title": "Classes", "start": "08:00", "end": "12:00"}],      // optional, demo only: recurring daily commitments
    "exams": [{"name": "COSC 329 Final", "date": "2026-12-12",
               "mastery": {"Bayes nets": 30, "Search/CSP": 25, "Neural nets": 35}}]}}}
```
(JSON itself has no comments - remove the `//` note if you copy this.) Invalid input is rejected with a clear
`InputError`: mastery outside 0-100 or not a number, fewer than 3 concepts, unknown stress value, malformed or past dates,
duplicate exam names. With more than 3 concepts the network uses the 3 weakest.

## Bayes net (10 variables) and inference task

`D1,D2,D3 -> Weakness;  Weakness,Days,Action -> Readiness -> Exam;  Stress,Action,Days,Weakness -> StressAfter`

| Variable | States | Role |
|---|---|---|
| D1, D2, D3 | Easy/Hard | concept difficulty (evidence, from mastery) |
| Days | Many/Some/Few | days remaining (evidence) |
| Stress | Low/High | current stress (evidence) |
| Action | Intense/Light/Rest | decision node, clamped to each candidate |
| Weakness, Readiness | Low/Med/High | hidden |
| **Exam** | Good/Poor | **query** |
| **StressAfter** | Low/High | **query** (includes last-minute cramming stress) |

**Inference task:** for each action, the joint `P(Exam, StressAfter | D1,D2,D3, Days, Stress, Action=a)` using exact
Variable Elimination. The built-in implementation is verified against full-joint enumeration on all 144 evidence
settings (and against pgmpy's VE and Belief Propagation whenever pgmpy is installed). All CPTs and the reasoning behind
each parameter are in **CPTS.md**; the Readiness and StressAfter tables are re-derived from their documented design
parameters by a test.

## Expected output (real run, copied from `results/scenario_results.txt`)

```
Inference engine: builtin Variable Elimination
=== Snapshot: best action vs. concept difficulties (hard = mastery < 60) ===
#hard stress  days  best     EU(Intense) EU(Light  ) EU(Rest   )  P(good) P(stress hi)
0     Low     9     Rest     64.0        75.8        82.4        0.88    0.12
0     Low     5     Rest     64.4        74.7        77.4        0.83    0.13
0     Low     2     Light    64.2        72.5        66.3        0.87    0.33
0     High    9     Rest     51.0        64.1        79.7        0.88    0.18
0     High    5     Rest     51.4        63.0        74.6        0.83    0.19
0     High    2     Rest     51.4        60.8        63.3        0.73    0.21
1     Low     9     Rest     60.4        68.3        70.4        0.76    0.13
1     Low     5     Light    61.1        64.2        59.4        0.80    0.35
1     Low     2     Intense  60.1        56.7        42.3        0.89    0.64
  ...
```

```
=== Struggling student (low mastery, calm) ===
  exam: COSC 329 Final on 2026-12-12  mastery: {'Bayes nets': 30, 'Search/CSP': 25, 'Neural nets': 35}
  Wed Dec 02  stress=Low 
      COSC 329 Final   10d left, 3 hard | EU I= 49.8  L= 49.9  R= 46.4 | chosen: Light   (1h placed)
  Thu Dec 03  stress=Low 
      COSC 329 Final    9d left, 3 hard | EU I= 49.8  L= 49.9  R= 46.4 | chosen: Light   (1h placed)
  Fri Dec 04  stress=Low 
      COSC 329 Final    8d left, 3 hard | EU I= 49.8  L= 49.9  R= 46.4 | chosen: Light   (1h placed)
  Sat Dec 05  stress=Low 
  ...
  -> actions/day (I=Intense L=Light R=Rest; one letter per exam): L L L I I R R R L L | total scheduled 15h
  -> final mastery: COSC 329 Final: {'Bayes nets': 80.0, 'Search/CSP': 85.0, 'Neural nets': 75.0}
```

Shortfall reporting (scenario 6, a packed calendar - only 2 of 5 hours fit):

```
=== Struggling but calendar is packed (shortfall demo) ===
  exam: COSC 329 Final on 2026-12-06  mastery: {'Bayes nets': 30, 'Search/CSP': 25, 'Neural nets': 35}
  Wed Dec 02  stress=Low 
      COSC 329 Final    4d left, 3 hard | EU I= 51.7  L= 41.6  R= 30.2 | chosen: Intense (2h placed)
      !! SHORTFALL: COSC 329 Final: Intense wanted 5h but only 2.0h fit in the free time on Wed Dec 02 (short by 3.0h) - free up time or move commitments
  Thu Dec 03  stress=High
  ...
  -> actions/day (I=Intense L=Light R=Rest; one letter per exam): I I I I | total scheduled 8h
  -> final mastery: COSC 329 Final: {'Bayes nets': 60.0, 'Search/CSP': 55.0, 'Neural nets': 55.0}
```

```
=== Adaptation summary: first-day decision per scenario (EU of every action) ===
scenario                                            exam            days hard stress EU I / L / R              chosen
Struggling student (low mastery, calm)              COSC 329 Final  10   3    Low     49.8 /  49.9 /  46.4     Light
Advanced student (high mastery, calm)               COSC 329 Final  10   0    Low     64.0 /  75.8 /  82.4     Rest
Mixed student (one weak concept, calm)              COSC 329 Final  10   1    Low     60.4 /  68.3 /  70.4     Rest
Struggling AND burnt out (high stress)              COSC 329 Final  10   3    High    36.8 /  37.9 /  43.3     Rest
Two exams (weak in one, strong in the other)        Databases Final 7    3    Low     51.7 /  41.6 /  30.2     Intense
Two exams (weak in one, strong in the other)        COSC 329 Final  12   0    Low     64.0 /  75.8 /  82.4     Rest
Struggling but calendar is packed (shortfall demo)  COSC 329 Final  4    3    Low     51.7 /  41.6 /  30.2     Intense

=== Whole-plan summary ===
Struggling student (low mastery, calm)              L L L I I R R R L L                      15h scheduled, 0 shortfall warning(s)
Advanced student (high mastery, calm)               R R R R R R R R L L                      2h scheduled, 0 shortfall warning(s)
Mixed student (one weak concept, calm)              R R R L L R R R L L                      4h scheduled, 0 shortfall warning(s)
Struggling AND burnt out (high stress)              R L L I I R R R L L                      14h scheduled, 0 shortfall warning(s)
Two exams (weak in one, strong in the other)        IR IR RR RR RR LR LR R R R L L           14h scheduled, 0 shortfall warning(s)
Struggling but calendar is packed (shortfall demo)  I I I I                                  8h scheduled, 4 shortfall warning(s)
```

Test run (`results/test_results.txt`): `Ran 33 tests in 0.733s / OK (skipped=1)`  (1 test skipped only when pgmpy is not installed).

Calendar screenshots (rendered from the exported `.ics` files): `results/screenshots/calendar_scenario1.png`,
`calendar_scenario2.png`, `calendar_scenario6.png`; terminal captures: `terminal_*.png`.

![network](results/screenshots/network.png)
![calendar](results/screenshots/calendar_scenario1.png)

## Google Calendar setup (for `python demo.py --google`)

1. `pip install google-api-python-client google-auth-oauthlib`
2. In the [Google Cloud Console](https://console.cloud.google.com/) create a project and **enable the Google Calendar API**.
3. *APIs & Services -> OAuth consent screen*: choose "External", add your own Google account under **Test users**.
4. *APIs & Services -> Credentials -> Create credentials -> OAuth client ID -> Desktop app*; download the JSON and save it
   as `credentials.json` in the project folder.
5. Run `python demo.py --google --tz America/Vancouver` (use your own time zone). A browser window asks for consent the
   first time; the login is cached in `token.json`. Both files are listed in `.gitignore` - **never commit them**.
6. Open Google Calendar: events titled `[StudyPlanner] ...` appear on the planned days. The planner only ever edits or
   deletes events whose title starts with `[StudyPlanner]`.

Note: `--google` plans against your *real* calendar starting from each scenario's `start` date and writes real events;
use a test calendar (`GoogleCalendarBackend(calendar_id=...)`) or your own `--input` file with your real exams.

## Requirement checklist

| Requirement | Where |
|---|---|
| Calendar API | `calendar_api.py` (`GoogleCalendarBackend` + `MockCalendar`, same interface) |
| Input: upcoming exam dates | `scenarios.json` / `--input` (multiple exams supported, validated) |
| Schedules by mastery of concepts | mastery -> D1..D3 evidence (`planner.py`); re-planned every day |
| Bayes net with difficulty, stress, days | `bn_model.py` |
| 3+ concepts, <= ~10 variables | 3 difficulty nodes, 10 variables total |
| Handcrafted CPTs + parameter explanation | `cpt_tables.py`, `CPTS.md` |
| Inference task + query variables documented | section above, REPORT.pdf section 5 |
| Utility balancing exam success vs stress | `bn_model.utility` (100 / -45) |
| 3+ actions | Intense / Light / Rest |
| Built-in inference algorithm | `inference.VariableElimination` (+ pgmpy as an optional second engine) |
| Expected utility per action, take the best | `evaluate_actions`, `choose` |
| Incorporated into the calendar | `StudyPlanner.plan_day`, `calendar_api.py` |
| Different scenarios -> different behaviour | `demo.py` (6 scenarios + snapshot table), REPORT.pdf section 9 |

## Limitations (stated honestly)

- CPT numbers are hand-set assumptions, not learned from data; mastery < 60 => "Hard" is a fixed threshold.
- The demo simulates progress (each focused hour adds 10 mastery points to the weakest concept) and assumes next-day
  stress equals the model's prediction. These are simulation assumptions, not findings.
- `GoogleCalendarBackend` was **not run against Google's servers** in the development environment (no network /
  credentials); its request construction is tested against a fake API client. Please try it once with your own credentials.
- pgmpy was not installable in the development environment, so the pgmpy engine path was **not executed** there; the
  built-in engine is the default and is verified against brute-force enumeration.
- Only one 08:00-22:00 window per day is searched; events spanning midnight and all-day events are not treated as busy time.
