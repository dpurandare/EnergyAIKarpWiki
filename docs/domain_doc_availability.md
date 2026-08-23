# Kagent Domain Document Availability Report

**Prepared:** 2026-06-03  
**Reference:** `docs/FiveSkills.md` — Kagent MVP1 Five Skills specification  
**Purpose:** Status of all referenced domain documents — what has been downloaded, what requires action.

---

## Summary

| Category | Total Items | Downloaded | Needs Action |
|---|:---:|:---:|:---:|
| Standards (IEC) | 3 | 1 (IEA Task 43) | **3 paywalled** |
| Research Reports | 4 | 2 | **2 blocked (NREL domain)** |
| Indian Regulatory | 4 | 1 (SECI PPA) | **3 blocked (govt sites)** |
| Open Datasets | 3 | 1 partial (Kelmarsh) | **2 blocked + 1 large** |
| Open Source Tools | 3 | 3 (all) | — |
| Commercial Tools | 2 | 0 | **2 proprietary — no download** |

**12 items require domain expert or procurement action** (marked with ⚠️ below).

---

## SECTION 1: Standards and Specifications

### ✅ IEA Task 43 WRA Data Model
- **File:** `standards/IEA_Task43_WRA_data_standard.zip` (1.5 MB)
- **License:** BSD-3-Clause
- **Source:** https://github.com/IEA-Task-43/digital_wra_data_standard
- **Used by:** Skill 1 (SCADA QC — Vicki knowledge base)
- **Note:** JSON Schema implementation of the wind resource assessment data standard. Full schema + documentation included.

---

### ⚠️ IEC 61400-25 — Wind Turbine SCADA Communication

> **ACTION REQUIRED — PROCUREMENT**

- **Used by:** Skill 1 (SCADA QC + KPI Engine — IEC tag conventions)
- **Status:** Paywalled. Multi-part standard (Parts 1–6).
- **Purchase:** https://webstore.iec.ch/en/publication/5438
- **Cost:** ~CHF 120–200 per part (6 parts = up to CHF 1,000+)
- **Priority:** HIGH — tag naming conventions in Skill 1 depend on this directly
- **Workaround available:** OpenOA source code (downloaded) encodes IEC-61400-25 tag patterns; can be used as proxy reference pending purchase.

---

### ⚠️ IEC 61400-12-1 (Ed. 3, 2022) — Power Performance Measurement

> **ACTION REQUIRED — PROCUREMENT**

- **Used by:** Skill 2 (Power Curve Deviation Analysis — method-of-bins algorithm)
- **Status:** Paywalled.
- **Purchase:** https://webstore.iec.ch/en/publication/68499
- **Cost:** ~CHF 220 (2022 edition)
- **Priority:** HIGH — method-of-bins is the core algorithm for Skill 2. Implementation cannot be validated without the normative procedure.
- **Workaround available:** OpenOA `power_curve` module implements the method-of-bins and can be read as a reference implementation.

---

### ⚠️ IEC 61400-26-1 (2019) — Wind Turbine Availability

> **ACTION REQUIRED — PROCUREMENT**

- **Used by:** Skill 3 (Availability + Loss Attribution), Skill 5 (MIS/DGR)
- **Status:** Paywalled. Note: the three original Technical Specifications (TS 61400-26-1:2011, TS 61400-26-2:2014, TS 61400-26-3:2016) were consolidated into IEC 61400-26-1:2019. Buy the 2019 edition only.
- **Purchase:** https://webstore.iec.ch/en/publication/62548
- **Cost:** ~CHF 220
- **Priority:** HIGH — IEC 61400-26 defines the five loss categories (Technical / Environmental / Grid / Scheduled / Force Majeure) that Skill 3's loss attribution is built on. The document notes "CHF 410+" — this referred to purchasing all three original TS parts. The 2019 consolidated standard is a single purchase.
- **Workaround available:** DNV white paper (downloaded) covers the availability categorization framework informally.

---

## SECTION 2: Research Reports

### ✅ Lee & Fields 2021 — Loss Waterfall Taxonomy
- **File:** `research_reports/Lee_Fields_2021_loss_waterfall_taxonomy.pdf` (3.0 MB)
- **License:** Open Access — Wind Energy Science journal (Copernicus)
- **DOI:** https://wes.copernicus.org/articles/6/311/2021/
- **Used by:** Skill 3 (Availability + Loss Attribution — loss waterfall methodology)

