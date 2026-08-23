# Skills Implementation Readiness

## What This Document Is

This document translates the current Kagent MVP plan from an architecture proposal into an implementation-readiness checklist for the five proposed skills. It is not a product brief and it is not a sprint plan. Its purpose is to define what information must exist before engineering can implement each skill with domain credibility.

The current plan is sufficient to identify the five skills, their intended value, and the broad data surfaces they depend on. It is not yet sufficient as a complete implementation specification. Several domain rules, runtime inputs, thresholds, mappings, and output contracts are still implicit or deferred.

This document closes that gap by identifying:

- the cross-cutting specifications required by all skills
- the exact missing information for each skill
- the minimum artifacts that make a skill definition complete for implementation
- the acceptance criteria that prove a skill is ready to build and ready to test

## How To Use This Document

Use this document as the gating checklist before development begins. A skill should not be treated as implementation-ready until all items in its section are available and reviewed by both engineering and domain reviewers.

This document should be read together with the original plan, but it is intentionally more operational. It focuses on data contracts, business rules, interface definitions, runtime dependencies, edge cases, and validation requirements.

## Implementation-Ready Means

A skill definition is complete for implementation only when all of the following exist:

1. A precise business question statement.
2. A defined set of supported user questions and unsupported variants.
3. A fixed input contract with required fields, optional fields, units, granularity, and allowed null behavior.
4. A fixed output contract with field names, types, explanations, and evidence expectations.
5. The exact computation or reasoning method, including formulas, thresholds, ordering logic, and fallback logic.
6. The source-of-truth data tables, joins, filters, and time windows.
7. All external runtime inputs that are not stored in the DDH.
8. All business rules that vary by OEM, contract, state regulation, or customer configuration.
9. Synthetic test fixtures that exercise normal, edge, and failure cases.
10. Acceptance tests with expected outputs or scoring criteria.

If any of these are missing, the team can still build a prototype shell, but not a reliable implementation.

## Current Readiness Assessment

The current Kagent plan is:

- strong on skill intent
- adequate for architecture and sprint scoping
- partially adequate for prototyping
- not yet adequate for full implementation of all five skills

The main missing areas are not generic engineering details. They are domain-operational details that determine correctness: KPI formulas, contractual exclusions, OEM mappings, hybrid attribution rules, report templates, alert thresholds, and exact skill input and output schemas.

## Cross-Cutting Requirements Required For All Five Skills

These artifacts must exist before the five skills can be implemented consistently.

### 1. Canonical Skill Interface Contract

Each skill needs a formal interface definition.

Required details:

- skill name and version
- user intent patterns the skill handles
- required inputs
- optional inputs
- runtime configuration inputs
- output schema
- citation schema
- error schema
- confidence or quality signals if applicable

Minimum artifact:

- one versioned JSON schema or Pydantic model per skill for request and response

Without this:

- orchestration can be prototyped, but downstream integration, caching, testing, and UI rendering remain unstable

### 2. Canonical Units, Time Grain, and Asset Identity Model

All skills depend on consistent interpretation of time series and asset references.

Required details:

- time zone and daylight handling
- 10-minute interval conventions
- date boundary rules for daily, weekly, and monthly reporting
- turbine, farm, site, and POI identifiers
- handling of missing intervals and duplicate timestamps
- unit conventions for power, energy, wind speed, pressure, availability, and financial amounts

Minimum artifact:

- a shared data dictionary for DDH fields and reporting periods

Without this:

- two skills can produce contradictory answers from the same data

### 3. Business Rule Registry

The plan refers to business rules that are not yet explicit.

Required details:

- CERC KPI formulas
- CUF and PLF definitions
- contractual availability logic
- energy-based versus time-based availability rules
- curtailment definitions
- loss-category logic
- DSM and PPA calculation rules
- MIS and DGR aggregation rules

Minimum artifact:

- a versioned rules catalog with formula text, plain-language explanation, inputs, assumptions, and approving reviewer

Without this:

- the skills may be technically functional but domain-incorrect

### 4. Runtime Configuration Package

Several critical inputs are customer-specific and cannot be inferred from public knowledge.

Required details:

- OEM warranted power curves
- SCADA event-code-to-category mapping tables
- contractual exclusion lists
- plant configuration metadata
- POI limits and dispatch rules
- PPA commitments and penalty thresholds
- farm-specific technology mix and topology

