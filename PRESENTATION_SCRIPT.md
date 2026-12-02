# Bayesian Study Planner – Video Presentation Guide

**Course:** COSC 329 Final  
**Presenter:** Samuel Mwanduka

Suggested length: 4–5 minutes. The easiest format is a screen recording of the desktop interface with your voice. You do not need to show your face.

## Before recording

1. Extract the project ZIP.
2. Open the `Bayesian-Study-Planner` folder in VS Code.
3. Open Terminal → New Terminal.
4. Run `pip install -r requirements.txt` once.
5. Run `python tests.py` and check that it ends with `OK (skipped=1)`.
6. Run `python app.py` to open the desktop interface.
7. Close unrelated windows and notifications before recording.

The interface is an offline demonstration using the project's `MockCalendar`. It does not connect to or modify a real Google Calendar.

## Video script and screen actions

### 0:00–0:35 — Opening skit: “The night before the exam”

**Screen:** Start with a plain title card that says “Exam in 10 days…” or show yourself looking at the project window. You can play both parts by changing your voice, or ask a friend to play the student.

**Student:** “I have exams coming up. Some topics are still difficult, and I don't know whether I should study for hours, do a quick review, or take a break. How do I decide?”

**Planner voice:** “Let's look at the information first. I can compare the options using your exam dates, topic mastery and stress level.”

**Presenter:** “This is the idea behind my project, the Bayesian Study Planner.”

### 0:35–1:05 — Explain the goal

**Screen:** Show the main interface and its title.

**Say:** “The project is designed to help a student decide what kind of study session makes sense on a particular day. It considers upcoming exam dates, mastery scores for course concepts and the student's current stress level. It then compares three actions: an intense five-hour session, a one-hour light review, or a rest day.”

### 1:05–2:05 — Demonstrate the struggling student

**Screen actions:**
1. In the scenario dropdown, choose `Struggling student (low mastery, calm)`.
2. Click **Generate study plan**.
3. Point to the student profile at the top.
4. Point to the first-day decision table.

**Say:** “This first example is a student with a COSC 329 final in ten days. Their three concepts have mastery scores of 30, 25 and 35 percent, and their stress is currently low. Since all three scores are below 60, the model treats all three concepts as difficult.”

“Here we can compare all three options. The expected utility is about 49.8 for Intense, 49.9 for Light and 46.4 for Rest. Light is selected. The first two values are very close, and the program has a tie-breaking rule: when two actions are within one utility point, it chooses the one with the lower predicted stress.”

“Below that, the interface shows the plan day by day, including the scheduled hours and the calendar preview.”

### 2:05–2:45 — Show that the decision changes

**Screen actions:**
1. Select `Advanced student (high mastery, calm)`.
2. Click **Generate study plan**.
3. Point to the expected-utility table and selected Rest recommendation.
4. Select `Struggling AND burnt out (high stress)` and generate again.

**Say:** “The planner does not give every student the same answer. In this advanced-student example, the concepts are already well understood, so Rest has the highest expected utility. In the next example, the student has low mastery but is already highly stressed. The model chooses Rest on the first day because the predicted stress cost of intense study is much higher.”

“This shows how the recommendation depends on more than just the exam date or the mastery scores.”

### 2:45–3:25 — Show calendar scheduling and a limitation

**Screen actions:**
1. Select `Struggling but calendar is packed (shortfall demo)`.
2. Click **Generate study plan**.
3. Scroll the day-by-day output to show the shortfall warning and calendar preview.
4. Click **Export calendar (.ics)**. Show the confirmation message.

**Say:** “The planner also checks the student's available time. In this example, the calendar is packed with classes, a lab and work. The model wants an intense five-hour block, but only two hours fit into the available time. Instead of pretending that all five hours were scheduled, the program reports a shortfall.”

“The interface uses an offline calendar and can export an ICS file. The code also includes a Google Calendar backend, but live Google sign-in has not been configured or tested, so I am not presenting that as a working live connection.”

### 3:25–4:05 — Briefly explain how it works

**Screen:** Switch to VS Code and show the file list. Do not read the code line by line.

**Say:** “The project is split into separate parts. `planner.py` validates the input and coordinates the daily plan. `bn_model.py` contains the Bayesian network and expected-utility decision. `cpt_tables.py` stores the probability tables. `inference.py` performs Variable Elimination. `calendar_api.py` handles the offline calendar and contains the Google Calendar backend. `app.py` is the desktop interface, and `tests.py` contains the automated tests.”

“The Bayesian network has ten variables. For each action, the inference code estimates the joint probabilities of the exam result and the student's stress after the action. The program calculates expected utility and selects the action with the highest value, using the lower-stress tie-break when needed.”

### 4:05–4:40 — Testing, reflection and conclusion

**Screen:** Show the terminal and run `python tests.py` if time permits. Point to the final test summary.

**Say:** “The project includes 33 automated tests. In the recorded run, they passed, with one optional comparison test skipped because pgmpy was not installed. The built-in inference implementation is also checked against a separate brute-force calculation.”

“One thing I learned from this project is that building a Bayesian network is not just about putting probabilities into a table. I had to connect the model to an actual decision and then make that decision useful through the planner and calendar. I also learned that the results depend on the assumptions in the probability tables. They are not proof that the planner will improve real students' grades or stress.”

“Overall, the project brings together Bayesian reasoning, expected utility, scheduling and software testing in one study-planning example. Thank you for watching.”

## How this matches the presentation rubric

- **Overview (5 points):** Introduce the project, explain the problem, identify the inputs and describe the three actions.
- **Progress (5 points):** Show the desktop interface, the working planner, six prepared scenarios, calendar preview and automated tests. Be clear about the Google Calendar limitation.
- **Feature demo (10 points):** Demonstrate a scenario, compare the expected-utility values, show how a different student receives a different recommendation, and show calendar scheduling and shortfall reporting.

## Important accuracy notes

- The CPT probabilities are handcrafted assumptions, not learned from student data.
- The demo simulates progress by adding 10 mastery points to the weakest concept for each focused study hour.
- The planner makes a one-day decision and repeats it each day; it is not a globally optimal multi-day schedule.
- The desktop interface uses `MockCalendar` and exports `.ics` files.
- The Google Calendar backend is implemented but was not tested against Google's live servers. Do not claim that it is connected.
- The pgmpy comparison test is optional and was skipped in the recorded test run.

Before submitting, edit the reflection lines so they describe what you personally worked on and learned. Do not claim a feature or test you did not personally verify.
