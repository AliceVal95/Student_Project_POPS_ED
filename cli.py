"""
CLI for the KPOPS inference layer
=================================
  python3 cli.py case ED22-PED-00010            check one case from the CSV
  python3 cli.py case ED22-PED-00010 --json     same, as JSON
  python3 cli.py manual --age 4 --hr 175 --rr 45 --sbp 70 --temp 40.5
  python3 cli.py manual --age 6 --hr 95 --avpu V --instinct 2     (with observations)
  python3 cli.py interactive                    type case_ids one after another
  python3 cli.py all                            all cases -> kpops_results.csv
  python3 cli.py fhir ED22-PED-00010            one case as FHIR Bundle (integration layer)
  python3 cli.py fhir ED22-PED-00010 --out case.json   save it as a file
  python3 cli.py export                         all results -> ui/kpops_data.js (for the web page)
  python3 cli.py test                           run the test scenarios
"""

import argparse
import json
import os
import sys
from datetime import date
import unittest
import pandas as pd

from inference_layer import assess, assess_case_id, is_missing
from integration_layer import to_fhir_json

DATA_FILE = "ed2022_pediatric_vitals_with_ids.csv"


def print_report(r):
    line = "=" * 104
    print(line)
    print(f" CASE {r['case_id']}   |   age {r['age']}  ->  KPOPS band {r['age_band']}")
    print(line)
    print(f" {'ITEM':<18}{'VALUE':<13}{'THRESHOLD':<60}{'PTS':<5}STATUS")
    print("-" * 104)
    for i in r["items"]:
        val = "-" if is_missing(i["value"]) else (f'{i["value"]:g} {i["unit"]}'
                                                  if isinstance(i["value"], (int, float)) else str(i["value"]))
        pts = "-" if i["points"] is None else str(i["points"])
        print(f" {i['item']:<18}{val:<13}{i['threshold'][:59]:<60}{pts:<5}{i['status']}")
    print("-" * 104)
    p = r["priority"]
    print(f" KPOPS TOTAL = {r['kpops_total']}   (band {p['band']})")
    print(f"   Inform clinician : {p['inform_clinician']}")
    print(f"   Review patient   : {p['review_patient']}")
    print(f"   Repeat vitals    : {p['repeat_vitals']}")
    a = r["adjusted"]
    if a:
        print(f" ADJUSTED SCORE   = {a['score']}   (band {a['priority']['band']}, "
              f"review: {a['priority']['review_patient']})  <- proportional, not official KPOPS")
    print(" FLAGS:")
    for f in r["flags"] or ["none"]:
        print("   ! " + f)
    print(" NOTES:")
    for n in r["notes"]:
        print("   - " + n)
    print(line)


def output(r, as_json):
    print(json.dumps(r, indent=2, default=str)) if as_json else print_report(r)


def load():
    return pd.read_csv(DATA_FILE)


def cmd_case(args):
    r = assess_case_id(args.case_id, load())
    if r is None:
        print(f"case_id '{args.case_id}' not found"); return 1
    output(r, args.json)


def cmd_manual(args):
    v = {"age": args.age, "hr": args.hr, "rr": args.rr, "spo2": args.spo2,
         "sbp": args.sbp, "temp_c": args.temp, "avpu": args.avpu,
         "breathing": args.breathing, "instinct": args.instinct, "other": args.other}
    try:
        output(assess(v), args.json)
    except ValueError as e:
        print("Input error:", e); return 1


def cmd_interactive(args):
    df = load()
    while True:
        cid = input("case_id (q = quit): ").strip()
        if cid.lower() == "q":
            break
        r = assess_case_id(cid, df)
        print_report(r) if r else print("not found")


