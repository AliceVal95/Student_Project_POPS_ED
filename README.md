# KPOPS Inference Layer + CLI

Student project, Digital Health. Not for clinical use.

Scores children's vital signs with the Kiwoko Paediatric Observation Priority Score
(KPOPS, Kiwoko Hospital, v1 March 2024, based on POPS Leicester).

## Files

| File | What it is |
|---|---|
| `inference_layer.py` | The logic: knowledge base (KPOPS thresholds) + tests per vital + total score |
| `cli.py` | Command-line interface to test the layer |
| `test_scenarios.py` | 26 automatic tests with made-up patients |
| `integration_layer.py` | Translates a KPOPS result into a FHIR Bundle (simplified FHIR R4) |
| `test_integration.py` | 14 tests for the FHIR output |
| `ed2022_pediatric_vitals_with_ids.csv` | Master data file (3,427 cases, with `case_id` + `case_uuid`) |
| `kpops_results.csv` | KPOPS results for all cases |
| `Original_KPOPS_Chart.png` | Photo of the original KPOPS chart (source of all thresholds) |

## Setup

```bash
pip3 install pandas
```
All files must be in the same folder. Open that folder in VS Code, then open the terminal.

## Commands

```bash
python3 cli.py case ED22-PED-00010            # one case
python3 cli.py case ED22-PED-00010 --json     # same, as JSON
python3 cli.py manual --age 4 --hr 175 --rr 45 --sbp 70 --temp 40.5
python3 cli.py manual --age 6 --hr 95 --avpu V --breathing 1 --instinct 2
python3 cli.py interactive                    # several case_ids in a row
python3 cli.py all                            # all cases -> kpops_results.csv
python3 cli.py fhir ED22-PED-00010            # one case as FHIR JSON
python3 cli.py fhir ED22-PED-00010 --out case.json   # save it as a file
python3 cli.py test                           # run all 40 tests
```

## Max score
Full chart: 9 items x 2 = 18. Dataset (vitals only): 5 items x 2 = 10.

## Design decisions
1. IDs: `case_id` (ED22-PED-00001, readable) + `case_uuid` (globally unique). One row = one case.
2. 107 duplicate rows kept and flagged, not deleted.
3. Data source: probably US emergency department data 2022 (NHAMCS) - to be confirmed.
4. KPOPS chosen instead of PEWS: built for the emergency department, more complete data, matches project.
5. Vitals-only: 5 of 9 items in the data (SpO2, pulse, RR, systolic BP, temperature).
6. 5-12 years, systolic BP 125 (listed as green AND amber) -> 1 point (safer option).
7. Age 0 -> 1-12 months band (newborns <1 month not covered by chart).
8. Age 17 -> 13-16 band (chart ends at 16).
9. Missing items count as 0 in the official score (as the chart instructs).
10. Own rule: missing vitals -> flag `VITALS INCOMPLETE`.
    3-4 vitals measured -> extra adjusted (proportional) score, rounded up;
    flag `POSSIBLY UNDERESTIMATED` if it reaches a higher band.
    0-2 vitals -> `TAKE VITALS FIRST`, no adjusted score.
11. Any item with 2 points gets a RED item note ("if worried, ask a clinician").
12. Impossible input (no age, HR 1200, AVPU "X") is rejected with an error.

13. Integration layer: simplified FHIR R4 Bundle (Patient + 5 vital Observations with LOINC codes + 1 KPOPS Observation).
    Missing vital -> dataAbsentReason "not-performed". KPOPS has no LOINC code -> own codes. No measurement time in the data -> no effectiveDateTime. Not checked with the official FHIR validator.

Decisions 6-11 are interpretations or additions beyond the official chart.
