# Data dictionary – what the raw NHAMCS 2022 file contains

Source: CDC/NCHS, 2022 NHAMCS Emergency Department public use file
(`doc22-ed-508.pdf`, `ed22inp.txt`, `ed22lab.txt` on ftp.cdc.gov).
The raw file has about **1,100 variables** per visit. Most of them are medication codes.

✅ = in our master file and on the web page · ⬜ = in the raw file, not used yet

## 1. Visit timing
| Variable | Meaning | Status |
|---|---|---|
| VMONTH | Month of visit (CDC: use with caution, no seasonal estimates) | ✅ VISIT_MONTH |
| VDAYR | Day of week | ✅ VISIT_WEEKDAY |
| ARRTIME | Arrival time | ✅ ARRIVAL_HOUR |
| WAITTIME | Wait to first provider (physician/APRN/PA), minutes | ✅ WAIT_MIN |
| LOV | Length of visit, minutes | ✅ VISIT_LENGTH_MIN |

## 2. Patient
| Variable | Meaning | Status |
|---|---|---|
| AGE | Age in years | ✅ |
| AGER | Age group (recode) | ⬜ |
| AGEDAYS | Age in days, for children under 1 year | ⬜ (could show newborns < 1 month, which KPOPS does not cover) |
| RESIDNCE | Patient residence (e.g. private home, homeless) | ⬜ |
| SEX | Sex | ✅ SEX |
| ETHUN, ETHIM, RACEUN, RACER, RACERETH | Ethnicity and race (unimputed / imputed) | ⬜ left out on purpose (sensitive, not needed for KPOPS) |