Minimum artifact:

- one customer configuration bundle with versioned files and validation rules

Without this:

- Skills 2, 3, 4, and 5 cannot produce credible answers

### 5. Synthetic Test Scenario Pack

The plan talks about embedded patterns, but implementation requires explicit fixtures.

Required details:

- named test scenarios
- injected defects and their timestamps
- expected root causes
- expected KPI impact
- expected skill outputs or scoring bands
- negative cases and ambiguous cases

Minimum artifact:

- a scenario matrix mapping every demo question to specific synthetic rows, rule files, and expected outputs

Without this:

- testing remains subjective and demo-only

### 6. Skill Evidence and Citation Standard

Every skill is expected to be grounded and cited, but the citation format is not defined.

Required details:

- how a skill cites Vicki pages
- how a skill cites DDH query outputs
- how derived calculations are explained
- whether citations must be attached at statement level or section level

Minimum artifact:

- one response evidence schema shared across all skills

Without this:

- answers may be fluent but not auditable

### 7. Failure, Fallback, and Out-of-Scope Policy

Each skill needs explicit behavior when data or rules are incomplete.

Required details:

- missing required columns
- stale or absent runtime config
- conflicting business rules
- low-confidence attribution
- unsupported question types
- partial data windows

Minimum artifact:

- one error and fallback policy document consumed by all skill implementations

Without this:

- the system will fail inconsistently and be hard to trust in a live demo or production setting

## Skill-by-Skill Completeness Requirements

## Skill 1: SCADA QC + KPI Engine

### Skill 1 Purpose

This skill must convert raw operational data into trusted baseline KPIs and data-quality judgments. It is foundational because the other skills depend on its outputs or on the same cleaned inputs.

### Skill 1 Information Already Present

- intended questions: PLF, CUF, availability, specific yield, MTBF, MTTR
- broad data source: turbine performance and status data
- broad knowledge basis: IEC 61400-25, IEA Task 43, CERC conventions

### Skill 1 Missing Information

1. Exact KPI formulas are not frozen.
2. Null-handling and missing-interval rules are not defined.
3. Data-quality checks are not enumerated.
4. The source of truth for availability inside this skill versus Skill 3 is not separated.
5. Specific yield definition is not fully specified for wind, solar, and hybrid contexts.
6. MTBF and MTTR event-boundary definitions are not fixed.
7. The relationship between turbine-level outputs and farm-level rollups is not defined.

### Skill 1 Required Specification

Required formula definitions:

- PLF formula and denominator convention
- CUF formula and when it differs from PLF
- specific yield formula by technology type
- MTBF formula and what counts as a failure event
- MTTR formula and what counts as repair completion
- availability summary logic if surfaced here

Required QC checks:

- missing timestamp detection
- duplicate interval detection
- frozen sensor detection
- impossible value detection
- negative power and out-of-range wind-speed rules
- sensor drift or step-change rules if included
- flag severity levels and how they affect KPI inclusion or exclusion

Required I/O contract:

- inputs: asset scope, date range, time grain, technology filter, optional KPI list
- outputs: KPI values, trend deltas, QC flags, excluded-data summary, evidence references

Required edge-case rules:

- partial month calculations
- assets commissioned or decommissioned mid-period
- curtailment-excluded versus curtailment-included KPI views
- hybrid assets with mixed generation streams

### Skill 1 Acceptance Criteria

- same input window always returns the same KPI values
- QC flags explain why rows were excluded
- reviewer can trace each KPI to formula, data window, and source rows
- monthly and quarterly rollups reconcile with the 10-minute base data

## Skill 2: Power Curve Deviation Analysis

### Skill 2 Purpose

This skill must determine whether turbine output deviates materially from the expected power curve and quantify the operational impact.

### Skill 2 Information Already Present

- intended question: which turbines are deviating and by how much
- broad method: IEC 61400-12-1 method-of-bins with air-density correction
- critical runtime dependency: customer-supplied power curves

### Skill 2 Missing Information

