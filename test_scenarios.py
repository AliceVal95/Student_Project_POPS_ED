"""
TEST SCENARIOS for the KPOPS inference layer
============================================
Each test = a made-up patient where we already know the right answer
(worked out by hand from the KPOPS chart). If the code disagrees, the test fails.

Run:  python3 cli.py test      (or: python3 -m unittest test_scenarios -v)
"""

import os
import unittest
import pandas as pd

from inference_layer import assess, assess_case_id


def points_of(result, name):
    return next(i["points"] for i in result["items"] if i["item"] == name)


class TestClinicalScenarios(unittest.TestCase):
    """Typical children arriving at the emergency department."""

    def test_01_healthy_school_child(self):
        # 8 y, all vitals normal -> 0, can join general wait
        r = assess({"age": 8, "hr": 90, "rr": 22, "spo2": 98, "sbp": 100, "temp_c": 37.0})
        self.assertEqual(r["kpops_total"], 0)
        self.assertEqual(r["priority"]["band"], "0-1")
        self.assertEqual(r["flags"], [])

    def test_02_infant_fast_breathing_and_fever(self):
        # 6-month-old: RR 61 (>50 = 2), temp 38.3 (37.6-39 = 1) -> 3
        r = assess({"age": 0, "hr": 146, "rr": 61, "spo2": 99, "temp_c": 38.3})
        self.assertEqual(points_of(r, "Respiratory rate"), 2)
        self.assertEqual(points_of(r, "Temperature"), 1)
        self.assertEqual(r["kpops_total"], 3)
        self.assertEqual(r["priority"]["review_patient"], "Place at front of queue")

    def test_03_toddler_low_oxygen(self):
        # 1 y, SpO2 88 (<90 = 2), rest normal -> 2
        r = assess({"age": 1, "hr": 120, "rr": 30, "spo2": 88, "sbp": 95, "temp_c": 37})
        self.assertEqual(r["kpops_total"], 2)
        self.assertEqual(r["priority"]["band"], "2-4")

    def test_04_preschool_sepsis(self):
        # 4 y: HR 175 (>160 = 2), RR 45 (>40 = 2), SBP 70 (60-89 = 1), temp 40.5 (>40 = 2) -> 7
        r = assess({"age": 4, "hr": 175, "rr": 45, "spo2": 96, "sbp": 70, "temp_c": 40.5})
        self.assertEqual(r["kpops_total"], 7)
        self.assertEqual(r["priority"]["review_patient"], "Within 30 minutes")

    def test_05_critically_ill_infant(self):
        # every vital = 2 -> 10 -> immediate
        r = assess({"age": 0, "hr": 190, "rr": 60, "spo2": 85, "sbp": 45, "temp_c": 34.5})
        self.assertEqual(r["kpops_total"], 10)
        self.assertEqual(r["priority"]["band"], "8+")

    def test_06_normal_vitals_but_nurse_worried(self):
        # 6 y, vitals fine, but responds only to voice (1), resp. distress (1), high concern (2) -> 4
        r = assess({"age": 6, "hr": 95, "rr": 22, "spo2": 97, "sbp": 105, "temp_c": 37,
                    "avpu": "V", "breathing": 1, "instinct": 2, "other": 0})
        self.assertEqual(r["kpops_total"], 4)
        self.assertEqual(r["priority"]["band"], "2-4")

    def test_07_teenager_slow_pulse(self):
        # 15 y, pulse 55 (50-59 = 1 point, low side)
        r = assess({"age": 15, "hr": 55, "rr": 16, "spo2": 98, "sbp": 115, "temp_c": 36.8})
        self.assertEqual(points_of(r, "Pulse"), 1)
        self.assertEqual(r["kpops_total"], 1)


class TestBoundaries(unittest.TestCase):
    """Values exactly on a chart line - where bugs usually hide."""

    def test_spo2(self):
        for spo2, pts in {95: 0, 94: 1, 90: 1, 89: 2}.items():
            with self.subTest(spo2=spo2):
                self.assertEqual(points_of(assess({"age": 8, "spo2": spo2}), "SpO2"), pts)

    def test_temperature_school_child(self):
        for t, pts in {34.9: 2, 35.0: 1, 35.9: 1, 36.0: 0, 37.9: 0, 38.0: 1, 40.0: 1, 40.1: 2}.items():
            with self.subTest(temp=t):
                self.assertEqual(points_of(assess({"age": 8, "temp_c": t}), "Temperature"), pts)

    def test_temperature_infant_has_lower_fever_line(self):
        # 1-12 months: normal only up to 37.5, red above 39
        for t, pts in {37.5: 0, 37.6: 1, 39.0: 1, 39.1: 2}.items():
            with self.subTest(temp=t):
                self.assertEqual(points_of(assess({"age": 0, "temp_c": t}), "Temperature"), pts)

    def test_sbp_125_overlap_uses_safer_choice(self):
        # chart lists 125 as green AND amber for 5-12 y -> we score 1 (safer)
        self.assertEqual(points_of(assess({"age": 8, "sbp": 125}), "Systolic BP"), 1)
        self.assertEqual(points_of(assess({"age": 8, "sbp": 124}), "Systolic BP"), 0)

    def test_age_bands(self):
        expected = {0: "1-12 months", 1: "12-24 months", 2: "2-4 years", 4: "2-4 years",
                    5: "5-12 years", 12: "5-12 years", 13: "13-16 years", 17: "13-16 years"}
        for age, band in expected.items():
            with self.subTest(age=age):
                self.assertEqual(assess({"age": age})["age_band"], band)

    def test_priority_bands(self):
        # total -> band, using SpO2 (2) + pulse (2) etc. is complex, so test priority() directly
        from inference_layer import priority
        for total, band in {0: "0-1", 1: "0-1", 2: "2-4", 4: "2-4", 5: "5-7", 7: "5-7", 8: "8+", 12: "8+"}.items():
            with self.subTest(total=total):
                self.assertEqual(priority(total)["band"], band)