## 3. Arrival and payment
| Variable | Meaning | Status |
|---|---|---|
| ARREMS | Arrived by ambulance | ✅ ARRIVED_BY_AMBULANCE |
| AMBTRANSFER | Transferred from another hospital or urgent care | ⬜ |
| PAYPRIV … PAYDK, NOPAY | Each payment source (private, Medicare, Medicaid/CHIP, workers' comp, self-pay, no charge, other, unknown) | ⬜ |
| PAYTYPER | Main payment source (recode) | ✅ PAYMENT |

## 4. Initial vital signs (at triage)
| Variable | Meaning | Status |
|---|---|---|
| TEMPF, PULSE, RESPR, BPSYS, BPDIAS, POPCT | Temperature °F, heart rate, respiratory rate, BP, SpO2 | ✅ (used for KPOPS) |

## 5. Triage, pain, return visit
| Variable | Meaning | Status |
|---|---|---|
| IMMEDR | ED triage level (1 Immediate … 5 Nonurgent) | ✅ ED_TRIAGE |
| PAINSCALE | Pain 0–10 | ✅ PAIN_SCALE |
| SEEN72 | Seen in this ED in the last 72 hours | ✅ SEEN_IN_LAST_72H |

## 6. Reason for visit
| Variable | Meaning | Status |
|---|---|---|
| RFV1 … RFV5 | Up to 5 reasons for visit (detailed code) | ⬜ needs the NCHS reason-for-visit code list |
| RFV13D … RFV53D | Same, broader category | ⬜ |

## 7. Episode and injury
| Variable | Meaning | Status |
|---|---|---|
| EPISODE | First visit or follow-up for this problem | ⬜ |
| INJURY | Injury/poisoning/adverse effect visit | ✅ INJURY_VISIT |
| INJPOISAD, INJURY72, INTENT15, INJURY_ENC | Type of injury visit, within 72 h, intentional or not, encounter type | ⬜ |
| CAUSE1 … CAUSE3 | Cause of injury (ICD-10 external cause) | ⬜ |

## 8. Diagnoses
| Variable | Meaning | Status |
|---|---|---|
| DIAG1 | First diagnosis (ICD-10) | ✅ DIAG1 |
| DIAG2, DIAG3 | Second and third diagnosis | ✅ DIAG2, DIAG3 |
| DIAG4, DIAG5 | Fourth and fifth diagnosis | ⬜ |
| PRDIAG1 … PRDIAG5 | Diagnosis probable / questionable / rule-out | ⬜ |

## 9. Chronic conditions (yes/no each)
Alcohol misuse, Alzheimer's/dementia, **asthma** (✅ HAS_ASTHMA), cancer, cerebrovascular disease,
chronic kidney disease, COPD, heart failure, coronary artery disease, depression, diabetes (type 1, type 2,
unspecified), end-stage renal disease, history of PE/DVT, HIV, hyperlipidaemia, hypertension, obesity,
sleep apnoea, osteoporosis, substance abuse, none of these.
**TOTCHRON** (number of chronic conditions) ✅ CHRONIC_CONDITIONS · the other flags ⬜

## 10. Diagnostic tests and imaging (yes/no each)
Blood: blood gases, blood alcohol, BMP, BNP, kidney panel, cardiac enzymes, CBC, CMP, D-dimer,
electrolytes, glucose, lactate, liver panel, PT/INR, other blood test.
Cultures: blood, throat, urine, wound, other. Other: cardiac monitor, ECG, HIV test, **influenza test**,
pregnancy test, toxicology screen, urinalysis, COVID-19 test, COVID-19 antibody test, other test.
Imaging: **any imaging** (✅ ANY_IMAGING), X-ray, CT (with contrast; abdomen, chest, head, other), MRI
(with contrast), ultrasound, other imaging.
**TOTDIAG** (number of tests) ✅ TESTS_COUNT · single tests ⬜

## 11. Procedures (yes/no each)
BiPAP/CPAP, bladder catheter, cast/splint, central line, CPR, intubation, incision and drainage,
**IV fluids** (✅ IV_FLUIDS), lumbar puncture, **nebulizer** (✅ NEBULIZER), pelvic exam, skin adhesive,
sutures/staples, other procedure.
**TOTPROC** (number of procedures) ✅ PROCEDURES_COUNT · the other procedures ⬜

## 12. Medications (the largest part of the file)
| Variable family | Meaning | Status |
|---|---|---|
| MED | Any medication given or prescribed | ⬜ |
| MED1 … MED30 | Up to 30 medications (drug code) | ⬜ |
| GPMED1 … GPMED30 | Given in ED or prescribed at discharge | ⬜ |
| NUMMED / NUMGIV / NUMDIS | Number of medications: total / given in ED / prescribed | ✅ MEDS_COUNT (total) · ⬜ the other two |
| DRUGIDn, PRESCRn, CONTSUBn, COMSTATn | Drug ID, prescription status, controlled substance, composition | ⬜ |
| RXnCATk, RXnV1Cj … RXnV3Cj | Drug categories (MULTUM, 3 levels) | ⬜ |

## 13. Vital signs after triage (a second set)
| Variable | Meaning | Status |
|---|---|---|
| VITALSD | Chart has vital signs after triage? | ⬜ |
| TEMPDF, PULSED, RESPRD, BPSYSD, BPDIASD | Repeated temperature, heart rate, RR, BP (no SpO2) | ⬜ could show a **second KPOPS** (trend: better or worse?) |

## 14. Who saw the patient (yes/no each)
ED attending physician (✅), resident/intern, consulting physician, nurse RN/LPN (✅),
nurse practitioner (✅), physician assistant (✅), EMT, mental health provider, other provider.

## 15. Disposition and hospital stay
| Variable | Meaning | Status |
|---|---|---|
| LWBS | Left without being seen | ✅ |
| LBTC, LEFTAMA | Left before treatment complete / against medical advice | ⬜ |
| NOFU, RETRNED, RETREFFU | No follow-up / return to ED / refer for follow-up | ⬜ |
| DOA, DIEDED | Dead on arrival / died in ED | ⬜ |
| TRANNH, TRANPSYC, TRANOTH | Transfer to nursing home / psychiatric / other hospital | ✅ TRANOTH · ⬜ the others |
| ADMITHOS | Admitted to this hospital | ✅ ADMITTED |
| OBSHOS, OBSDIS | Observation unit, then admitted / discharged | ✅ OBSHOS · ⬜ OBSDIS |
| ADMIT | Admitted to (critical care, stepdown, OR, mental health, …) | ✅ ADMITTED_TO |
| ADMTPHYS | Admitting physician | ⬜ |
| LOS | Days in hospital | ✅ HOSPITAL_DAYS |
| HDDIAG1 … HDDIAG5, HDSTAT, ADISP | Hospital discharge diagnoses, status, disposition | ⬜ |
| OBSSTAY, STAY24, BOARDED | Minutes in observation, ED stay over 24 h, minutes boarded in ED | ⬜ |

## 16. Hospital / ED characteristics (about the ED, not the child)
Electronic records (EMRED, EHRINSE, HHSMUE), observation unit (OBSSEP, OBSPHYSED, OBSHOSP, …),
boarding (BOARD, BOARDHOS), expansion and bed management (EXPSPACE, SURGDAY, BEDCZAR, BEDDATA, …),
ambulance diversion (AMBDIV, TOTHRDIVR, REGDIV, ADMDIV), triage organisation (KIOSELCHK, CATRIAGE,
IMBED, ADVTRIAG, PHYSPRACTRIA, FASTTRAK), technology (EDPTOR, DASHBORD, RFID, WIRELESS), nursing
(ZONENURS, POOLNURS), EDINFO, OBSCLIN, EDPRIM, EMEDRES, SETTYPE. All ⬜.

## 17. Survey design and weights
| Variable | Meaning | Status |
|---|---|---|
| YEAR, SETTYPE | Survey year, setting type | ⬜ |
| PATWT | Patient visit weight – needed for national estimates | ⬜ (our counts are unweighted sample counts) |
| EDWT | ED weight | ⬜ |
| CSTRATM, CPSUM | Masked design variables for variance estimation | ⬜ |