---

### ✅ DNV White Paper — Availability Definitions for Wind Industry
- **File:** `research_reports/DNV_availability_definitions_white_paper_2017.pdf` (499 KB)
- **Source:** https://www.ourenergypolicy.org — DNV 2017 edition
- **Used by:** Skill 3 (supports IEC 61400-26 availability categorization)
- **Note:** This is the 2017 edition. DNV updated this in 2022. Domain expert to confirm whether 2022 edition introduces material changes relevant to the project.

---

### ⚠️ NREL TR 63684 — Power Curve Worked Examples

> **ACTION REQUIRED — MANUAL DOWNLOAD**

- **Used by:** Skill 2 (Power Curve Deviation — worked examples for validation)
- **Status:** Free document, but `nrel.gov` and `docs.nrel.gov` are not reachable from this environment (DNS resolution blocked).
- **Manual download URL:** https://www.nrel.gov/docs/fy15osti/63684.pdf
- **Save to:** `domain/research_reports/NREL_TR_63684_power_curve_examples.pdf`
- **Priority:** MEDIUM — provides calibration reference for the IEC method-of-bins implementation.

---

### ⚠️ NREL Report 81545 — Hybrid Wind+Solar India Study (2022)

> **ACTION REQUIRED — MANUAL DOWNLOAD**

- **Used by:** Skill 4 (Curtailment + Hybrid POI — India-specific hybrid plant methodology)
- **Status:** Free document, but `nrel.gov` domain is not reachable from this environment.
- **Manual download URL:** https://www.nrel.gov/docs/fy22osti/81545.pdf
- **Save to:** `domain/research_reports/NREL_81545_hybrid_wind_solar_India.pdf`
- **Priority:** HIGH — this is the only publicly available technical study specifically on hybrid POI attribution for Indian wind+solar plants, which is the differentiating feature of Skill 4.

---

## SECTION 3: Indian Regulatory Documents

### ✅ SECI Standard PPA — Wind (Tranche XIV Template)
- **File:** `regulatory_india/SECI_Standard_PPA_Wind_template.pdf` (1.2 MB, 85 pages)
- **Source:** https://www.seci.co.in — public tender document
- **Used by:** Skill 5 (MIS/DGR Report Generator — PPA performance report structure)
- **Note:** This is the standard Wind PPA template. Performance clause details (minimum CUF, penalty thresholds) are in Schedules 7–9. Domain expert should review these clauses and confirm they match the target Continuum portfolio PPA terms.

---

### ⚠️ CERC Tariff Orders

> **ACTION REQUIRED — MANUAL DOWNLOAD**

- **Used by:** Skill 1 (KPI definitions per Indian regulatory framework), Skill 5
- **Status:** Publicly available from CERC website, but `cercind.gov.in` is inaccessible from this environment (connection reset — likely a firewall or geographic restriction).
- **Manual access:** https://cercind.gov.in/orders.html — filter by year and "Wind Energy" or "Renewable Energy"
- **Key orders to retrieve:**
  - CERC (Terms and Conditions for Tariff Determination) Regulations, 2019
  - Wind tariff orders for Gujarat (GUVNL competitive bids 2023–24)
- **Save to:** `domain/regulatory_india/`

---

### ⚠️ CERC DSM Regulations (Deviation Settlement Mechanism)

> **ACTION REQUIRED — MANUAL DOWNLOAD**

- **Used by:** Skill 4 (Curtailment — CERC DSM penalty/settlement logic)
- **Status:** Publicly available, but `cercind.gov.in` is inaccessible from this environment.
- **Manual access:** https://cercind.gov.in/Current_reg.html
- **Key documents:**
  - CERC DSM Regulations 2022 (Phased Reform)
  - Note from FiveSkills.md: *"Karnataka HC stay on revised norms — track for updates."* Domain expert must confirm current enforcement status before implementing DSM penalty calculations in Skill 4.
- **Save to:** `domain/regulatory_india/`

---

### ⚠️ CEA Reporting Formats

> **ACTION REQUIRED — MANUAL DOWNLOAD**

- **Used by:** Skill 1 (CERC 8,766-hour PLF convention), Skill 5 (CEA report formats)
- **Status:** Publicly available from CEA website, but `cea.nic.in` is inaccessible from this environment (SSL/TLS error).
- **Manual access:** https://cea.nic.in/reports/?lang=en
- **Key documents:**
  - Renewable Generation Report (monthly format)
  - Installed Capacity Report
  - CERC 8,766-hour convention documentation (for PLF calculation)
