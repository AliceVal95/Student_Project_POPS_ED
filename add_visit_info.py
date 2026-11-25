"""
ENRICHMENT STEP (patient layer)
===============================
Adds visit information from the raw NHAMCS 2022 record to the master file
(see VISIT_COLUMNS below and DATA_DICTIONARY.md). Positions and codes come from
the official CDC files ed22inp.txt / ed22lab.txt and doc22-ed-508.pdf.
NHAMCS missing codes (-9 blank, -8 unknown, -7 not applicable) become empty cells.

Safety: the raw file has no case_id, so rows are linked by ORDER.
Before writing anything, every row is checked: age and all vital signs in the
raw record must equal the master file. If one row does not match, nothing is written.

Run once:  python add_visit_info.py
"""

import sys
import pandas as pd

from diagnosis_codes import format_code

MASTER = "ed2022_pediatric_vitals_with_ids.csv"
RAW = "ed2022_pediatric_raw.csv"
WEEKDAYS = {1: "Sunday", 2: "Monday", 3: "Tuesday", 4: "Wednesday",
            5: "Thursday", 6: "Friday", 7: "Saturday"}

# positions in the 2,382-character NHAMCS record (0-based, end exclusive)
POS = {"month": (0, 2), "weekday": (2, 3), "arrival": (3, 7), "age": (15, 18),
       "temp_f": (47, 51), "pulse": (51, 54), "resp": (54, 57), "sbp": (57, 60),
       "spo2": (63, 66), "diag1": (121, 125)}

# (CDC name, 1-based start, end, new column, decoder) - decoder: dict of codes, "num", "yes" (1=yes) or "icd"
YES_NO = {1: "Yes", 2: "No"}
EXTRA = [
    ("SEX", 25, 25, "SEX", {1: "Female", 2: "Male"}),
    ("ARREMS", 33, 34, "ARRIVED_BY_AMBULANCE", YES_NO),
    ("PAYTYPER", 46, 47, "PAYMENT", {1: "Private insurance", 2: "Medicare", 3: "Medicaid/CHIP",
                                       4: "Workers' compensation", 5: "Self-pay", 6: "No charge", 7: "Other"}),
    ("WAITTIME", 8, 11, "WAIT_MIN", "num"),
    ("LOV", 12, 15, "VISIT_LENGTH_MIN", "num"),
    ("IMMEDR", 67, 68, "ED_TRIAGE", {1: "1 Immediate", 2: "2 Emergent", 3: "3 Urgent", 4: "4 Semi-urgent",
                                     5: "5 Nonurgent", 0: "No triage recorded", 7: "ED does not triage"}),
    ("PAINSCALE", 69, 70, "PAIN_SCALE", "num"),
    ("SEEN72", 71, 72, "SEEN_IN_LAST_72H", YES_NO),
    ("INJURY", 100, 101, "INJURY_VISIT", {0: "No", 1: "Yes"}),
    ("DIAG2", 126, 129, "DIAG2", "icd"),
    ("DIAG3", 130, 133, "DIAG3", "icd"),
    ("ASTHMA", 154, 154, "HAS_ASTHMA", "yes"),
    ("TOTCHRON", 175, 176, "CHRONIC_CONDITIONS", "num"),
    ("TOTDIAG", 223, 224, "TESTS_COUNT", "num"),
    ("ANYIMAGE", 206, 206, "ANY_IMAGING", "yes"),
    ("TOTPROC", 240, 241, "PROCEDURES_COUNT", "num"),
    ("IVFLUIDS", 233, 233, "IV_FLUIDS", "yes"),
    ("NEBUTHER", 235, 235, "NEBULIZER", "yes"),
    ("NUMMED", 457, 458, "MEDS_COUNT", "num"),
    ("ATTPHYS", 478, 478, "SEEN_BY_ED_PHYSICIAN", "yes"),
    ("RNLPN", 481, 481, "SEEN_BY_NURSE", "yes"),
    ("NURSEPR", 482, 482, "SEEN_BY_NURSE_PRACTITIONER", "yes"),
    ("PHYSASST", 483, 483, "SEEN_BY_PHYSICIAN_ASSISTANT", "yes"),
    ("LWBS", 491, 491, "LEFT_WITHOUT_BEING_SEEN", "yes"),
    ("ADMITHOS", 499, 499, "ADMITTED", "yes"),
    ("OBSHOS", 500, 500, "OBSERVATION_THEN_ADMITTED", "yes"),
    ("ADMIT", 503, 504, "ADMITTED_TO", {1: "Critical care unit", 2: "Stepdown unit", 3: "Operating room",
                                        4: "Mental health unit", 5: "Cardiac catheterization lab", 6: "Other bed/unit"}),
    ("LOS", 507, 508, "HOSPITAL_DAYS", "num"),
    ("TRANOTH", 498, 498, "TRANSFERRED_TO_OTHER_HOSPITAL", "yes"),
]
VISIT_COLUMNS = ["VISIT_MONTH", "VISIT_WEEKDAY", "ARRIVAL_HOUR", "DIAG1"] + [e[3] for e in EXTRA]


