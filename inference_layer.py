"""
INFERENCE LAYER  -  Paediatric Observation Priority Score (adapted chart, "KPOPS" in the code)
=======================================================================
Source: adapted POPS chart, v1 March 2024 (based on POPS, Leicester).

Only logic lives here: no reading files, no printing.
Input : dict  {"age", "hr", "rr", "spo2", "sbp", "temp_c",
               optional: "avpu" (A/V/P/U), "breathing", "instinct", "other" (points 0-2)}
Output: dict  with value, threshold, points and status per item, total score,
              priority band (inform / review / repeat vitals), flags and notes.

KPOPS has 9 items. The dataset only contains 5 of them (the vitals).
Breathing, AVPU, health-care-worker instinct and "other" are scored 0 when not
given -> the real score can be HIGHER. Student project - not for clinical use.
"""

import math

# --------------------------------------------------------------------------
# KNOWLEDGE BASE  (typed from the KPOPS chart - change values only here)
# --------------------------------------------------------------------------
# Per vital: (red_low, green_low, green_high, red_high)
#   value <  red_low                 -> 2 points (too low)
#   red_low   <= value < green_low   -> 1 point
#   green_low <= value <= green_high -> 0 points (normal)
#   green_high < value <= red_high   -> 1 point
#   value >  red_high                -> 2 points (too high)
AGE_BANDS = {
    "1-12 months": {"hr": (90, 110, 160, 180), "rr": (25, 30, 40, 50),
                    "sbp": (50, 70, 100, 110), "temp_c": (35, 36, 37.5, 39)},
    "12-24 months": {"hr": (90, 100, 150, 170), "rr": (20, 25, 35, 50),
                     "sbp": (55, 85, 105, 120), "temp_c": (35, 36, 37.9, 40)},
    "2-4 years": {"hr": (80, 95, 140, 160), "rr": (20, 25, 30, 40),
                  "sbp": (60, 90, 115, 125), "temp_c": (35, 36, 37.9, 40)},
    # SBP: chart says green 95-125 AND amber 125-135 (125 in both).
    # Safer choice: 125 scores 1 point -> green_high = 124.
    "5-12 years": {"hr": (70, 80, 110, 150), "rr": (15, 20, 25, 40),
                   "sbp": (70, 95, 124, 135), "temp_c": (35, 36, 37.9, 40)},
    "13-16 years": {"hr": (50, 60, 100, 110), "rr": (12, 15, 20, 25),
                    "sbp": (80, 100, 130, 145), "temp_c": (35, 36, 37.9, 40)},
}
SPO2_RED, SPO2_GREEN = 90, 94          # <90: 2 | 90-94: 1 | >94: 0
AVPU_POINTS = {"A": 0, "V": 1, "P": 2, "U": 2}

# Total score -> what to do (bottom table of the chart)
PRIORITY_BANDS = [   # (min score, band, inform clinician, review patient, repeat vitals)
    (8, "8+",  "Inform immediately (interrupt consultation)", "Immediate (within 5 minutes)",
               "Every 15 minutes / continuous monitoring"),
    (5, "5-7", "Inform immediately", "Within 30 minutes", "Every 30 minutes"),
    (2, "2-4", "At next available opportunity", "Place at front of queue", "Within 1 hour"),
    (0, "0-1", "Only if concerned about patient", "Can join general wait", "Within 2 hours"),
]

# Missing vitals (our own addition, NOT part of the chart)
VITALS_IN_DATA = 5                     # SpO2, pulse, RR, systolic BP, temperature
MIN_VITALS_FOR_ADJUSTED = 3            # fewer than 3 -> no adjusted score, "take vitals first"

VALID_RANGES = {"age": (0, 18), "hr": (0, 300), "rr": (0, 150),
                "spo2": (0, 100), "sbp": (0, 300), "temp_c": (25, 45)}

NAMES = {"hr": ("Pulse", "bpm"), "rr": ("Respiratory rate", "/min"),
         "sbp": ("Systolic BP", "mmHg"), "temp_c": ("Temperature", "°C")}


# --------------------------------------------------------------------------
# helpers
# --------------------------------------------------------------------------
def is_missing(x):
    return x is None or (isinstance(x, float) and math.isnan(x))


def validate(v):
    if is_missing(v.get("age")):
        raise ValueError("age is required")
    for key, (lo, hi) in VALID_RANGES.items():
        x = v.get(key)
        if not is_missing(x) and not lo <= x <= hi:
            raise ValueError(f"{key}={x} is outside plausible range {lo}-{hi}")
    if v.get("avpu") is not None and str(v["avpu"]).upper() not in AVPU_POINTS:
        raise ValueError("avpu must be A, V, P or U")
    for key in ("breathing", "instinct", "other"):
        if v.get(key) is not None and v[key] not in (0, 1, 2):
            raise ValueError(f"{key} must be 0, 1 or 2")


def age_band(age):
    if age < 1:   return "1-12 months"
    if age < 2:   return "12-24 months"
    if age < 5:   return "2-4 years"
    if age <= 12: return "5-12 years"
    return "13-16 years"


def status(points):
    return {None: "NOT MEASURED", 0: "NORMAL", 1: "AT RISK", 2: "DANGEROUS"}[points]


def item(name, value, unit, threshold, points):
    return {"item": name, "value": value, "unit": unit, "threshold": threshold,
            "points": points, "status": status(points)}