def cmd_all(args):
    df, rows = load(), []
    for cid in df["case_id"]:
        r = assess_case_id(cid, df)
        flat = {"case_id": r["case_id"], "age": r["age"], "age_band": r["age_band"]}
        for i in r["items"][:5]:                       # the 5 vitals in the dataset
            k = i["item"].lower().replace(" ", "_")
            flat.update({f"{k}_value": i["value"], f"{k}_threshold": i["threshold"],
                         f"{k}_points": i["points"], f"{k}_status": i["status"]})
        flat.update(kpops_total=r["kpops_total"], priority_band=r["priority"]["band"],
                    review_patient=r["priority"]["review_patient"],
                    vitals_measured=r["vitals_measured"],
                    vitals_status="COMPLETE" if r["vitals_complete"] else "VITALS INCOMPLETE",
                    adjusted_score=r["adjusted"]["score"] if r["adjusted"] else None,
                    adjusted_band=r["adjusted"]["priority"]["band"] if r["adjusted"] else None,
                    flags="; ".join(r["flags"]))
        rows.append(flat)
    out = pd.DataFrame(rows)
    out.to_csv(args.out, index=False)
    print(f"Saved {len(out)} cases -> {args.out}\n")
    bands = ["0-1", "2-4", "5-7", "8+"]
    print("Official KPOPS bands:")
    print(out["priority_band"].value_counts().reindex(bands, fill_value=0).to_string())
    print("\nVitals status:")
    print(out["vitals_status"].value_counts().to_string())
    print(f"  of which TAKE VITALS FIRST (<3 vitals): {(out['vitals_measured'] < 3).sum()}")
    print(f"  of which POSSIBLY UNDERESTIMATED:       {out['flags'].str.contains('UNDERESTIMATED').sum()}")


def cmd_fhir(args):
    r = assess_case_id(args.case_id, load())
    if r is None:
        print(f"case_id '{args.case_id}' not found"); return 1
    text = to_fhir_json(r)
    if args.out:
        with open(args.out, "w", encoding="utf-8") as f:
            f.write(text)
        print(f"Saved FHIR Bundle for {r['case_id']} -> {args.out}")
    else:
        print(text)


def cmd_export(args):
    """Write all results for the web page (ui/index.html). The page only displays,
    all KPOPS calculating stays in the inference layer."""
    from inference_layer import AGE_BANDS, PRIORITY_BANDS, score_band_vital, score_spo2
    df = load()
    thresholds = {}
    for band in AGE_BANDS:
        thresholds[band] = {"SpO2": score_spo2(None)["threshold"]}
        for key in ("hr", "rr", "sbp", "temp_c"):
            i = score_band_vital(key, None, band)
            thresholds[band][i["item"]] = i["threshold"]
    from inference_layer import assess, row_to_vitals
    from diagnosis_codes import label, chapter

    def opt(row, col, kind=str):
        v = row.get(col)
        return None if v is None or is_missing(v) else kind(v)

    from add_visit_info import EXTRA

    def visit_details(row):
        out = {}
        for _, _, _, col, how in EXTRA:
            v = opt(row, col)
            if v is None:
                continue
            if how in ("icd",):
                out[col] = f"{v} – {label(v)}" if not label(v).startswith(v) else f"{v} ({chapter(v)})"
            elif how == "num":
                out[col] = int(float(v))
            else:
                out[col] = v
        return out

    cases = []
    for _, row in df.iterrows():
        r = assess(row_to_vitals(row), case_id=row["case_id"])
        vitals = [[None if is_missing(i["value"]) else round(float(i["value"]), 2), i["points"]]
                  for i in r["items"][:5]]
        diag = opt(row, "DIAG1")
        cases.append([r["case_id"], r["age"], r["age_band"], r["kpops_total"],
                      r["vitals_measured"], r["adjusted"]["score"] if r["adjusted"] else None,
                      vitals, r["flags"],
                      opt(row, "VISIT_MONTH", int), opt(row, "VISIT_WEEKDAY"),
                      opt(row, "ARRIVAL_HOUR", int), diag, label(diag), chapter(diag), visit_details(row)])
    from inference_layer import (SPO2_RED, SPO2_GREEN, AVPU_POINTS, VALID_RANGES,
                                 MIN_VITALS_FOR_ADJUSTED, VITALS_IN_DATA)
    rules = {   # the knowledge base, so the page's calculator uses the SAME thresholds
        "age_bands": {b: {k: list(v) for k, v in t.items()} for b, t in AGE_BANDS.items()},
        "spo2_red": SPO2_RED, "spo2_green": SPO2_GREEN, "avpu": AVPU_POINTS,
        "valid": {k: list(v) for k, v in VALID_RANGES.items()},
        "min_vitals_for_adjusted": MIN_VITALS_FOR_ADJUSTED, "vitals_in_data": VITALS_IN_DATA,
    }
    data = {
        "rules": rules,
        "generated": date.today().isoformat(),
        "source": DATA_FILE,
        "vitals": ["SpO2", "Pulse", "Respiratory rate", "Systolic BP", "Temperature"],
        "units": ["%", "bpm", "/min", "mmHg", "°C"],
        "thresholds": thresholds,
        "priority": [{"min": m, "band": b, "inform": i, "review": rv, "repeat": rp}
                     for m, b, i, rv, rp in PRIORITY_BANDS],
        "cases": cases,
    }
    os.makedirs(os.path.dirname(args.out) or ".", exist_ok=True)
    with open(args.out, "w", encoding="utf-8") as f:
        f.write("// Generated by: python cli.py export - do not edit by hand\n")
        f.write("window.KPOPS_DATA = " + json.dumps(data, ensure_ascii=False, separators=(",", ":")) + ";\n")
    print(f"Exported {len(cases)} cases -> {args.out}")


