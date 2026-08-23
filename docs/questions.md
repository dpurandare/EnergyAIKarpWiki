# Sample Questions

A set of example questions for the Energy AI assistant (`python -m energyai.main`),
organized by the Five Skills (`docs/FiveSkills.md`) and grounded in the GJ01
sample dataset (`data/kagent_sample.db`, 2024-01-01 to 2024-12-31, turbines
T001-T080) and its embedded patterns (A1-A10).

Paste any question directly at the `>` prompt. Use `/skills` for a shorter
quick-reference list.

## Skill 1: SCADA QC + KPI Engine

- What was the Plant Load Factor (PLF) for GJ01-WIND in 2024, and how does it
  compare to the P50 AEP target of 470,000 MWh/year?
- What was the Capacity Utilization Factor (CUF) for GJ01-SOLAR in 2024?
- What was the PLF for GJ01-WIND for each month of 2024? Which months were
  strongest and weakest?
- Run a SCADA QC check on turbine T025 for January-February 2024 - are there
  any frozen wind-speed sensor readings?
- Check turbine T013 for flatline rotor RPM during 2024 - how many intervals
  are affected, and when?
- Are there any out-of-range power readings for turbines T010 and T011 in
  2024?
- What is the overall availability for GJ01-WIND in 2024?

## Skill 2: Power Curve Deviation Analysis

- Analyze the power curve for turbine T001 over 2024 and compare it to the
  reference power curve. Is there evidence of yaw misalignment?
- Do the same power curve analysis for turbine T002 - how does its deviation
  compare to T001's?
- Compare the power curve deviation of turbines T010 and T011 against a
  turbine with no known issues (e.g. T020) for 2024.
- According to the wikis, what air density correction should be applied when
  comparing observed power curves to a reference curve, and is it being
  applied here?

## Skill 3: Availability + Loss Attribution

- Break down downtime by IEC 61400-26 loss category for GJ01-WIND in 2024.
- What is turbine T045's availability for 2024? Is it meeting the 95% PPA
  availability threshold?
- Has turbine T012 shown an increasing trend in gearbox-fault downtime over
  the course of 2024?
- According to the wikis, how does IEC 61400-26 define time-based vs
  energy-based availability, and which loss categories does it use?

## Skill 4: Curtailment Quantification + Hybrid POI

- What was the total curtailment for GJ01 in 2024, and what is the estimated
  financial impact using a wind tariff of INR 2.50/kWh and a solar tariff of
  INR 2.20/kWh?
- How does curtailment for GJ01 compare between June-August (monsoon, grid
  curtailment) and the rest of the year?
- For a hybrid plant where GJ01-WIND and GJ01-SOLAR share a 300 MW POI, how
  should curtailment be attributed between the two technologies when combined
  output exceeds the cap?
- Estimate the wake losses for GJ01-WIND at a wind speed of 9 m/s, wind
  direction of 270 degrees, and turbulence intensity of 0.15. What is the
  farm-level loss in kW and percent?
- Estimate the clear-sky AC energy yield for GJ01-SOLAR on 2024-07-15, and
  compare it to the actual generation recorded that day - how much of the gap
  could be curtailment vs. cloud cover?

## Skill 5: Automated MIS/DGR Reports

- Generate a daily generation report for GJ01 on 2024-06-15, covering both
  wind and solar, with PLF/CUF, availability, and any notable issues.
- Generate a weekly performance review for GJ01-WIND for 2024-07-01 to
  2024-07-07, including PLF, availability, downtime by category, and any
  turbines that need attention.
- Generate a monthly MIS report for GJ01 for July 2024: PLF, CUF, availability,
  downtime by category, curtailment, and a short narrative with
  recommendations.

## Wiki / domain knowledge

- What is the CERC convention for calculating PLF, and what does the
  8,766-hour figure represent?
- According to the SECI PPA template, how is CUF defined for a solar plant?
- What does the Lee & Fields (2021) loss waterfall taxonomy look like, and how
  does it map to IEC 61400-26 categories?

## Edge cases (fault tolerance / disclosure)

- What was the PLF for GJ01 in 2025? (outside the dataset's date range - the
  assistant should report that no data was found, not invent numbers)
- Run a SCADA QC check on turbine T099 for 2024. (turbine ID does not exist -
  checks how the assistant reports an empty/error result)
- Use only the r2 wiki for this: what is the SECI PPA's definition of a force
  majeure event? (tests `/wiki r2` / per-question scope override)
