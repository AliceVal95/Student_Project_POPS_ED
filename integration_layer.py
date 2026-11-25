"""
INTEGRATION LAYER  -  KPOPS result -> FHIR Bundle (simplified FHIR R4)
=====================================================================
Translates the result of the inference layer into FHIR, the international
standard for exchanging health data, so other systems can read it.

One case becomes one FHIR "Bundle" (a package) with:
  - 1 Patient          (only the case_id, no personal data)
  - 5 Observations     (SpO2, pulse, RR, systolic BP, temperature)
                       each with a LOINC code, UCUM unit and an interpretation
                       (N normal, L/H at risk, LL/HH dangerous)
                       missing vital -> no value, but "dataAbsentReason: not-performed"
  - 1 Observation      the KPOPS score (total, band, adjusted score, flags)

Simplified: real FHIR structure and codes, but not checked with the official
FHIR validator. The dataset has no measurement time, so "effectiveDateTime" is
left out. Student project - not for clinical use.
"""

import json
import uuid

from inference_layer import is_missing

# --------------------------------------------------------------------------
# KNOWLEDGE BASE for the translation (codes)
# --------------------------------------------------------------------------
LOINC = "http://loinc.org"
UCUM = "http://unitsofmeasure.org"
CATEGORY_SYSTEM = "http://terminology.hl7.org/CodeSystem/observation-category"
INTERPRETATION_SYSTEM = "http://terminology.hl7.org/CodeSystem/v3-ObservationInterpretation"
ABSENT_SYSTEM = "http://terminology.hl7.org/CodeSystem/data-absent-reason"
KPOPS_SYSTEM = "urn:student-project:kpops"          # own codes: KPOPS has no LOINC code
CASE_ID_SYSTEM = "urn:student-project:ed2022-case-id"
NAMESPACE = uuid.UUID("6f1c2b8e-3d4a-4e5f-9a7b-1c2d3e4f5a6b")

# item name (from inference layer) -> LOINC code, display, UCUM unit
VITAL_CODES = {
    "SpO2":             ("2708-6", "Oxygen saturation in Arterial blood", "%"),
    "Pulse":            ("8867-4", "Heart rate", "/min"),
    "Respiratory rate": ("9279-1", "Respiratory rate", "/min"),
    "Systolic BP":      ("8480-6", "Systolic blood pressure", "mm[Hg]"),
    "Temperature":      ("8310-5", "Body temperature", "Cel"),
}

INTERPRETATION = {          # (points, direction) -> FHIR interpretation code
    (0, ""): ("N", "Normal"),
    (1, "low"): ("L", "Low"), (1, "high"): ("H", "High"),
    (2, "low"): ("LL", "Critical low"), (2, "high"): ("HH", "Critical high"),
}


# --------------------------------------------------------------------------
# helpers
# --------------------------------------------------------------------------
def stable_id(case_id, name):
    """Same case + same item -> always the same id (reproducible output)."""
    return str(uuid.uuid5(NAMESPACE, f"{case_id}/{name}"))


def coding(system, code, display):
    return {"coding": [{"system": system, "code": code, "display": display}]}


def interpretation(item):
    if item["points"] is None:
        return None
    direction = item.get("direction", "")
    if item["item"] == "SpO2":
        direction = "low" if item["points"] else ""     # SpO2 is only ever too low
    code, display = INTERPRETATION[(item["points"], direction if item["points"] else "")]
    return [coding(INTERPRETATION_SYSTEM, code, display)]


# --------------------------------------------------------------------------
# builders - one per FHIR resource
# --------------------------------------------------------------------------
def build_patient(result):
    return {
        "resourceType": "Patient",
        "id": stable_id(result["case_id"], "patient"),
        "identifier": [{"system": CASE_ID_SYSTEM, "value": result["case_id"]}],
    }


def build_vital_observation(item, result, patient_ref):
    code, display, unit = VITAL_CODES[item["item"]]
    obs = {
        "resourceType": "Observation",
        "id": stable_id(result["case_id"], item["item"]),
        "status": "final",
        "category": [coding(CATEGORY_SYSTEM, "vital-signs", "Vital Signs")],
        "code": coding(LOINC, code, display),
        "subject": {"reference": patient_ref},
    }
    if is_missing(item["value"]):
        obs["dataAbsentReason"] = coding(ABSENT_SYSTEM, "not-performed", "Not Performed")
    else:
        obs["valueQuantity"] = {"value": float(item["value"]), "unit": item["unit"],
                                "system": UCUM, "code": unit}
        obs["interpretation"] = interpretation(item)
        obs["note"] = [{"text": f"KPOPS points: {item['points']} ({item['status']}). "
                                f"Threshold: {item['threshold']}"}]
    return obs


def build_kpops_observation(result, patient_ref, vital_refs):
    p = result["priority"]
    components = [
        {"code": coding(LOINC, "30525-0", "Age"),
         "valueQuantity": {"value": result["age"], "unit": "a", "system": UCUM, "code": "a"}},
        {"code": coding(KPOPS_SYSTEM, "age-band", "KPOPS age band"),
         "valueString": result["age_band"]},
        {"code": coding(KPOPS_SYSTEM, "priority-band", "KPOPS priority band"),
         "valueString": p["band"]},
        {"code": coding(KPOPS_SYSTEM, "review-patient", "How soon patient to be reviewed"),
         "valueString": p["review_patient"]},
        {"code": coding(KPOPS_SYSTEM, "vitals-measured", "Vitals measured (of 5)"),
         "valueInteger": result["vitals_measured"]},
    ]
    if result["adjusted"]:
        components.append({"code": coding(KPOPS_SYSTEM, "adjusted-score",
                                          "Adjusted (proportional) score - not official KPOPS"),
                           "valueInteger": result["adjusted"]["score"]})
    return {
        "resourceType": "Observation",
        "id": stable_id(result["case_id"], "kpops"),
        "status": "final",
        "category": [coding(CATEGORY_SYSTEM, "survey", "Survey")],
        "code": coding(KPOPS_SYSTEM, "kpops-total",
                       "Paediatric Observation Priority Score (adapted chart) total"),
        "subject": {"reference": patient_ref},
        "valueInteger": result["kpops_total"],
        "derivedFrom": [{"reference": r} for r in vital_refs],
        "component": components,
        "note": [{"text": t} for t in result["flags"] + result["notes"]],
    }


# --------------------------------------------------------------------------
# MAIN FUNCTION: inference result -> FHIR Bundle
# --------------------------------------------------------------------------
def to_fhir_bundle(result):
    patient = build_patient(result)
    patient_ref = f"urn:uuid:{patient['id']}"

    vitals = [build_vital_observation(i, result, patient_ref)
              for i in result["items"] if i["item"] in VITAL_CODES]
    vital_refs = [f"urn:uuid:{o['id']}" for o in vitals]
    kpops = build_kpops_observation(result, patient_ref, vital_refs)

    resources = [patient] + vitals + [kpops]
    return {
        "resourceType": "Bundle",
        "id": stable_id(result["case_id"], "bundle"),
        "type": "collection",
        "entry": [{"fullUrl": f"urn:uuid:{r['id']}", "resource": r} for r in resources],
    }


def to_fhir_json(result):
    return json.dumps(to_fhir_bundle(result), indent=2, ensure_ascii=False)
