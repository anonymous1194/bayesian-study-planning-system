"""Literal CPT tables (handcrafted values, 2 decimals). Rationale for every number is in README/CPTS.md."""

D_PRIOR_HARD = 0.40            # P(D_i = Hard) before looking at mastery scores
DAYS_PRIOR = (0.40, 0.40, 0.20)  # Many, Some, Few
STRESS_PRIOR_HIGH = 0.40

# P(Weakness = Low/Med/High | number of Hard concepts among D1,D2,D3)
WEAKNESS_BY_NUM_HARD = {
    0: (0.85, 0.14, 0.01),
    1: (0.35, 0.5, 0.15),
    2: (0.08, 0.42, 0.5),
    3: (0.02, 0.18, 0.8),
}

# P(Readiness = Low/Med/High | Weakness, Action, Days)
READINESS = {
    ("Low", "Intense", "Many"): (0.0, 0.01, 0.99),
    ("Low", "Intense", "Some"): (0.0, 0.0, 1.0),
    ("Low", "Intense", "Few"): (0.0, 0.0, 1.0),
    ("Low", "Light", "Many"): (0.0, 0.02, 0.98),
    ("Low", "Light", "Some"): (0.0, 0.03, 0.97),
    ("Low", "Light", "Few"): (0.0, 0.05, 0.95),
    ("Low", "Rest", "Many"): (0.0, 0.04, 0.96),
    ("Low", "Rest", "Some"): (0.0, 0.13, 0.87),
    ("Low", "Rest", "Few"): (0.01, 0.36, 0.63),

    ("Med", "Intense", "Many"): (0.0, 0.08, 0.92),
    ("Med", "Intense", "Some"): (0.0, 0.06, 0.94),
    ("Med", "Intense", "Few"): (0.0, 0.06, 0.94),
    ("Med", "Light", "Many"): (0.0, 0.22, 0.78),
    ("Med", "Light", "Some"): (0.01, 0.3, 0.69),
    ("Med", "Light", "Few"): (0.03, 0.46, 0.51),
    ("Med", "Rest", "Many"): (0.02, 0.42, 0.56),
    ("Med", "Rest", "Some"): (0.09, 0.63, 0.28),
    ("Med", "Rest", "Few"): (0.34, 0.59, 0.07),

    ("High", "Intense", "Many"): (0.02, 0.44, 0.54),
    ("High", "Intense", "Some"): (0.01, 0.36, 0.63),
    ("High", "Intense", "Few"): (0.01, 0.35, 0.64),
    ("High", "Light", "Many"): (0.1, 0.65, 0.25),
    ("High", "Light", "Some"): (0.17, 0.67, 0.16),
    ("High", "Light", "Few"): (0.31, 0.61, 0.08),
    ("High", "Rest", "Many"): (0.28, 0.63, 0.09),
    ("High", "Rest", "Some"): (0.56, 0.42, 0.02),
    ("High", "Rest", "Few"): (0.84, 0.16, 0.0),

}

# P(Exam = Good | Readiness)
EXAM_GOOD = {"Low": 0.15, "Med": 0.55, "High": 0.92}