- **Save to:** `domain/regulatory_india/`

---

## SECTION 4: Datasets

### ✅ Kelmarsh Wind Farm Dataset (Zenodo — CC-BY-4.0)

**Downloaded files:**

| File | Size | Description |
|---|---|---|
| `datasets/Kelmarsh_SCADA_2016.zip` | 94 MB | 10-min SCADA data, 6 Senvion MM92 turbines, 2016 |
| `datasets/Kelmarsh_Grid_2016_2021.zip` | 1.5 MB | Grid/meter data, 2016–2021 |
| `datasets/Kelmarsh_WT_static.csv` | 1 KB | Turbine static specs |
| `datasets/Kelmarsh_WT_dataSignalMapping.csv` | 3 KB | SCADA signal name ↔ IEC tag mapping |
| `datasets/Kelmarsh_zenodo_metadata.json` | 9 KB | Full dataset metadata (all file URLs) |

**Remaining years available for download (not downloaded — large):**

| File | Size | URL |
|---|---|---|
| SCADA 2017 | 167 MB | https://zenodo.org/api/records/5841834/files/Kelmarsh_SCADA_2017_3083.zip/content |
| SCADA 2018 | 250 MB | https://zenodo.org/api/records/5841834/files/Kelmarsh_SCADA_2018_3084.zip/content |
| SCADA 2019 | 297 MB | https://zenodo.org/api/records/5841834/files/Kelmarsh_SCADA_2019_3085.zip/content |
| SCADA 2020 | 452 MB | https://zenodo.org/api/records/5841834/files/Kelmarsh_SCADA_2020_3086.zip/content |
| SCADA 2021 | 215 MB | https://zenodo.org/api/records/5841834/files/Kelmarsh_SCADA_2021_3087.zip/content |
| PMU data | 66 MB | https://zenodo.org/api/records/5841834/files/Kelmarsh_PMU_3089.zip/content |

**DOI:** 10.5281/zenodo.5841834 — cite this in any publications using the dataset.

---

### ⚠️ La Haute Borne / ENGIE Open Dataset

> **ACTION REQUIRED — MANUAL DOWNLOAD**

- **Used by:** Calibration reference for power curve validation (Skill 2)
- **Status:** Free dataset, but `opendata-renewables.engie.com` is DNS-inaccessible from this environment.
- **Manual access:** https://opendata-renewables.engie.com/explore/dataset/la-haute-borne-data-2013-2016/
- **Dataset:** 4 × Senvion MM82 turbines, 2013–2016, 10-min SCADA. Smaller than Kelmarsh — good for power curve cross-validation.
- **Save to:** `domain/datasets/`

---

### ⚠️ GridLab India Weather Data

> **ACTION REQUIRED — DECISION NEEDED**

- **Used by:** Realistic Indian monsoon wind profiles for sample database generation
- **License:** CC-BY-NC-4.0
- **Status:** Partially free — sample accessible, full dataset is ~20 TB on AWS.
- **Access:** https://gridlab.org/india_weatherdata/
- **Cost consideration:** Full dataset download from AWS incurs ~$2,000 in data transfer charges. Sample dataset (~80 GB) is free but still large.
- **Domain expert decision needed:** Is GridLab India data required for the synthetic database, or is the Weibull parameterization in `FiveSkills.md` Assumption A4 (k=2.1, c=7.5 m/s) sufficient for MVP1? If GridLab is needed, the project needs an AWS account and budget approval.

---

## SECTION 5: Open Source Tools

All three tools downloaded as source archives. No action required.

| Tool | File | Size | License | Used by |
|---|---|---|---|---|
| OpenOA (NREL) | `tools/OpenOA_source.zip` | 73 MB | BSD-3 | Skills 1, 2, 3, 4 |
| FLORIS (NREL) | `tools/FLORIS_source.zip` | 12 MB | Apache 2.0 | Skill 4 (wake effects) |
| pvlib | `tools/pvlib_source.zip` | 38 MB | BSD-3 | Skill 4 (solar hybrid) |

**Note on OpenOA:** The OpenOA source contains reference implementations of the IEC 61400-12-1 method-of-bins and IEC 61400-26 availability categories. Until the IEC standards are procured, OpenOA source code is the best available substitute for understanding the normative procedures.