class TestMissingAndBadInput(unittest.TestCase):

    def test_missing_items_still_scored_and_reported(self):
        # chart: "calculate the score even if you are unable to assess a measurement"
        r = assess({"age": 10, "hr": 160})                 # >150 = 2
        self.assertEqual(r["kpops_total"], 2)
        self.assertIn("real score may be HIGHER", r["notes"][0])

    def test_age_notes(self):
        self.assertTrue(any("newborns" in n for n in assess({"age": 0})["notes"]))
        self.assertTrue(any("ends at 16" in n for n in assess({"age": 17})["notes"]))

    def test_bad_input_rejected(self):
        for bad in [{"hr": 100}, {"age": 5, "hr": 1200}, {"age": -1},
                    {"age": 5, "avpu": "X"}, {"age": 5, "instinct": 3}]:
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                assess(bad)


class TestVitalsIncomplete(unittest.TestCase):
    """Our own rule for missing vitals (option 3)."""

    def test_complete_vitals_no_flag(self):
        r = assess({"age": 8, "hr": 90, "rr": 22, "spo2": 98, "sbp": 100, "temp_c": 37})
        self.assertTrue(r["vitals_complete"])
        self.assertIsNone(r["adjusted"])
        self.assertFalse(any("INCOMPLETE" in f for f in r["flags"]))

    def test_four_vitals_adjusted_same_band(self):
        # ED22-PED-00010 pattern: 3 points of max 8 -> 3/8*10 = 3.75 -> 4 -> still 2-4
        r = assess({"age": 0, "hr": 146, "rr": 61, "spo2": 100, "temp_c": 38.28})
        self.assertTrue(r["flags"][0].startswith("VITALS INCOMPLETE (4/5"))
        self.assertEqual(r["kpops_total"], 3)
        self.assertEqual(r["adjusted"]["score"], 4)
        self.assertFalse(any("UNDERESTIMATED" in f for f in r["flags"]))

    def test_three_vitals_adjusted_moves_band_up(self):
        # 8 y: pulse 160 (2), temp 38.5 (1), SpO2 98 (0) -> 3 of 6 -> 5 -> band 5-7 (official 2-4)
        r = assess({"age": 8, "hr": 160, "spo2": 98, "temp_c": 38.5})
        self.assertEqual(r["kpops_total"], 3)
        self.assertEqual(r["adjusted"]["score"], 5)
        self.assertTrue(any("POSSIBLY UNDERESTIMATED" in f for f in r["flags"]))

    def test_adjusted_never_lower_than_official(self):
        r = assess({"age": 5, "hr": 100, "rr": 22, "spo2": 97})
        self.assertGreaterEqual(r["adjusted"]["score"], r["kpops_total"])

    def test_observation_items_not_scaled(self):
        # 3 vitals: 1 of max 6 -> 1.67 -> 2; plus instinct 2 (not scaled) -> 4
        r = assess({"age": 8, "hr": 120, "spo2": 98, "temp_c": 37, "instinct": 2})
        self.assertEqual(r["kpops_total"], 3)
        self.assertEqual(r["adjusted"]["score"], 4)

    def test_fewer_than_three_vitals_take_vitals_first(self):
        # only temperature 40.5 -> official 2, NO adjusted score (would wrongly be 10)
        r = assess({"age": 8, "temp_c": 40.5})
        self.assertIsNone(r["adjusted"])
        self.assertTrue(r["flags"][0].startswith("VITALS INCOMPLETE (1/5"))
        self.assertTrue(any("TAKE VITALS FIRST" in f for f in r["flags"]))

    def test_no_vitals_at_all(self):
        r = assess({"age": 3})
        self.assertEqual(r["vitals_measured"], 0)
        self.assertTrue(any("TAKE VITALS FIRST" in f for f in r["flags"]))


@unittest.skipUnless(os.path.exists("ed2022_pediatric_vitals_with_ids.csv"), "CSV not found")
class TestRealDataset(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.df = pd.read_csv("ed2022_pediatric_vitals_with_ids.csv")

    def test_known_case(self):
        # ED22-PED-00010: age 0, RR 61 (2), temp 38.28 (1), rest normal, no BP -> 3
        r = assess_case_id("ED22-PED-00010", self.df)
        self.assertEqual(r["kpops_total"], 3)

    def test_lowercase_and_unknown_ids(self):
        self.assertIsNotNone(assess_case_id("ed22-ped-00010", self.df))
        self.assertIsNone(assess_case_id("ED22-PED-99999", self.df))

    def test_every_case_runs(self):
        for cid in self.df["case_id"]:
            assess_case_id(cid, self.df)


if __name__ == "__main__":
    unittest.main(verbosity=2)
