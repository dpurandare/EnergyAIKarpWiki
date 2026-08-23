# Kagent MVP1 — Five Skills: Metadata, Schema, and Sample Database Assessment

**Source:** Agneron Kagent MVP1 Plan  
**Purpose:** Reference document for assessing sample database feasibility to test all five skill implementations.

---

## Overview

Kagent exposes five composable AI skills that consume a common input bundle: **10-minute SCADA data + power curves + event/status codes**. All five skills draw from four DDH (Domain Data Hub) domain models on Apache Iceberg. This document maps each skill to its data dependencies to guide sample database design.

---

## Skill Definitions and Metadata

### Skill 1: SCADA QC + KPI Engine

| Field | Detail |
|---|---|
| **Answers** | What are our core performance metrics? PLF, CUF, availability, specific yield, MTBF/MTTR |
| **DDH Models Required** | Turbine Performance Model |
| **Public Knowledge Level** | HIGH |
| **Why First** | Foundation skill — every other skill depends on clean, QC'd SCADA data and baseline KPIs |

**Vicki Knowledge Requirements:**
- IEC 61400-25 tag conventions
- CERC 8,766-hour PLF convention
- IEA Task 43 WRA Data Model
- KPI definitions per Indian regulatory framework

**Public Sources:**
- OpenOA QA module
- IEA Task 43
- CERC tariff orders
- CEA reporting formats

---

### Skill 2: Power Curve Deviation Analysis

| Field | Detail |
|---|---|
| **Answers** | Are turbines performing to their power curve? Which ones are deviating and by how much? |
| **DDH Models Required** | Turbine Performance Model (power output, wind speed, rotor RPM, air density) |
| **Public Knowledge Level** | HIGH |
| **Design Note** | OEM warranted power curves are proprietary — skill computes deviations against a customer-supplied curve provided as runtime input, never pre-trained |

**Vicki Knowledge Requirements:**
- IEC 61400-12-1 method-of-bins
- Air density correction methodology
- Power curve interpretation across OEMs
- NREL TR 63684 worked examples

**Public Sources:**
- IEC methodology derivatives
- OpenOA and brightwind implementations
- NREL technical reports with worked examples

---

### Skill 3: Availability + Loss Attribution

| Field | Detail |
|---|---|
| **Answers** | What is our contractual and operational availability? Where are we losing energy and why? |
| **DDH Models Required** | Availability/Status Model (SCADA status codes, downtime events, maintenance records) |
| **Public Knowledge Level** | MEDIUM-HIGH |
| **Design Note** | Event-code-to-category mapping is OEM-specific and proprietary — skill accepts a customer-supplied mapping as runtime configuration |

**Vicki Knowledge Requirements:**
- IEC 61400-26-1/2/3 information model (time-based and energy-based availability)
- Loss waterfall methodology per Lee & Fields 2021 taxonomy
- DNV white papers on availability categorization

**Public Sources:**
- IEC 61400-26 information model (full standard text paywalled at CHF 410+)
- NREL/DNV materials
- OpenOA source code

---

### Skill 4: Curtailment Quantification + Hybrid POI

| Field | Detail |
|---|---|
| **Answers** | How much energy are we losing to curtailment? What is the financial impact? For hybrid plants, how is curtailment attributed between wind and solar at the shared POI? |
| **DDH Models Required** | Turbine Performance Model + Generation Production Model |
| **Public Knowledge Level** | HIGH |
| **Continuum Differentiator** | Bhavnagar (300.8 MW: 118.8 wind + 182 solar) and Dangri (375 MW) hybrids share a single POI — joint wind+solar curtailment attribution is operationally novel |

**Vicki Knowledge Requirements:**
- Curtailment detection methodology (setpoint analysis, ramp-rate detection)
- Counterfactual available-power estimation
- CERC DSM regulations
- Hybrid POI attribution logic

**Public Sources:**
- OpenOA curtailment module
- SynaptiQ methodology
- NREL hybrid studies
- CERC DSM regulations (note: Karnataka HC stay on revised norms — track for updates)

---

### Skill 5: Automated MIS/DGR Report Generator

