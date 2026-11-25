# Paediatric Observation Priority Score – Inference Layer, CLI and Web Page

Student project, Digital Health. Not for clinical use.

Scores children's vital signs with an adapted Paediatric Observation Priority Score chart
(v1 March 2024, based on POPS, Leicester). In the code this score is called KPOPS.

## Files

| File | What it is |
|---|---|
| `inference_layer.py` | The logic: knowledge base (KPOPS thresholds) + tests per vital + total score |
| `cli.py` | Command-line interface to test the layer |
| `test_scenarios.py` | 26 automatic tests with made-up patients |
| `integration_layer.py` | Translates a KPOPS result into a FHIR Bundle (simplified FHIR R4) |
| `test_integration.py` | 22 tests: FHIR output, web export, visit info and diagnoses |
| `ui/index.html` | Web page (user interface): case lookup + overview, KPOPS colours |
| `diagnosis_codes.py` | Names for the most common ICD-10 first diagnoses + ICD-10 chapters |
| `add_visit_info.py` | Adds 33 visit columns (time, triage, waiting time, outcome, tests, diagnoses …) from the raw NHAMCS record (checks every row first) |
| `install_plugin.sh` | Omarchy plugin installer: adds "Paediatric Priority Score" to the app launcher |
| `DATA_DICTIONARY.md` | Everything the raw file contains (~1,100 variables), and which ones we use |
| `ed2022_pediatric_raw.csv` | Raw NHAMCS 2022 records (one 2,382-character line per visit) |
| `ui/kpops_score.js` | Calculator for the page; uses the thresholds exported from the Python knowledge base |
| `ui/kpops_data.js` | Results for the web page, made by `python cli.py export` |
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
python3 cli.py export                         # results -> ui/kpops_data.js for the web page
python3 cli.py test                           # run all 49 tests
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

14. User interface: one web page (ui/index.html), views = case lookup + overview, plain look with KPOPS colours.
    The page only displays; all KPOPS calculating stays in the Python inference layer (export -> ui/kpops_data.js).
    Score shown as total / maximum of what was measured (e.g. 3 / 8 = 4 vitals x 2). Band and colour still come from the total.
15. Visit info: month, weekday, arrival hour and first diagnosis linked from the raw NHAMCS record by row order, only after every row's age and vitals matched (pulse code 998 = Doppler).
    CDC: visit month must not be used for seasonal estimates (warning on the chart).
    Validation on the page: admission rate, waiting time and ED triage compared by KPOPS band.
    Race/ethnicity deliberately not added. Counts are unweighted sample counts, not national totals. Diagnosis names only for the most common codes; others show their ICD-10 chapter.

## Omarchy plugin
```bash
bash install_plugin.sh              # add KPOPS to the launcher
bash install_plugin.sh --uninstall  # remove it
```
Then press Super + Space and type "Priority". The page opens in its own window.

## Web page
Open `ui/index.html` in the browser. After changing the inference layer, run `python cli.py export` again.

16. Web page: full name instead of abbreviation; groups named by meaning ("Review within 30 minutes") instead of score ranges; lists show age, diagnosis, score and review instead of case IDs.
    Look-up by short number ("10") and example buttons, so no case ID is needed. Calculator: type in vital signs, score appears.
    The calculator reads the thresholds exported from the Python knowledge base; a test checks page and Python agree for all 3,427 children.
17. The hospital that adapted the chart is not named anywhere; the source is described as an adapted POPS chart (v1 March 2024).

Decisions 6-11 are interpretations or additions beyond the official chart.
