"""Simple desktop interface for demonstrating the Bayesian Study Planner.
Run with: python app.py
Uses the offline MockCalendar only; it does not connect to Google Calendar.
"""
import copy
import datetime as dt
import json
import os
import tkinter as tk
from tkinter import ttk, messagebox

import bn_model as bn
from calendar_api import MockCalendar
from demo import add_busy_life, DEFAULT_BUSY
from planner import StudyPlanner, load_input

ROOT = os.path.dirname(os.path.abspath(__file__))


class StudyPlannerApp:
    def __init__(self, root):
        self.root = root
        self.root.title("Bayesian Study Planner")
        self.root.geometry("1080x760")
        self.root.minsize(900, 650)
        self.root.configure(bg="#f4f6f8")
        self.scenarios = load_input(os.path.join(ROOT, "scenarios.json"))
        self.selected_summary = None
        self.calendar = None
        self._style()
        self._build()
        self.run_plan()

    def _style(self):
        style = ttk.Style()
        try:
            style.theme_use("clam")
        except tk.TclError:
            pass
        style.configure("TCombobox", padding=7, font=("Segoe UI", 10))
        style.configure("Treeview", font=("Segoe UI", 10), rowheight=28, background="white", fieldbackground="white")
        style.configure("Treeview.Heading", font=("Segoe UI", 10, "bold"))
        style.configure("TButton", font=("Segoe UI", 10, "bold"), padding=9)

    def _build(self):
        header = tk.Frame(self.root, bg="#18324b", padx=26, pady=22)
        header.pack(fill="x")
        tk.Label(header, text="BAYESIAN STUDY PLANNER", bg="#18324b", fg="white",
                 font=("Segoe UI", 21, "bold")).pack(anchor="w")
        tk.Label(header, text="A smarter way to decide when to study and when to rest.",
                 bg="#18324b", fg="#d8e5ef", font=("Segoe UI", 10)).pack(anchor="w", pady=(4, 0))
        tk.Label(header, text="COSC 329 Final  |  Prepared by Samuel Mwanduka",
                 bg="#18324b", fg="#d8e5ef", font=("Segoe UI", 9)).pack(anchor="w", pady=(7, 0))

        controls = tk.Frame(self.root, bg="#f4f6f8", padx=26, pady=16)
        controls.pack(fill="x")
        tk.Label(controls, text="Choose a student scenario", bg="#f4f6f8", fg="#263746",
                 font=("Segoe UI", 10, "bold")).pack(side="left")
        self.scenario_var = tk.StringVar(value=list(self.scenarios)[0])
        self.combo = ttk.Combobox(controls, textvariable=self.scenario_var,
                                  values=list(self.scenarios), state="readonly", width=48)
        self.combo.pack(side="left", padx=12)
        ttk.Button(controls, text="Generate study plan", command=self.run_plan).pack(side="left")
        ttk.Button(controls, text="Export calendar (.ics)", command=self.export_calendar).pack(side="left", padx=8)

        self.profile = tk.Label(self.root, text="", bg="white", fg="#263746", justify="left",
                                anchor="w", padx=18, pady=14, font=("Segoe UI", 10))
        self.profile.pack(fill="x", padx=26, pady=(0, 12))

        body = tk.Frame(self.root, bg="#f4f6f8", padx=26)
        body.pack(fill="both", expand=True)
        left = tk.Frame(body, bg="#f4f6f8")
        left.pack(side="left", fill="both", expand=True)
        right = tk.Frame(body, bg="#f4f6f8", width=330)
        right.pack(side="right", fill="y", padx=(16, 0))

        tk.Label(left, text="FIRST-DAY DECISION", bg="#f4f6f8", fg="#18324b",
                 font=("Segoe UI", 11, "bold")).pack(anchor="w", pady=(0, 7))
        cols = ("action", "hours", "exam_chance", "stress_chance", "utility")
        self.table = ttk.Treeview(left, columns=cols, show="headings", height=4)
        headings = {"action":"Option", "hours":"Study time", "exam_chance":"P(Good exam)",
                    "stress_chance":"P(High stress)", "utility":"Expected utility"}
        widths = {"action":120, "hours":100, "exam_chance":130, "stress_chance":130, "utility":130}
        for c in cols:
            self.table.heading(c, text=headings[c])
            self.table.column(c, width=widths[c], anchor="center")
        self.table.pack(fill="x")

        tk.Label(left, text="DAY-BY-DAY PLAN", bg="#f4f6f8", fg="#18324b",
                 font=("Segoe UI", 11, "bold")).pack(anchor="w", pady=(18, 7))
        self.output = tk.Text(left, height=17, wrap="word", font=("Consolas", 10),
                              bg="white", fg="#263746", relief="flat", padx=14, pady=12)
        self.output.pack(fill="both", expand=True)
        self.output.configure(state="disabled")

        tk.Label(right, text="WHAT THE MODEL CONSIDERS", bg="#f4f6f8", fg="#18324b",
                 font=("Segoe UI", 11, "bold")).pack(anchor="w", pady=(0, 7))
        self.info = tk.Text(right, width=38, height=15, wrap="word", font=("Segoe UI", 10),
                            bg="white", fg="#263746", relief="flat", padx=14, pady=12)
        self.info.pack(fill="x")
        self.info.insert("1.0", "1. Concept mastery\nThe three weakest concepts are used. Scores below 60 are treated as difficult.\n\n2. Exam timing\nThe model groups the time remaining into Many, Some or Few days.\n\n3. Current stress\nThe student reports Low or High stress.\n\n4. Bayesian reasoning\nThe system estimates exam and stress outcomes for each possible action.\n\n5. Calendar\nThe offline calendar places study blocks around existing commitments.")
        self.info.configure(state="disabled")
        self.status = tk.Label(self.root, text="Offline demonstration mode • No Google account connection", 
                               bg="#e8edf2", fg="#536575", anchor="w", padx=26, pady=9,
                               font=("Segoe UI", 9))
        self.status.pack(fill="x", side="bottom")

    def _set_output(self, text):
        self.output.configure(state="normal")
        self.output.delete("1.0", "end")
        self.output.insert("1.0", text)
        self.output.configure(state="disabled")

    def run_plan(self):
        name = self.scenario_var.get()
        sc = self.scenarios[name]
        exams = copy.deepcopy(sc["exams"])
        start = sc["start"]
        last = max(e.date for e in exams)
        self.calendar = MockCalendar()
        add_busy_life(self.calendar, start, (last - start).days + 1, sc.get("busy", DEFAULT_BUSY))
        planner = StudyPlanner(self.calendar)
        stress = sc["stress"]
        first = None
        lines = [f"SCENARIO: {name}", "=" * 68]
        total_hours = 0.0
        warning_count = 0
        day = start
        while day < last:
            plan = planner.plan_day(day, exams, stress)
            if first is None:
                first = plan
            lines.append(f"\n{day:%a %b %d}  |  Starting stress: {stress}")
            if plan.rest_day:
                lines.append("  Planner recommendation: REST DAY")
            for d in plan.decisions:
                lines.append(f"  {d.exam.name}: {d.action} ({d.placed_h:.1f}h placed / {d.requested_h:.0f}h requested)")
                lines.append(f"    Weakest concepts: {', '.join(d.concepts)}")
                for w in plan.warnings:
                    if d.exam.name in w:
                        lines.append(f"    WARNING: {w}")
                        warning_count += 1
                planner.apply_progress(d.exam, d.placed_h)
                total_hours += d.placed_h
            stress = plan.next_stress
            day += dt.timedelta(days=1)
        lines.extend(["\n" + "=" * 68, f"Total study time scheduled: {total_hours:.1f} hours",
                      f"Calendar shortfall warnings: {warning_count}", "\nCALENDAR PREVIEW"])
        for event in sorted(self.calendar.events.values(), key=lambda e: (e["start"], e["title"])):
            if event.get("all_day"):
                when = event["start"].strftime("%a %b %d") + "  ALL DAY"
            else:
                when = event["start"].strftime("%a %b %d  %H:%M") + "-" + event["end"].strftime("%H:%M")
            lines.append(f"  {when}  {event['title']}")
        lines.append("\nNote: progress and next-day stress are simulated in this demonstration.")
        self.selected_summary = {"name": name, "first": first, "total": total_hours, "warnings": warning_count}
        self.profile.config(text=(f"STUDENT PROFILE     Stress: {sc['stress']}     Start date: {start:%a %b %d, %Y}\n"
                                  + "EXAMS     " + " | ".join(f"{e.name}: {e.date:%b %d}" for e in sc["exams"])
                                  + "\nCONCEPT MASTERY     " + " | ".join(
                                      f"{e.name}: " + ", ".join(f"{k} {v}%" for k,v in e.mastery.items()) for e in sc["exams"])))
        for item in self.table.get_children():
            self.table.delete(item)
        for action in bn.ACTIONS:
            r = first.decisions[0].results[action]
            hrs = {"Intense":"5 hours", "Light":"1 hour", "Rest":"0 hours"}[action]
            self.table.insert("", "end", values=(action, hrs, f"{r['p_good']:.1%}",
                                                   f"{r['p_stress_high']:.1%}", f"{r['EU']:.1f}"))
        self._set_output("\n".join(lines))
        self.status.config(text=f"Showing: {name}  •  {total_hours:.1f} study hours scheduled  •  Offline calendar simulation")

    def export_calendar(self):
        if self.calendar is None:
            messagebox.showinfo("Generate a plan first", "Choose a scenario and generate a plan before exporting.")
            return
        path = os.path.join(ROOT, "out", "interface_demo.ics")
        os.makedirs(os.path.dirname(path), exist_ok=True)
        self.calendar.export_ics(path)
        messagebox.showinfo("Calendar exported", f"Your offline calendar file was saved here:\n{path}\n\nImport this .ics file into a calendar app to view the events.")


if __name__ == "__main__":
    root = tk.Tk()
    app = StudyPlannerApp(root)
    root.mainloop()