# --------------------------------------------------------------------------
# TESTS - one per item
# --------------------------------------------------------------------------
def score_band_vital(key, value, band):
    red_lo, g_lo, g_hi, red_hi = AGE_BANDS[band][key]
    name, unit = NAMES[key]
    thr = f"0: {g_lo}-{g_hi} | 1: {red_lo}-<{g_lo} or >{g_hi}-{red_hi} | 2: <{red_lo} or >{red_hi}"
    if is_missing(value):
        return item(name, value, unit, thr, None)
    if value < red_lo or value > red_hi:
        pts = 2
    elif value < g_lo or value > g_hi:
        pts = 1
    else:
        pts = 0
    r = item(name, value, unit, thr, pts)
    r["direction"] = "low" if value < g_lo else "high" if value > g_hi else ""
    return r


def score_spo2(spo2):
    thr = f"0: >{SPO2_GREEN} | 1: {SPO2_RED}-{SPO2_GREEN} | 2: <{SPO2_RED}"
    if is_missing(spo2):
        return item("SpO2", spo2, "%", thr, None)
    pts = 2 if spo2 < SPO2_RED else 1 if spo2 <= SPO2_GREEN else 0
    return item("SpO2", spo2, "%", thr, pts)


def score_observation(name, points, threshold, shown_value=None):
    """Breathing / AVPU / instinct / other: not in dataset, but can be typed in manually."""
    if points is None:
        return item(name, None, "", threshold, None)
    return item(name, shown_value if shown_value is not None else points, "", threshold, points)


def priority(total):
    for min_score, band, inform, review, repeat in PRIORITY_BANDS:
        if total >= min_score:
            return {"band": band, "inform_clinician": inform,
                    "review_patient": review, "repeat_vitals": repeat}


# --------------------------------------------------------------------------
# INFERENCE - run all tests, combine
# --------------------------------------------------------------------------
def assess(v, case_id="MANUAL"):
    validate(v)
    age = int(v["age"])
    band = age_band(age)

    avpu = v.get("avpu")
    avpu_pts = AVPU_POINTS[str(avpu).upper()] if avpu is not None else None

    items = [
        score_spo2(v.get("spo2")),
        score_band_vital("hr", v.get("hr"), band),
        score_band_vital("rr", v.get("rr"), band),
        score_band_vital("sbp", v.get("sbp"), band),
        score_band_vital("temp_c", v.get("temp_c"), band),
        score_observation("Breathing", v.get("breathing"),
                          "0: no distress | 1: grunt/wheeze or mild-moderate recession | 2: stridor or severe recession"),
        score_observation("AVPU", avpu_pts, "0: Alert | 1: Voice | 2: Pain / Unresponsive",
                          str(avpu).upper() if avpu is not None else None),
        score_observation("HCW instinct", v.get("instinct"), "0: well | 1: low concern | 2: high concern"),
        score_observation("Other", v.get("other"),
                          "0: no issues | 1: significant PMH | 2: malnourished/HIV/preterm, trauma/burns/seizures"),
    ]

    total = sum(i["points"] for i in items if i["points"] is not None)
    not_measured = [i["item"] for i in items if i["points"] is None]

    notes = []
    if not_measured:
        notes.append("Not assessed (scored 0, as the chart instructs): "
                     + ", ".join(not_measured) + " -> real score may be HIGHER")
    if age == 0:
        notes.append("Age 0: chart starts at 1 month; newborns (<1 month) are not covered")
    if age > 16:
        notes.append(f"Age {age}: chart ends at 16 years; 13-16 band used")
    red_items = [i["item"] for i in items if i["points"] == 2]
    if red_items:
        notes.append("RED item(s): " + ", ".join(red_items)
                     + " -> chart: if worried, ask a clinician even if the score is low")

    flags = [f'{i["item"]}: {i["status"]} ({i["value"]} {i["unit"]})'.replace(" )", ")")
             for i in items if i["points"] in (1, 2)]

    # ---- missing vitals: flag + proportional (adjusted) score ----
    vitals = items[:VITALS_IN_DATA]
    measured = [i for i in vitals if i["points"] is not None]
    missing_vitals = [i["item"] for i in vitals if i["points"] is None]
    adjusted = None
    if missing_vitals:
        flags.insert(0, f"VITALS INCOMPLETE ({len(measured)}/{VITALS_IN_DATA} measured, "
                        f"missing: {', '.join(missing_vitals)})")
        if len(measured) >= MIN_VITALS_FOR_ADJUSTED:
            vital_pts = sum(i["points"] for i in measured)
            scaled = math.ceil(round(vital_pts / (2 * len(measured)) * 2 * VITALS_IN_DATA, 6))
            adj_total = total - vital_pts + scaled           # observation items stay as they are
            adjusted = {"score": adj_total, "priority": priority(adj_total),
                        "higher_than_official": adj_total > total}
            if priority(adj_total)["band"] != priority(total)["band"]:
                flags.insert(1, f"POSSIBLY UNDERESTIMATED: adjusted score {adj_total} "
                                f"-> band {priority(adj_total)['band']}")
        else:
            flags.insert(1, "TAKE VITALS FIRST: too few vitals for a reliable score")

    return {
        "case_id": case_id, "age": age, "age_band": band, "items": items,
        "kpops_total": total, "priority": priority(total),
        "vitals_measured": len(measured), "vitals_complete": not missing_vitals,
        "adjusted": adjusted,
        "flags": flags, "notes": notes,
    }


# --------------------------------------------------------------------------
# DATA ADAPTER - one CSV row -> vitals dict
# --------------------------------------------------------------------------
def row_to_vitals(row):
    return {"age": row["AGE"], "hr": row["PULSE"], "rr": row["RESP"],
            "spo2": row["SPO2"], "sbp": row["BPSYS"], "temp_c": row["TEMP_C"]}


def assess_case_id(case_id, df):
    match = df[df["case_id"] == case_id.strip().upper()]
    if match.empty:
        return None
    return assess(row_to_vitals(match.iloc[0]), case_id=match.iloc[0]["case_id"])