# P(StressAfter = High | Stress, Action, Days, Weakness)
STRESS_AFTER_HIGH = {
    ("Low", "Intense", "Many", "Low"): 0.6,
    ("Low", "Intense", "Many", "Med"): 0.61,
    ("Low", "Intense", "Many", "High"): 0.61,
    ("Low", "Intense", "Some", "Low"): 0.6,
    ("Low", "Intense", "Some", "Med"): 0.62,
    ("Low", "Intense", "Some", "High"): 0.64,
    ("Low", "Intense", "Few", "Low"): 0.6,
    ("Low", "Intense", "Few", "Med"): 0.65,
    ("Low", "Intense", "Few", "High"): 0.69,

    ("Low", "Light", "Many", "Low"): 0.31,
    ("Low", "Light", "Many", "Med"): 0.33,
    ("Low", "Light", "Many", "High"): 0.34,
    ("Low", "Light", "Some", "Low"): 0.31,
    ("Low", "Light", "Some", "Med"): 0.36,
    ("Low", "Light", "Some", "High"): 0.41,
    ("Low", "Light", "Few", "Low"): 0.31,
    ("Low", "Light", "Few", "Med"): 0.42,
    ("Low", "Light", "Few", "High"): 0.54,

    ("Low", "Rest", "Many", "Low"): 0.12,
    ("Low", "Rest", "Many", "Med"): 0.13,
    ("Low", "Rest", "Many", "High"): 0.15,
    ("Low", "Rest", "Some", "Low"): 0.12,
    ("Low", "Rest", "Some", "Med"): 0.16,
    ("Low", "Rest", "Some", "High"): 0.22,
    ("Low", "Rest", "Few", "Low"): 0.12,
    ("Low", "Rest", "Few", "Med"): 0.24,
    ("Low", "Rest", "Few", "High"): 0.42,

    ("High", "Intense", "Many", "Low"): 0.89,
    ("High", "Intense", "Many", "Med"): 0.89,
    ("High", "Intense", "Many", "High"): 0.9,
    ("High", "Intense", "Some", "Low"): 0.89,
    ("High", "Intense", "Some", "Med"): 0.9,
    ("High", "Intense", "Some", "High"): 0.91,
    ("High", "Intense", "Few", "Low"): 0.89,
    ("High", "Intense", "Few", "Med"): 0.91,
    ("High", "Intense", "Few", "High"): 0.93,

    ("High", "Light", "Many", "Low"): 0.57,
    ("High", "Light", "Many", "Med"): 0.59,
    ("High", "Light", "Many", "High"): 0.61,
    ("High", "Light", "Some", "Low"): 0.57,
    ("High", "Light", "Some", "Med"): 0.62,
    ("High", "Light", "Some", "High"): 0.67,
    ("High", "Light", "Few", "Low"): 0.57,
    ("High", "Light", "Few", "Med"): 0.69,
    ("High", "Light", "Few", "High"): 0.78,

    ("High", "Rest", "Many", "Low"): 0.18,
    ("High", "Rest", "Many", "Med"): 0.2,
    ("High", "Rest", "Many", "High"): 0.22,
    ("High", "Rest", "Some", "Low"): 0.18,
    ("High", "Rest", "Some", "Med"): 0.24,
    ("High", "Rest", "Some", "High"): 0.31,
    ("High", "Rest", "Few", "Low"): 0.18,
    ("High", "Rest", "Few", "Med"): 0.34,
    ("High", "Rest", "Few", "High"): 0.54,

}


# ---------------------------------------------------------------------------------------------------------
# DESIGN PARAMETERS the Readiness and StressAfter tables above were derived from (documented in CPTS.md).
# The literal tables above are what the network uses; derive_*() re-computes them from these parameters so
# tests.py can prove that the written explanation and the numbers in the model never drift apart.
# ---------------------------------------------------------------------------------------------------------
import math

# Readiness (0-3 scale): start level by Weakness + study still possible later by Days
#                        + gain of today's Action * urgency multiplier of Days
R_START = {"Low": 2.2, "Med": 1.2, "High": 0.4}
R_LATER = {"Many": 0.9, "Some": 0.5, "Few": 0.0}
R_GAIN = {"Intense": 1.3, "Light": 0.6, "Rest": 0.0}
R_URGENCY = {"Many": 0.6, "Some": 1.0, "Few": 1.4}
R_CENTRES, R_SIGMA = (0.5, 1.5, 2.5), 0.6          # Gaussian kernel -> Low / Med / High

# StressAfter: logistic model  z = -1 + 1*[Stress=High] + fatigue*(1 + 0.5*[Stress=High]) + anxiety
S_BIAS, S_HIGH_BONUS, S_HIGH_FATIGUE_MULT = -1.0, 1.0, 0.5
S_FATIGUE = {"Intense": 1.4, "Light": 0.2, "Rest": -1.0}
S_DAYS_PRESSURE = {"Many": 0.2, "Some": 0.6, "Few": 1.4}
S_UNPREPARED = {"Low": 0.0, "Med": 0.5, "High": 1.0}
S_RELIEF = {"Intense": 0.3, "Light": 0.7, "Rest": 1.2}


def derive_readiness(weakness, action, days):
    score = R_START[weakness] + R_LATER[days] + R_GAIN[action] * R_URGENCY[days]
    k = [math.exp(-(score - c) ** 2 / (2 * R_SIGMA ** 2)) for c in R_CENTRES]
    z = sum(k)
    return tuple(round(x / z, 2) for x in k)


def derive_stress_after_high(stress, action, days, weakness):
    hi = 1.0 if stress == "High" else 0.0
    z = (S_BIAS + S_HIGH_BONUS * hi + S_FATIGUE[action] * (1 + S_HIGH_FATIGUE_MULT * hi)
         + S_DAYS_PRESSURE[days] * S_UNPREPARED[weakness] * S_RELIEF[action])
    return round(1 / (1 + math.exp(-z)), 2)