1. Power-curve file format and validation rules are not defined.
2. Wind-speed bin size and minimum sample thresholds are not defined.
3. Air-density correction method is mentioned but not parameterized.
4. The threshold between normal variation and true underperformance is not defined.
5. Wake-loss, turbulence, curtailment, icing, and downtime exclusions are not explicitly handled.
6. The ranking metric for turbine deviation is not fixed.
7. The output must quantify energy loss, but the loss calculation method is not fully specified.

### Skill 2 Required Specification

Required runtime inputs:

- OEM or customer power-curve file schema
- turbine-to-curve mapping rules
- exclusion periods and exclusion codes

Required analytical rules:

- binning method and bin width
- minimum observations per bin
- acceptable turbulence and air-density conditions if filtered
- curve interpolation method
- deviation threshold logic for warning, high-risk, and critical states
- energy-loss estimation method and lookback period

Required output schema:

- turbine id
- observed versus expected output
- deviation percent
- estimated lost energy
- severity classification
- top likely contributors if inferable
- supporting evidence and caveats

Required edge-case rules:

- missing power curve
- multiple turbine models at one farm
- curtailed intervals that should not count as underperformance
- low-wind regimes where deviation should not trigger alerts

### Skill 2 Acceptance Criteria

- the skill can explain why a turbine was flagged
- excluded intervals are visible and reviewable
- the loss ranking is reproducible across repeated runs
- a domain reviewer agrees that injected yaw-misalignment and degradation scenarios are detected correctly

## Skill 3: Availability + Loss Attribution

### Skill 3 Purpose

This skill must calculate operational and contractual availability, map downtime into agreed categories, and attribute lost energy to the correct causes.

### Skill 3 Information Already Present

- intended questions: availability and why energy is being lost
- broad methodology: IEC 61400-26 plus loss-waterfall logic
- critical runtime dependency: customer-supplied event-code mapping

### Skill 3 Missing Information

1. The contractual availability formula is not defined for the target customer.
2. Event-code mappings are identified as required, but the schema and resolution rules are not defined.
3. Loss-category precedence is not specified when multiple causes overlap.
4. Lost-energy estimation method during outages is not fixed.
5. Scheduled maintenance and force-majeure treatment are not explicitly defined.
6. The relation between operational availability and contractual availability is not formalized.
7. Work-order and CMMS data expectations are not defined.

### Skill 3 Required Specification

Required runtime inputs:

- status-code mapping table
- contract exclusion list
- maintenance calendar or work-order feed if used

Required business rules:

- operational availability formula
- contractual availability formula
- time-based versus energy-based availability logic
- downtime category precedence rules
- overlapping-event resolution rules
- lost-energy estimation method during unavailable intervals

Required output schema:

- operational availability percent
- contractual availability percent
- downtime minutes by category
- lost energy by category
- top drivers of under-availability
- explicit exclusions applied
- evidence references

Required edge-case rules:

- missing or unmapped status codes
- overlapping outage windows
- outage with missing wind-speed data
- maintenance event without work-order id
- disagreement between SCADA status and CMMS event record

### Skill 3 Acceptance Criteria

- each excluded event can be traced to an explicit contract rule
- category totals reconcile to total downtime
- operational and contractual views are clearly separated
- a reviewer can validate the output from a manually checked outage sample

## Skill 4: Curtailment Quantification + Hybrid POI Attribution

### Skill 4 Purpose

This skill must detect curtailment, estimate the energy and financial impact, and for hybrid plants attribute the constrained output between wind and solar at the shared point of interconnection.

### Skill 4 Information Already Present

- intended questions: lost energy, financial impact, hybrid attribution
- broad methods mentioned: setpoint analysis, ramp-rate detection, counterfactual available-power estimation
- strategic differentiator: Continuum hybrid shared-POI use case

### Skill 4 Missing Information

1. The curtailment detection logic is named but not explicitly defined.
2. The financial impact formula is not defined.
3. The hybrid attribution methodology is named but not operationalized.
4. The synthetic data plan does not fully specify solar telemetry and shared-POI logic.
5. Dispatch instructions, grid orders, and setpoint data requirements are not defined.
6. The distinction between technical curtailment, economic curtailment, and grid curtailment is not formalized.
7. Counterfactual available generation methodology is not fixed.

### Skill 4 Required Specification

Required data inputs:

- plant-level and POI meter data
- wind and solar actual generation data
- irradiance and inverter data for solar if solar attribution is required
- curtailment command or setpoint signal if available
- grid dispatch instruction feed if available
- tariff or commercial rate inputs for financial impact