| Field | Detail |
|---|---|
| **Answers** | Generate the daily generation report, weekly performance review, and monthly MIS with narrative insights, charts, and recommendations |
| **DDH Models Required** | All four domain models |
| **Public Knowledge Level** | HIGH |
| **Why This Closes the Loop** | Highest-demand Indian-specific workflow — every IPP analyst spends hours on daily/weekly/monthly reports; LLM-driven narrative generation compresses this to minutes |

**Vicki Knowledge Requirements:**
- CERC reporting formats
- SECI PPA performance report structure
- OEM warranty exception reporting standards
- Indian MIS/DGR/DPR templates

**Public Sources:**
- CERC and CEA reporting formats (published)
- Standard templates well-known across Indian IPPs

---

## DDH Schema Definitions

Four domain models on Apache Iceberg covering the full data surface required by all five skills.

### 6.1 Turbine Performance Model

**Purpose:** Joins SCADA output with weather data. Calculates actual vs expected generation per asset using manufacturer power curves.

**Skills that use this model:** Skill 1, Skill 2, Skill 4, Skill 5

| Column | Type | Source | Granularity / Description |
|---|---|---|---|
| timestamp | TIMESTAMP | SCADA | 10-minute intervals |
| turbine_id | STRING | SCADA | Per asset |
| active_power_kw | FLOAT | SCADA | Average over interval |
| wind_speed_ms | FLOAT | SCADA/met mast | Average |
| wind_direction_deg | FLOAT | SCADA | Average |
| rotor_rpm | FLOAT | SCADA | Average |
| nacelle_direction_deg | FLOAT | SCADA | Average |
| ambient_temp_c | FLOAT | SCADA/weather | Average |
| air_density_kgm3 | FLOAT | Derived | Calculated from temp + pressure |
| theoretical_power_kw | FLOAT | Derived | From power curve at observed wind speed |
| farm_id | STRING | Config | Farm identifier |
| oem | STRING | Config | OEM identifier (Vestas, GE, Suzlon, etc.) |

---

### 6.2 Availability/Status Model

**Purpose:** Tracks turbine operational state for availability calculation and loss attribution per IEC 61400-26.

**Skills that use this model:** Skill 3, Skill 5

| Column | Type | Source | Description |
|---|---|---|---|
| timestamp | TIMESTAMP | SCADA | 10-minute intervals |
| turbine_id | STRING | SCADA | Per asset |
| status_code | INTEGER | SCADA | OEM-specific SCADA status code |
| iec_category | STRING | Derived | IEC 61400-26 mapped category |
| is_available | BOOLEAN | Derived | Per contractual definition |
| downtime_minutes | FLOAT | Derived | Minutes unavailable in interval |
| lost_energy_kwh | FLOAT | Derived | Power curve x wind speed during outage |
| loss_category | STRING | Derived | Technical / Environmental / Grid / Scheduled / Force Majeure |
| work_order_id | STRING | CMMS | Linked maintenance work order if applicable |

---

### 6.3 Wind Resource Model

**Purpose:** Captures wind resource data from multiple measurement sources for trend analysis and resource attribution.

**Skills that use this model:** Skill 1 (indirectly via KPI baseline), Skill 5

| Column | Type | Source | Description |
|---|---|---|---|
| timestamp | TIMESTAMP | Various | 10-minute intervals |
| source_type | STRING | Config | scada / met_mast / ispin / reanalysis |
| location_id | STRING | Config | Turbine ID, mast ID, or grid point |
| wind_speed_ms | FLOAT | Measurement | Average wind speed |
| wind_direction_deg | FLOAT | Measurement | Average wind direction |
| turbulence_intensity | FLOAT | Derived | Standard deviation / mean |
| shear_exponent | FLOAT | Derived | If multi-height measurement available |
| temperature_c | FLOAT | Measurement | Ambient temperature |
| pressure_hpa | FLOAT | Measurement | Atmospheric pressure |

---

### 6.4 Generation Production Model

**Purpose:** Tracks actual generation against targets for AEP variance analysis and PPA compliance.

**Skills that use this model:** Skill 4, Skill 5

