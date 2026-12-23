# Hospital inpatient analytics

A PostgreSQL data warehouse and an analysis notebook that answer four operational questions for a hospital, built on the open [MIMIC-IV Clinical Database Demo 2.2](https://doi.org/10.13026/dp1f-ex47) (100 patients, 275 admissions, 107,727 lab results).

| Question | Finding (95% CI, patient-level bootstrap) | Suggested action |
|---|---|---|
| Which discharges need follow-up? | 22.2% are readmitted unplanned or die within 30 days (14.7–29.1%). LACE ≥ 10 covers 52% of discharges and 74% of events | Call and book early visits for LACE ≥ 10 |
| Where does emergency time go? | 75% of it passes before the admission is registered (71–79%); only 2% of stays board longer than 4 hours | Shorten work-up and decision time before adding beds |
| Who uses the bed-days? | Patients discharged to nursing or rehab facilities: 25% of stays, 34% of days, 1.83 times longer than home discharges after adjustment (1.36–2.51) | Start placement early; record a "medically ready" timestamp |
| Which repeat labs add nothing? | Outside the ICU, 43% of routine tests are repeated within 30 hours of two normal results, and 94% are normal again | Pilot a stop rule on magnesium: 895 repeats, 98% still normal |

What the project shows:

- **Modelling.** Staging, a galaxy schema (13 dimensions, 7 facts) and 9 reporting views. Back-to-back admissions are merged into episodes, and ICD-9 and ICD-10 codes are harmonised.
- **Data quality.** 29 rules, 15 of them blocking. A new version is built in separate schemas and swapped in one transaction only if every blocking rule passes.
- **Statistics.** 100 patients produce 275 admissions, so intervals and tests resample patients. One "significant" ICU trend (p = 0.013) disappears when tested correctly (p = 0.094).
- **Verification.** Row-level recomputation in pandas from the raw files, synthetic edge-case patients with hand-computed answers, a comparison with the MIMIC authors' own comorbidity query on 109,775 ICD codes, and 40 faults injected into the SQL, all of which the tests catch.

Run it with Python 3.11+ and PostgreSQL 14+:

```bash
pip install -r requirements.txt
cp .env.example .env      # set the PostgreSQL connection string
python -m etl tai         # download and check SHA-256
python -m etl xay         # build the warehouse, about 10 seconds
pytest -q
```

Code comments and documentation are in Vietnamese. Limits: a small sample from one US hospital in which every patient had at least one ICU stay, shifted dates, and observational data. The project grew out of a group assignment at Hanoi University of Science and Technology; my part there was the architecture, schema, ETL and extensions. Most of the code was written with Claude (Anthropic); see the [Vietnamese README](README.md) for details.