Required analytical rules:

- curtailment-event detection criteria
- event start and end conditions
- classification of curtailment type
- counterfactual generation estimation method
- POI constraint allocation method between wind and solar
- financial impact calculation method

Required output schema:

- curtailed energy by period
- curtailed energy by type
- attributed wind curtailment
- attributed solar curtailment
- estimated financial impact
- confidence or caveat statements where attribution is inferred
- evidence references

Required edge-case rules:

- no direct curtailment command available
- simultaneous low-resource and curtailment conditions
- incomplete solar telemetry
- POI export meter discrepancies
- storage or other co-located assets introduced later

### Skill 4 Acceptance Criteria

- the skill distinguishes curtailment from poor resource and equipment underperformance
- hybrid attribution reconciles to the total POI-constrained energy loss
- financial impact uses a documented tariff basis
- injected synthetic curtailment events are detected and classified correctly

## Skill 5: Automated MIS/DGR Report Generator

### Skill 5 Purpose

This skill must assemble operational results into recurring reports with the right KPI set, narrative structure, tables, charts, exceptions, and recommendations.

### Skill 5 Information Already Present

- intended outputs: daily generation report, weekly review, monthly MIS
- broad knowledge basis: Indian reporting standards, CERC and SECI formats
- dependency on all underlying domain models and supporting skills

### Skill 5 Missing Information

1. The exact report templates are not attached.
2. The required sections, chart types, and ordering are not defined.
3. The narrative-generation rules are not defined.
4. Approval and human-edit workflow is not specified.
5. Formatting rules for tables, units, dates, and comparisons are not frozen.
6. Distribution format is not defined: Markdown, PDF, Word, email body, or dashboard view.
7. Exception-handling rules are not defined when supporting skills disagree or return incomplete results.

### Skill 5 Required Specification

Required template artifacts:

- daily report template
- weekly report template
- monthly MIS template
- optional state- or customer-specific variants

Required content rules:

- mandatory KPI set by report type
- required charts and chart data sources
- comparison baselines: previous day, previous week, previous month, plan, contract, seasonal norm
- narrative style and evidence requirements
- recommendation rules and when recommendations should be suppressed

Required output contract:

- sectioned report schema
- machine-readable data payload for charts and tables
- final rendered format definition
- review status or draft/final state

Required edge-case rules:

- missing underlying skill output
- conflicting signals between availability and power-curve analysis
- partial reporting periods
- zero-generation days
- unsupported questions outside the template scope

### Skill 5 Acceptance Criteria

- the generated report matches an approved template
- every KPI and narrative claim is traceable to supporting data or skill outputs
- charts render from structured data, not free text
- a reviewer can compare generated output against a hand-built sample report and find no material omissions

## What Must Exist Before Engineering Starts

Before implementation begins, the team should produce the following concrete artifacts:

1. A request and response schema for each of the five skills.
2. A shared DDH data dictionary with units, null policy, and time-grain rules.
3. A versioned business-rules registry approved by domain reviewers.
4. A customer runtime configuration bundle schema.
5. A synthetic scenario pack with expected outputs for each demo question.
6. An evidence and citation schema shared across all skill responses.
7. A failure and fallback policy for missing data, missing config, and ambiguous attribution.
8. Approved report templates for MIS and DGR outputs.

## Definition Of Done For Skill Specification

A skill definition should be considered complete for implementation only when:

- engineering can code it without inventing domain rules
- domain reviewers can validate its logic without reading source code
- QA can write test cases with expected outputs
- the orchestrator can call the skill through a stable interface
- the UI can render the result through a stable response shape

If any of those are still dependent on interpretation, the skill spec is not complete.

## Practical Conclusion

The Kagent plan contains enough information to justify the five skills and begin architecture and scaffolding work. It does not yet contain enough detail to implement the skills correctly end to end.

The shortest path to implementation readiness is not more platform design. It is completion of the domain specification pack: formulas, mappings, runtime configs, synthetic fixtures, response schemas, and approved report templates.

Once those artifacts exist, the five-skill MVP becomes implementable in a controlled way. Without them, the team will end up inventing business logic during development, which is exactly where schedule slip and credibility risk enter.