| Column | Type | Source | Description |
|---|---|---|---|
| date | DATE | Derived | Daily aggregation |
| farm_id | STRING | Config | Farm identifier |
| technology | STRING | Config | wind / solar / hybrid |
| actual_generation_kwh | FLOAT | SCADA/meter | Metered generation |
| expected_generation_kwh | FLOAT | Derived | From power curve x actual wind/irradiance |
| aep_target_kwh | FLOAT | Contract | Pre-construction AEP estimate (P50) |
| curtailment_kwh | FLOAT | Derived | Lost generation from curtailment events |
| poi_export_kwh | FLOAT | Meter | Actual export at point of interconnection |
| poi_limit_kw | FLOAT | Contract | POI capacity cap |
| ppa_commitment_kwh | FLOAT | Contract | Contractual generation commitment if applicable |

---

## Skill-to-Schema Dependency Matrix

| DDH Model | Skill 1: SCADA QC + KPI | Skill 2: Power Curve | Skill 3: Availability | Skill 4: Curtailment | Skill 5: MIS/DGR |
|---|:---:|:---:|:---:|:---:|:---:|
| Turbine Performance Model | ✓ | ✓ | — | ✓ | ✓ |
| Availability/Status Model | — | — | ✓ | — | ✓ |
| Wind Resource Model | — | — | — | — | ✓ |
| Generation Production Model | — | — | — | ✓ | ✓ |

**Key insight for sample database design:** Turbine Performance Model is the most widely consumed model (4 of 5 skills). Skill 5 (MIS/DGR) requires all four models. A minimal test database can start with Turbine Performance Model alone and exercise Skills 1, 2, and 4 partially.

---

## Sample Database Design Guidance

### Recommended Scope (from MVP Synthetic Data Specification)

| Parameter | Recommended Value | Rationale |
|---|---|---|
| Farm location | Gujarat (Surajbari/Rajkot wind patterns) | Realistic Indian monsoon turbulence |
| Capacity | 200 MW nameplate | Representative mid-scale farm |
| Turbine count | 80 wind turbines | Standard density |
| Duration | 12 months | Full seasonal cycle including monsoon |
| Granularity | 10-minute SCADA intervals | Matches all schema timestamp fields |

### Embedded Patterns Required to Test All Five Skills

| Pattern | Volume | Skill Tested |
|---|---|---|
| Degradation signatures | 3–4 turbines | Skill 1 (KPI Engine detects below-threshold assets) |
| PPA near penalty threshold | 1 turbine (~95% availability) | Skill 3 (Availability flags compliance risk) |
| Curtailment events (grid + economic) | Episodic across timeline | Skill 4 (Curtailment quantification) |
| Yaw misalignment | 2 turbines | Skill 2 (Power curve deviation detects offset) |
| Maintenance outage records | Correlated with status codes | Skill 3 (Loss attribution to Scheduled category) |
| Hybrid POI export data | Separate wind + solar contribution columns | Skill 4 (Hybrid POI attribution) |

### Minimum Viable Dataset to Exercise All Five Skills

A minimum viable sample database needs:

1. **Turbine Performance Model** — 80 turbines × 365 days × 144 intervals/day = **4,204,800 rows**. Embed yaw misalignment on T001, T002 and degradation signatures on T010–T013 (see A9).

2. **Availability/Status Model** — Same 80 turbines × 12 months. Include mock OEM status codes from the 15-code dictionary (see A3). Link work_order_id for scheduled maintenance. T045 near 95% availability threshold.

3. **Wind Resource Model** — 1 met mast (MM-GJ01) + 10 representative turbines as SCADA-derived readings. ~**578,160 rows** (11 location_ids × 52,560 intervals/year).

4. **Generation Production Model** — Farm-level daily aggregation for wind + solar: **730 rows** (2 technologies × 365 days). curtailment_kwh non-zero on 35 curtailment event days. poi_limit_kw = 300,000 throughout.

### Runtime Inputs Required (Not in Database)

These are proprietary items supplied at runtime — they are NOT part of the sample database but must be mocked as test fixtures:

| Input | Format | Used By |
|---|---|---|
| OEM warranted power curve | CSV/JSON (wind speed → power kW) | Skill 2 |
| SCADA event-code-to-IEC-category mapping table | CSV/JSON (status_code → iec_category) | Skill 3 |
| Contractual exclusion list (force majeure, scheduled maintenance definitions) | JSON or structured text | Skill 3 |

### Reference Datasets for Calibration

| Dataset | Source | License | Use |
|---|---|---|---|
| Kelmarsh Wind Farm Data | zenodo.org | CC-BY-4.0 | Calibrate synthetic SCADA against real data |
| La Haute Borne (Engie) | opendata-renewables.engie.com | Open | Validate power curve patterns |
| GridLab India Weather Data | gridlab.org/india_weatherdata | CC-BY-NC | Realistic Indian monsoon wind profiles |

### Physics Simulation Tools

| Tool | License | Purpose |
|---|---|---|
| FLORIS (NREL) | Apache 2.0 | Wake effects between turbines |
| pvlib | BSD-3 | Solar irradiance for hybrid plant component |

---

## Engineering Assumptions for Sample Database Generation

All assumptions below are documented explicitly so they can be revised if real Continuum data or OEM specs become available. Each assumption is labelled A1–A10 and cross-referenced from the schema and dataset sections above.

---

### A1. Turbine Specifications

| Parameter | Assumed Value | Rationale |
|---|---|---|
| OEM | GE | Major Gujarat deployer; publicly available performance data |
| Model | GE 2.5-132 | 2.5 MW class, 132 m rotor, deployed across Indian wind belt |
| Rated power per turbine | 2,500 kW | 80 × 2,500 kW = 200 MW nameplate |
| Rotor diameter | 132 m | Published GE 2.5-132 specification |
| Hub height | 90 m | Standard for Gujarat flat terrain at this rotor class |
| Cut-in wind speed | 3.0 m/s | Published specification |
| Rated wind speed | 12.5 m/s | Published specification |
| Cut-out wind speed | 25.0 m/s | Published specification |
| IEC wind class | Class II | Mean wind speed 7.5–8.5 m/s reference; matches Gujarat corridor |

---

### A2. Reference Power Curve

`theoretical_power_kw` is derived from a generic IEC Class II 2.5 MW power curve. Interpolation between reference points; cubic wind law applies below rated speed.

| Wind Speed (m/s) | Power (kW) |
|---|---|
| 0–2.9 | 0 |
| 3.0 | 15 |
| 4.0 | 85 |
| 5.0 | 210 |
| 6.0 | 420 |
| 7.0 | 720 |
| 8.0 | 1,100 |
| 9.0 | 1,550 |
| 10.0 | 1,980 |
| 11.0 | 2,300 |
| 12.0 | 2,450 |
| 12.5–25.0 | 2,500 |
| > 25.0 | 0 |

**Air density correction applied:** `P_corrected = P_reference × (ρ_actual / 1.225)`  
where 1.225 kg/m³ is the IEC reference density at 15°C, sea level.

**Yaw misalignment encoding (for Skill 2 detection):**

| Turbine | Yaw Error | Power Loss Formula | Approx. Loss |
|---|---|---|---|
| T001 | +15° persistent | cos³(15°) = 0.899 | ~10% |
| T002 | −12° persistent | cos³(12°) = 0.941 | ~6% |

---

### A3. OEM Status Code Dictionary

15 mock codes covering all five IEC 61400-26 loss categories. These populate `status_code` in the Availability/Status Model. The customer-supplied mapping table (runtime input) maps these to `iec_category`; both are pre-populated in the sample for testing.

