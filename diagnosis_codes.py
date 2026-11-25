"""
KNOWLEDGE BASE: ICD-10 diagnosis codes -> readable names
========================================================
NHAMCS stores the first diagnosis as 4 characters without the dot,
e.g. "K297" = K29.7, "R21-" = R21 (3-character code).

Only the most common codes in this dataset have a name here.
Every other code still gets its ICD-10 chapter (e.g. "Respiratory system").
"""

NAMES = {
    "J06.9": "Acute upper respiratory infection",
    "R50.9": "Fever",
    "B34.9": "Viral infection, unspecified",
    "U07.1": "COVID-19",
    "R05.9": "Cough",
    "H66.9": "Otitis media (middle ear infection)",
    "S09.9": "Head injury, unspecified",
    "R11.1": "Vomiting",
    "Z53.2": "Treatment not carried out (patient's decision)",
    "M25.5": "Joint pain",
    "R11.2": "Nausea with vomiting",
    "R10.9": "Abdominal pain, unspecified",
    "J05.0": "Croup",
    "J02.9": "Acute pharyngitis (sore throat)",
    "S01.8": "Open wound of head",
    "J45.9": "Asthma",
    "K52.9": "Gastroenteritis, non-infective",
    "R10.3": "Lower abdominal pain",
    "J10.1": "Influenza (virus identified)",
    "R21": "Rash",
    "R55": "Fainting (syncope)",
    "K59.0": "Constipation",
    "R45.8": "Other emotional state symptoms",
    "J11.1": "Influenza (virus not identified)",
    "R51.9": "Headache",
    "J21.9": "Bronchiolitis",
    "S93.4": "Ankle sprain",
    "A08.4": "Viral gastroenteritis",
    "J45.2": "Mild intermittent asthma",
    "N39.0": "Urinary tract infection",
    "R56.0": "Febrile seizure",
    "M79.6": "Pain in limb",
    "R10.1": "Upper abdominal pain",
    "Z00.1": "Routine child health check",
    "Z20.8": "Exposure to communicable disease",
    "H92.0": "Ear pain",
    "R06.0": "Shortness of breath (dyspnoea)",
    "R56.9": "Seizure, unspecified",
    "R19.7": "Diarrhoea",
    "F32.A": "Depression, unspecified",
    "T78.4": "Allergy, unspecified",
    "J21.0": "Bronchiolitis (RSV)",
    "S06.0": "Concussion",
    "B34.8": "Other viral infection",
}

# (first code in range, chapter name) - ICD-10 chapters, by first letter + 2 digits
CHAPTERS = [
    ("A00", "Infections"), ("C00", "Neoplasms"), ("D50", "Blood and immune system"),
    ("E00", "Endocrine and metabolic"), ("F00", "Mental and behavioural"),
    ("G00", "Nervous system"), ("H00", "Eye"), ("H60", "Ear"), ("I00", "Circulatory system"),
    ("J00", "Respiratory system"), ("K00", "Digestive system"), ("L00", "Skin"),
    ("M00", "Musculoskeletal"), ("N00", "Genitourinary"), ("O00", "Pregnancy"),
    ("P00", "Perinatal"), ("Q00", "Congenital"), ("R00", "Symptoms and signs"),
    ("S00", "Injury and poisoning"), ("U00", "Special codes (e.g. COVID-19)"),
    ("V00", "External causes"), ("Z00", "Health services contact"),
]


def format_code(raw):
    """'K297' -> 'K29.7', 'R21-' -> 'R21', '-9  ' -> None (no diagnosis)."""
    raw = (raw or "").strip().rstrip("-")
    if not raw or raw.startswith("-"):
        return None
    return raw if len(raw) <= 3 else raw[:3] + "." + raw[3:]


def chapter(code):
    if not code:
        return "No diagnosis recorded"
    key = code[:3]
    name = CHAPTERS[0][1]
    for start, title in CHAPTERS:
        if key >= start:
            name = title
    return name


def label(code):
    if not code:
        return "No diagnosis recorded"
    return NAMES.get(code, f"{code} ({chapter(code)})")
