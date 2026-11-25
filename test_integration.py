"""
TESTS for the integration layer (KPOPS result -> FHIR Bundle)
=============================================================
Run:  python cli.py test   (runs these together with test_scenarios.py)
"""

import json
import unittest

from inference_layer import assess
from integration_layer import to_fhir_bundle, to_fhir_json

# The infant from test_02: RR 61 (2 points, too high), temp 38.3 (1 point), no BP
INFANT = {"age": 0, "hr": 146, "rr": 61, "spo2": 99, "temp_c": 38.3}


def bundle_for(vitals, case_id="TEST-001"):
    return to_fhir_bundle(assess(vitals, case_id=case_id))


def resources(bundle):
    return [e["resource"] for e in bundle["entry"]]


def vital(bundle, loinc):
    for r in resources(bundle):
        if r["resourceType"] == "Observation" and r["code"]["coding"][0]["code"] == loinc:
            return r


def kpops_obs(bundle):
    return next(r for r in resources(bundle)
                if r["resourceType"] == "Observation" and r["code"]["coding"][0]["code"] == "kpops-total")


class TestBundleStructure(unittest.TestCase):

    def setUp(self):
        self.b = bundle_for(INFANT)

    def test_is_a_collection_bundle(self):
        self.assertEqual(self.b["resourceType"], "Bundle")
        self.assertEqual(self.b["type"], "collection")

    def test_has_patient_5_vitals_and_kpops(self):
        types = [r["resourceType"] for r in resources(self.b)]
        self.assertEqual(types.count("Patient"), 1)
        self.assertEqual(types.count("Observation"), 6)

    def test_patient_has_only_case_id(self):
        patient = resources(self.b)[0]
        self.assertEqual(patient["identifier"][0]["value"], "TEST-001")
        self.assertNotIn("name", patient)        # no personal data

    def test_every_reference_points_to_something_in_the_bundle(self):
        full_urls = {e["fullUrl"] for e in self.b["entry"]}
        text = json.dumps(self.b)
        refs = [part.split('"')[0] for part in text.split('"reference": "')[1:]]
        self.assertTrue(refs)
        for ref in refs:
            self.assertIn(ref, full_urls)

    def test_valid_json_and_reproducible(self):
        a = to_fhir_json(assess(INFANT, case_id="TEST-001"))
        b = to_fhir_json(assess(INFANT, case_id="TEST-001"))
        json.loads(a)
        self.assertEqual(a, b)                   # same input -> same output, same ids


class TestVitalObservations(unittest.TestCase):

    def setUp(self):
        self.b = bundle_for(INFANT)

    def test_loinc_codes_and_units(self):
        expected = {"8867-4": "/min", "9279-1": "/min", "2708-6": "%", "8310-5": "Cel"}
        for code, unit in expected.items():
            with self.subTest(loinc=code):
                self.assertEqual(vital(self.b, code)["valueQuantity"]["code"], unit)

    def test_dangerous_high_rr_is_HH(self):
        rr = vital(self.b, "9279-1")
        self.assertEqual(rr["valueQuantity"]["value"], 61)
        self.assertEqual(rr["interpretation"][0]["coding"][0]["code"], "HH")

    def test_fever_is_H_and_normal_pulse_is_N(self):
        self.assertEqual(vital(self.b, "8310-5")["interpretation"][0]["coding"][0]["code"], "H")
        self.assertEqual(vital(self.b, "8867-4")["interpretation"][0]["coding"][0]["code"], "N")

    def test_low_values_are_L_and_LL(self):
        b = bundle_for({"age": 8, "hr": 75, "spo2": 88})   # pulse 70-79 = 1 low, SpO2 <90 = 2
        self.assertEqual(vital(b, "8867-4")["interpretation"][0]["coding"][0]["code"], "L")
        self.assertEqual(vital(b, "2708-6")["interpretation"][0]["coding"][0]["code"], "LL")

    def test_missing_bp_has_data_absent_reason(self):
        bp = vital(self.b, "8480-6")
        self.assertNotIn("valueQuantity", bp)
        self.assertEqual(bp["dataAbsentReason"]["coding"][0]["code"], "not-performed")


class TestKpopsObservation(unittest.TestCase):

    def test_total_band_and_adjusted(self):
        k = kpops_obs(bundle_for(INFANT))
        self.assertEqual(k["valueInteger"], 3)
        comps = {c["code"]["coding"][0]["code"]: c for c in k["component"]}
        self.assertEqual(comps["priority-band"]["valueString"], "2-4")
        self.assertEqual(comps["vitals-measured"]["valueInteger"], 4)
        self.assertEqual(comps["adjusted-score"]["valueInteger"], 4)

    def test_flags_are_kept_as_notes(self):
        notes = [n["text"] for n in kpops_obs(bundle_for(INFANT))["note"]]
        self.assertTrue(any(n.startswith("VITALS INCOMPLETE") for n in notes))

    def test_derived_from_all_5_vitals(self):
        self.assertEqual(len(kpops_obs(bundle_for(INFANT))["derivedFrom"]), 5)

    def test_complete_vitals_have_no_adjusted_score(self):
        k = kpops_obs(bundle_for({"age": 8, "hr": 90, "rr": 22, "spo2": 98, "sbp": 100, "temp_c": 37}))
        codes = [c["code"]["coding"][0]["code"] for c in k["component"]]
        self.assertNotIn("adjusted-score", codes)