| Code | Description | IEC 61400-26 Category | is_available |
|---|---|---|---|
| 0 | Normal operation | — (running) | TRUE |
| 100 | Gearbox fault | Technical | FALSE |
| 101 | Generator overheat | Technical | FALSE |
| 102 | Blade pitch fault | Technical | FALSE |
| 103 | Main bearing vibration alarm | Technical | FALSE |
| 104 | Converter fault | Technical | FALSE |
| 200 | Low wind — below cut-in | Environmental | TRUE* |
| 201 | High wind shutdown — above cut-out | Environmental | TRUE* |
| 202 | Turbulence-induced shutdown | Environmental | TRUE* |
| 300 | Grid undervoltage | Grid | FALSE |
| 301 | Grid frequency out of range | Grid | FALSE |
| 302 | Grid curtailment command received | Grid | FALSE |
| 400 | Scheduled preventive maintenance | Scheduled | FALSE |
| 401 | Inspection / commissioning activity | Scheduled | FALSE |
| 500 | Force majeure — lightning / cyclone | Force Majeure | FALSE |

*Environmental states are "available" per IEC 61400-26-2 time-based availability but are counted as lost energy in energy-based availability calculation.

---

### A4. Wind Resource Parameters — Gujarat

**Weibull distribution (Surajbari/Rajkot wind corridor, IEC Class II):**

| Parameter | Value |
|---|---|
| Shape parameter k | 2.1 |
| Scale parameter c | 7.5 m/s |
| Annual mean wind speed | ~6.6 m/s |
| Turbulence intensity | 0.12–0.18 (IEC Class B) |
| Wind shear exponent | 0.14 (1/7 power law, flat terrain) |

**Monthly mean wind speed profile (drives seasonal generation pattern):**

| Month | Mean Speed (m/s) | Season |
|---|---|---|
| January | 5.8 | Post-monsoon low |
| February | 5.5 | Winter low |
| March | 6.0 | Spring |
| April | 6.8 | Pre-monsoon ramp |
| May | 7.8 | Pre-monsoon peak |
| June | 9.2 | Monsoon onset — high generation |
| July | 10.8 | Monsoon peak |
| August | 10.2 | Monsoon peak |
| September | 8.5 | Monsoon withdrawal |
| October | 6.5 | Post-monsoon |
| November | 5.5 | Winter |
| December | 5.5 | Winter |

**Ambient conditions (feeds `ambient_temp_c`, `pressure_hpa`, `air_density_kgm3`):**

| Parameter | Range | Notes |
|---|---|---|
| Temperature | 18°C (Jan) to 42°C (May) | Coastal Gujarat |
| Pressure | 1,008–1,015 hPa | Near sea level |
| Air density | 1.13–1.22 kg/m³ | High temperature reduces density in summer |

---

### A5. Hybrid Plant Configuration

A 130 MW AC solar plant sharing the same POI as the 200 MW wind farm. Required to test Skill 4's hybrid POI curtailment attribution end-to-end. Without this component, the hybrid POI feature of Skill 4 cannot be exercised.

| Parameter | Wind Farm | Solar Plant |
|---|---|---|
| farm_id | GJ01-WIND | GJ01-SOLAR |
| technology | wind | solar |
| Nameplate capacity | 200 MW AC | 150 MW DC / 130 MW AC |
| Shared POI ID | GJ01-POI | GJ01-POI |
| POI export limit | 300 MW combined | — |
| Inverter efficiency | — | 98% |
| Annual Performance Ratio | — | 0.82 |

**Curtailment trigger:** Combined peak generation (wind ~180 MW + solar ~120 MW = ~300 MW) hits the POI cap during July–August afternoons (12:00–15:00). Wind and solar must each be curtailed proportionally. This is the hybrid attribution scenario Skill 4 must resolve.

---

### A6. Financial and Contractual Parameters

| Parameter | Value | Basis |
|---|---|---|
| Wind tariff | INR 2.50 / kWh | GUVNL competitive bid, Gujarat wind 2023–24 |
| Solar tariff | INR 2.20 / kWh | GUVNL competitive bid, Gujarat solar 2023–24 |
| Wind AEP target (P50) | 470,000 MWh/year | 200 MW × 26.8% PLF × 8,766 hours |
| Solar AEP target (P50) | 270,000 MWh/year | 150 MW DC × 21% CUF × 8,766 hours |
| Wind PPA commitment | 400,000 MWh/year | 85% of wind P50 |
| Solar PPA commitment | 229,500 MWh/year | 85% of solar P50 |
| POI capacity cap (`poi_limit_kw`) | 300,000 kW | Grid connectivity approval limit |