---

## SECTION 6: Commercial / Proprietary — No Download Available

### ⚠️ brightwind

> **FOR INFORMATION — NO ACTION UNLESS REQUIRED**

- **Referenced in:** Skill 2 public sources
- **Status:** Proprietary consultancy tool (BrightWind Ltd). No open version.
- **Alternative:** OpenOA `power_curve` module covers equivalent functionality under BSD-3.
- **Recommendation:** Do not procure unless benchmarking against brightwind outputs is an explicit customer requirement.

### ⚠️ SynaptiQ (by 3E)

> **FOR INFORMATION — NO ACTION UNLESS REQUIRED**

- **Referenced in:** Skill 4 public sources
- **Status:** Proprietary SaaS by 3E. Methodology not publicly documented.
- **Alternative:** OpenOA `curtailment` module + NREL hybrid study (to be manually downloaded) covers equivalent methodology.
- **Recommendation:** Do not procure for MVP1.

---

## Action Checklist for Domain Expert

### Procurement (requires purchase approval)

- [ ] **IEC 61400-25** (all 6 parts) — https://webstore.iec.ch/en/publication/5438 — *Skill 1 dependency*
- [ ] **IEC 61400-12-1** (2022 Ed.) — https://webstore.iec.ch/en/publication/68499 — *Skill 2 dependency*
- [ ] **IEC 61400-26-1** (2019 consolidated) — https://webstore.iec.ch/en/publication/62548 — *Skill 3 dependency*

### Manual Download (free — network blocked from dev environment)

- [ ] **NREL TR 63684** → https://www.nrel.gov/docs/fy15osti/63684.pdf → save to `domain/research_reports/`
- [ ] **NREL 81545** → https://www.nrel.gov/docs/fy22osti/81545.pdf → save to `domain/research_reports/`
- [ ] **CERC tariff orders** → https://cercind.gov.in/orders.html → save to `domain/regulatory_india/`
- [ ] **CERC DSM regulations** → https://cercind.gov.in/Current_reg.html → save to `domain/regulatory_india/`
- [ ] **CEA reporting formats** → https://cea.nic.in/reports/?lang=en → save to `domain/regulatory_india/`
- [ ] **La Haute Borne dataset** → https://opendata-renewables.engie.com/explore/dataset/la-haute-borne-data-2013-2016/ → save to `domain/datasets/`

### Decision Required

- [ ] **GridLab India Weather Data** — Confirm whether synthetic database (MVP1) uses GridLab (~$2,000 AWS cost) or falls back to Weibull parameters from Assumption A4 in FiveSkills.md.
- [ ] **CERC DSM enforcement status** — Confirm Karnataka HC stay status on revised DSM norms before implementing Skill 4 penalty calculations.
- [ ] **DNV white paper edition** — Confirm 2017 edition is sufficient or if 2022 revision introduces material changes.
- [ ] **SECI PPA clauses** — Review Schedules 7–9 of downloaded SECI PPA template and confirm penalty thresholds match Continuum portfolio PPAs.
- [ ] **Kelmarsh additional SCADA years** — Confirm whether 2016 data alone is sufficient for calibration or if additional years (2017–2021) are needed.

---

## Downloaded Files Summary

```
domain/
├── standards/
│   └── IEA_Task43_WRA_data_standard.zip       (1.5 MB)
├── research_reports/
│   ├── DNV_availability_definitions_white_paper_2017.pdf  (499 KB)
│   └── Lee_Fields_2021_loss_waterfall_taxonomy.pdf        (3.0 MB)
├── regulatory_india/
│   └── SECI_Standard_PPA_Wind_template.pdf    (1.2 MB, 85 pages)
├── datasets/
│   ├── Kelmarsh_SCADA_2016.zip                (94 MB)
│   ├── Kelmarsh_Grid_2016_2021.zip            (1.5 MB)
│   ├── Kelmarsh_WT_static.csv                 (1 KB)
│   ├── Kelmarsh_WT_dataSignalMapping.csv      (3 KB)
│   └── Kelmarsh_zenodo_metadata.json          (9 KB)
└── tools/
    ├── OpenOA_source.zip                      (73 MB)
    ├── FLORIS_source.zip                      (12 MB)
    └── pvlib_source.zip                       (38 MB)

Total downloaded: ~225 MB across 12 files
```