def cmd_test(args):
    suite = unittest.defaultTestLoader.loadTestsFromNames(["test_scenarios", "test_integration"])
    return 0 if unittest.TextTestRunner(verbosity=2).run(suite).wasSuccessful() else 1


def main():
    p = argparse.ArgumentParser(description="KPOPS inference layer - test CLI")
    sub = p.add_subparsers(dest="command", required=True)

    s = sub.add_parser("case", help="check one case_id from the CSV")
    s.add_argument("case_id"); s.add_argument("--json", action="store_true")
    s.set_defaults(func=cmd_case)

    s = sub.add_parser("manual", help="enter your own patient")
    s.add_argument("--age", type=float, required=True)
    s.add_argument("--hr", type=float); s.add_argument("--rr", type=float)
    s.add_argument("--spo2", type=float); s.add_argument("--sbp", type=float)
    s.add_argument("--temp", type=float, help="°C")
    s.add_argument("--avpu", choices=list("AVPUavpu"))
    s.add_argument("--breathing", type=int, choices=[0, 1, 2])
    s.add_argument("--instinct", type=int, choices=[0, 1, 2], help="health care worker instinct")
    s.add_argument("--other", type=int, choices=[0, 1, 2], help="medical history / risk")
    s.add_argument("--json", action="store_true")
    s.set_defaults(func=cmd_manual)

    sub.add_parser("interactive", help="enter case_ids in a loop").set_defaults(func=cmd_interactive)

    s = sub.add_parser("all", help="check all cases")
    s.add_argument("--out", default="kpops_results.csv")
    s.set_defaults(func=cmd_all)

    s = sub.add_parser("fhir", help="one case as FHIR Bundle (integration layer)")
    s.add_argument("case_id"); s.add_argument("--out", help="save to this file")
    s.set_defaults(func=cmd_fhir)

    s = sub.add_parser("export", help="all results for the web page")
    s.add_argument("--out", default=os.path.join("ui", "kpops_data.js"))
    s.set_defaults(func=cmd_export)

    sub.add_parser("test", help="run test scenarios").set_defaults(func=cmd_test)

    args = p.parse_args()
    sys.exit(args.func(args) or 0)


if __name__ == "__main__":
    main()