---

### A7. Curtailment Event Schedule

35 curtailment events embedded across the 12-month dataset:

| Type | Count | Months Concentrated | Avg. Duration | Estimated Energy Loss |
|---|---|---|---|---|
| Grid curtailment (status code 302) | 22 events | June–August (monsoon low-demand) | 3.5 hours | ~18,000 MWh wind + ~8,000 MWh solar |
| POI limit breach (hybrid, economic) | 13 events | June–September (peak wind + solar overlap) | 2.5 hours | ~4,500 MWh wind + ~3,000 MWh solar |

Grid curtailment affects wind only (solar is dispatched first under CERC merit order). POI limit curtailment affects both technologies proportionally and is the hybrid attribution test case for Skill 4.

---

### A8. SCADA Data Quality Defects

Nine defect types embedded in the Turbine Performance Model for Skill 1 (SCADA QC) to detect:

| Defect Type | Turbines Affected | Frequency | Description |
|---|---|---|---|
| Stuck wind speed sensor | T025, T041, T067 | 8 occurrences each | `wind_speed_ms` frozen at same value for ≥ 3 consecutive 10-min intervals |
| Outlier power reading | T010, T011 | 15 occurrences | `active_power_kw` > 2,600 kW (above rated) or < −50 kW |
| Impossible wind/power combination | T001, T002 | ~50 occurrences | Wind > 12.5 m/s but `active_power_kw` < 50% rated (yaw error signature) |
| Timestamp gap | T033 | 3 occurrences | Missing 2–6 hour windows during unplanned outage |
| Flatline rotor RPM during generation | T013 | 20 occurrences | `rotor_rpm` = 0 while `active_power_kw` > 0 (sensor fault) |

---

### A9. Turbine-Specific Embedded Patterns

| Turbine ID | Pattern Type | Detail |
|---|---|---|
| T001 | Yaw misalignment +15° | `nacelle_direction_deg` − `wind_direction_deg` = +15° persistent offset; ~10% power loss vs curve |
| T002 | Yaw misalignment −12° | Opposite direction offset; ~6% power loss vs curve |
| T010 | Progressive blade degradation | `active_power_kw` declining 0.5% per month (blade erosion signature) |
| T011 | Progressive bearing degradation | `active_power_kw` declining 0.8% per month; elevated `rotor_rpm` variability |
| T012 | Increasing gearbox fault frequency | Status code 100 events increasing from 1/month (Jan) to 6/month (Dec) |
| T013 | Rotor RPM sensor fault + reduced output | `rotor_rpm` flatline events + 12% average power reduction |
| T045 | PPA availability threshold breach | Time-based availability at 94.8% (below 95% contractual threshold) from repeated grid faults (code 300/301) |

---

### A10. Supporting Configuration

**Work order ID format:** `WO-{farm_id}-{YYYY}-{NNNN}`
Example: `WO-GJ01-2024-0047`

`work_order_id` is populated only for status codes 400 and 401 (Scheduled maintenance / Inspection). All other status codes carry NULL.

**Annual maintenance schedule:** One planned preventive maintenance outage per turbine per year. Staggered across 12 months (6–7 turbines per month). Each outage: 2 days duration (status 400 for 2 days, then 401 for 4 hours commissioning check).

**Met mast configuration (Wind Resource Model):**

| location_id | source_type | Description |
|---|---|---|
| MM-GJ01 | met_mast | Primary met mast at farm centre; 80 m hub height anemometer |
| T001–T010 | scada | 10 representative turbines with nacelle anemometer readings |

---

## Proprietary Knowledge Guardrails

Three categories that must NOT be pre-trained into the sample database — supplied as runtime inputs only:

1. **OEM warranted power curves** — Proprietary per turbine model and contract. Supply as CSV/JSON at runtime.
2. **SCADA event-code-to-category mappings** — OEM-specific (alarm 4271 on a Suzlon S97 ≠ Vestas V110). Supply mapping table at runtime.
3. **Contractual exclusion lists** — PPA-specific force majeure, scheduled maintenance definitions. Supply contract terms at runtime.