class TestExportForWebPage(unittest.TestCase):
    """python cli.py export -> ui/kpops_data.js (what the web page reads)."""

    @classmethod
    def setUpClass(cls):
        import os, subprocess, sys, tempfile
        if not os.path.exists("ed2022_pediatric_vitals_with_ids.csv"):
            raise unittest.SkipTest("CSV not found")
        cls.out = os.path.join(tempfile.mkdtemp(), "kpops_data.js")
        subprocess.run([sys.executable, "cli.py", "export", "--out", cls.out], check=True,
                       capture_output=True)
        text = open(cls.out, encoding="utf-8").read()
        cls.data = json.loads(text.split("window.KPOPS_DATA = ", 1)[1].rstrip().rstrip(";"))

    def test_all_cases_exported(self):
        self.assertEqual(len(self.data["cases"]), 3427)

    def test_known_case_matches_inference_layer(self):
        case = next(c for c in self.data["cases"] if c[0] == "ED22-PED-00010")
        self.assertEqual(case[3], 3)          # KPOPS total
        self.assertEqual(case[4], 4)          # vitals measured -> shown as 3 / 8
        self.assertEqual(case[5], 4)          # adjusted score

    def test_thresholds_for_every_age_band(self):
        self.assertEqual(len(self.data["thresholds"]), 5)


class TestVisitInfoAndDiagnosis(unittest.TestCase):
    """add_visit_info.py (linking the raw NHAMCS record) and diagnosis_codes.py."""

    def test_format_code(self):
        from diagnosis_codes import format_code
        self.assertEqual(format_code("K297"), "K29.7")
        self.assertEqual(format_code("R21-"), "R21")
        self.assertIsNone(format_code("-9  "))

    def test_label_and_chapter(self):
        from diagnosis_codes import label, chapter
        self.assertEqual(label("J21.9"), "Bronchiolitis")
        self.assertEqual(chapter("K29.7"), "Digestive system")
        self.assertEqual(chapter("H66.9"), "Ear")
        self.assertEqual(label(None), "No diagnosis recorded")

    def test_link_check_catches_a_wrong_row(self):
        import os
        import pandas as pd
        if not os.path.exists("ed2022_pediatric_raw.csv"):
            self.skipTest("raw file not in folder")
        from add_visit_info import check_link
        master = pd.read_csv("ed2022_pediatric_vitals_with_ids.csv")
        records = pd.read_csv("ed2022_pediatric_raw.csv", dtype=str)["RAW_RECORD"]
        self.assertEqual(check_link(master, records), [])           # all rows match
        broken = master.copy()
        broken.loc[5, "PULSE"] = 999                                 # one wrong value
        self.assertTrue(check_link(broken, records))                 # -> refused

    def test_master_has_visit_columns(self):
        import pandas as pd
        from add_visit_info import VISIT_COLUMNS
        cols = pd.read_csv("ed2022_pediatric_vitals_with_ids.csv", nrows=1).columns
        for c in VISIT_COLUMNS:
            self.assertIn(c, cols)

    def test_decoded_values_are_consistent(self):
        import pandas as pd
        d = pd.read_csv("ed2022_pediatric_vitals_with_ids.csv")
        admitted = d["ADMITTED"] == "Yes"
        self.assertEqual(admitted.sum(), 176)
        self.assertTrue(d.loc[~admitted, "HOSPITAL_DAYS"].isna().all())   # not admitted -> no hospital days
        self.assertTrue(set(d["SEX"].dropna()) <= {"Female", "Male"})
        self.assertTrue(d["PAIN_SCALE"].dropna().between(0, 10).all())
        self.assertTrue(d["WAIT_MIN"].dropna().ge(0).all())


class TestWebCalculatorMatchesPython(unittest.TestCase):
    """The page's calculator (ui/kpops_score.js) must give the SAME result as the
    Python inference layer for every child. Needs Node.js (GitHub Actions has it)."""

    def test_all_children_same_result(self):
        import os, re, shutil, subprocess, sys, tempfile
        node = shutil.which("node")
        if not node:
            self.skipTest("Node.js not installed")
        out = os.path.join(tempfile.mkdtemp(), "kpops_data.js")
        subprocess.run([sys.executable, "cli.py", "export", "--out", out], check=True, capture_output=True)
        script = """
        const vm = require("vm"), fs = require("fs");
        const ctx = { window: {} }; ctx.globalThis = ctx.window; vm.createContext(ctx);
        vm.runInContext(fs.readFileSync(process.argv[1], "utf8"), ctx);
        vm.runInContext(fs.readFileSync("ui/kpops_score.js", "utf8"), ctx);
        const D = ctx.window.KPOPS_DATA, K = ctx.window.KPOPS;
        const keys = ["spo2", "hr", "rr", "sbp", "temp_c"];
        const strip = f => f.replace(/\\(.*?\\)/g, "").trim();
        const bad = [];
        for (const c of D.cases) {
          const v = { age: c[1] };
          keys.forEach((k, i) => v[k] = c[6][i][0]);
          const r = K.scoreChild(v, D.rules, D.priority);
          const same = r.total === c[3] && r.measured === c[4] && r.adjusted === c[5] &&
                       JSON.stringify(r.flags.map(strip)) === JSON.stringify(c[7].map(strip));
          if (!same) bad.push(c[0]);
        }
        console.log(JSON.stringify({ checked: D.cases.length, bad: bad.slice(0, 5), nbad: bad.length }));
        """
        res = subprocess.run([node, "-e", script, out], capture_output=True, text=True, check=True)
        result = json.loads(res.stdout)
        self.assertEqual(result["checked"], 3427)
        self.assertEqual(result["nbad"], 0, f"page and Python differ for: {result['bad']}")


if __name__ == "__main__":
    unittest.main(verbosity=2)