def decode(records, start, end, how):
    raw = records.str[start - 1:end]
    if how == "icd":
        return raw.map(format_code)
    v = pd.to_numeric(raw, errors="coerce")
    v = v.where(v >= 0)                       # -9, -8, -7 -> empty
    if how == "num":
        return v.astype("Int64")
    if how == "yes":
        return v.map({1: "Yes", 0: "No"})
    return v.map(how)


def field(records, name):
    a, b = POS[name]
    return records.str[a:b]


def number(records, name, scale=1):
    """NHAMCS uses negative codes (-9, -7) for missing. For pulse only, 998 = measured by Doppler."""
    v = pd.to_numeric(field(records, name), errors="coerce")
    v = v.where(v >= 0)
    if name == "pulse":
        v = v.where(v != 998)
    return v / scale


def check_link(master, records):
    """Return a list of problems. Empty list = every row matches."""
    problems = []
    if len(master) != len(records):
        return [f"row count differs: master {len(master)}, raw {len(records)}"]
    checks = {"AGE": number(records, "age"), "TEMP_F": number(records, "temp_f", 10),
              "PULSE": number(records, "pulse"), "RESP": number(records, "resp"),
              "BPSYS": number(records, "sbp"), "SPO2": number(records, "spo2")}
    for col, raw in checks.items():
        same = (raw.round(1) == master[col].round(1)) | (raw.isna() & master[col].isna())
        for i in master.index[~same][:5]:
            problems.append(f"{master.at[i, 'case_id']}: {col} master={master.at[i, col]} raw={raw[i]}")
    return problems


def enrich(master, records):
    out = master.copy()
    out["VISIT_MONTH"] = pd.to_numeric(field(records, "month"), errors="coerce").astype("Int64")
    out["VISIT_WEEKDAY"] = pd.to_numeric(field(records, "weekday"), errors="coerce").map(WEEKDAYS)
    arrival = field(records, "arrival")
    hour = pd.to_numeric(arrival.str[:2], errors="coerce")
    out["ARRIVAL_HOUR"] = hour.where(arrival.str.match(r"^[0-2]\d[0-5]\d$") & hour.between(0, 23)).astype("Int64")
    out["DIAG1"] = field(records, "diag1").map(format_code)
    for _, start, end, col, how in EXTRA:
        out[col] = decode(records, start, end, how)
    return out


def main():
    master = pd.read_csv(MASTER)
    records = pd.read_csv(RAW, dtype=str)["RAW_RECORD"]
    problems = check_link(master, records)
    if problems:
        print("NOT written - rows do not match:")
        print("\n".join(problems))
        return 1
    master = master.drop(columns=[c for c in VISIT_COLUMNS if c in master.columns])
    enrich(master, records).to_csv(MASTER, index=False)
    print(f"All {len(master)} rows matched. Added {len(VISIT_COLUMNS)} visit columns -> {MASTER}")


if __name__ == "__main__":
    sys.exit(main())
