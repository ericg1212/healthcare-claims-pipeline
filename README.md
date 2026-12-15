# Denied: Healthcare Claims Intelligence Pipeline

[![CI](https://github.com/ericg1212/healthcare-claims-pipeline/actions/workflows/ci.yml/badge.svg)](https://github.com/ericg1212/healthcare-claims-pipeline/actions/workflows/ci.yml) [![CodeQL](https://github.com/ericg1212/healthcare-claims-pipeline/actions/workflows/codeql.yml/badge.svg)](https://github.com/ericg1212/healthcare-claims-pipeline/actions/workflows/codeql.yml) [![dbt Docs](https://img.shields.io/badge/dbt%20Docs-live-FF694B?style=flat-square)](https://ericg1212.github.io/healthcare-claims-pipeline/) ![Systematic denied](https://img.shields.io/badge/Systematic%20denied-%241.2M%2B-22c55e?style=flat-square) ![tests](https://img.shields.io/badge/tests-113-0072B2?style=flat-square) ![Python](https://img.shields.io/badge/Python-3.13-3B4656?style=flat-square) ![FHIR](https://img.shields.io/badge/FHIR-R4-3B4656?style=flat-square) ![Snowflake](https://img.shields.io/badge/Snowflake-warehouse-3B4656?style=flat-square) ![dbt](https://img.shields.io/badge/dbt-12%20models-3B4656?style=flat-square) ![Dagster](https://img.shields.io/badge/Dagster-orchestration-3B4656?style=flat-square)

### At a glance

| | |
|:--|:--|
| **Problem** | Denials get reworked one at a time, with no view of which share a fixable cause. |
| **Result** | 495K claims, 51.9% denied: ~27.6K systematic denials ($1.2M+ denied amount, defined upstream fix) separated from 229K in the default CARC 16 bucket. CMS-modeled data. |
| **Stack** | HL7 FHIR R4 · Python · Snowflake · dbt (12 models) · Dagster |
| **Verify** | 73 dbt + 40 pytest tests · CI + CodeQL green · `make dbt-dev && make test` (local DuckDB, no Snowflake needed) |

**By [Eric B. Grynspan](https://www.linkedin.com/in/ericgrynspan/)** &nbsp;·&nbsp; [ericg1212.github.io](https://ericg1212.github.io/)

![Results at a glance](docs/denied_results.png)

---

**Part of a three-project series:** [Cleared](https://github.com/ericg1212/agentic-rcm-pipeline) stops denials before submission · [Denied](https://github.com/ericg1212/healthcare-claims-pipeline) finds which past denials are fixable · [Trust but Verify](https://github.com/ericg1212/ai-healthcare-pipeline) governs the AI that touches the records.

---

**Denied sorts 257K denied claims into the two queues that need different fixes: ~27.6K systematic denials with a defined upstream fix ($1.2M+ in denied amount) and 229K in the default CARC 16 bucket.** It runs on 495K Synthea FHIR R4 claims through Snowflake, dbt, and Dagster, with correctness held by 73 dbt tests and 40 pytest tests in CI. The same claims also feed a real-world-evidence cohort of 104 patients. The full pipeline also runs on a laptop against local DuckDB — no cloud account, no credits.

CMS-0057-F mandates that payers respond to prior authorization requests within 72 hours for urgent cases and 7 days for standard — creating immediate downstream pressure on providers to submit complete, well-documented claims or face accelerating denial rates. CARC 197 (prior-auth gaps) is exactly the category this regulation targets.

---

## Architecture

```mermaid
%%{init: {"theme":"base","flowchart":{"curve":"basis","nodeSpacing":18,"rankSpacing":24,"padding":6,"diagramPadding":4},"themeVariables":{"fontFamily":"Segoe UI, Helvetica, Arial, sans-serif","fontSize":"13px","textColor":"#E8EEF6","primaryTextColor":"#E8EEF6","lineColor":"#8FA3BF","edgeLabelBackground":"#16263D","clusterBkg":"#0F1B2D","clusterBorder":"#33475F","titleColor":"#E8EEF6"}}}%%
flowchart TB
    classDef src fill:#16263D,stroke:#56B4E9,stroke-width:2px,color:#E8EEF6
    classDef proc fill:#16263D,stroke:#009E73,stroke-width:2px,color:#E8EEF6
    classDef ai fill:#16263D,stroke:#E69F00,stroke-width:2px,color:#E8EEF6
    classDef out fill:#16263D,stroke:#D55E00,stroke-width:2px,color:#E8EEF6
    classDef orch fill:#16263D,stroke:#8FA3BF,stroke-width:1.5px,stroke-dasharray:4 3,color:#E8EEF6
    A["Synthea FHIR R4<br/>2,000 patients"] --> B["Python parser<br/>OMOP CDM · Pydantic"]
    B --> C[("Snowflake RAW<br/>7 tables")]
    C --> D["dbt staging<br/>denial flags"]
    D --> E[("dbt marts<br/>fct_denials · fct_rwe_cohort")]
    F["Dagster"] -.->|orchestrates| B & D & E

    class A src
    class B,C,D proc
    class E out
    class F orch
```

![Denied pipeline flow: ingest, warehouse, transform, root cause](docs/pipeline_flow.png)

### FHIR Resource Mapping

| FHIR Resource | OMOP CDM Target |
|---|---|
| Patient | PERSON |
| Encounter | VISIT_OCCURRENCE |
| Condition | CONDITION_OCCURRENCE (ICD-10 + SNOMED) |
| MedicationRequest | DRUG_EXPOSURE (RxNorm) |
| ExplanationOfBenefit | CLAIM_HEADER + CLAIM_LINE |
| Coverage | PAYER_PLAN_PERIOD |

Pydantic v2 validation runs at the FHIR parser boundary before any data reaches Snowflake.

### Dagster Asset Graph

---

## Findings: 495,412 Claims, 51.9% Denial Rate, $1.2M+ in Systematic Denials

CARC 197 and 96 are systematic denials — prior-auth and formulary gaps, each with a single upstream fix. CARC 16 (89.3%) is the default bucket: every denial that matches neither rule.

> **How codes are assigned:** Synthea generates no CARC codes. `seeds/denial_rules.csv` assigns 197 (telehealth consultation) and 96 (Medicaid pharmacy); every other denied claim defaults to 16. The split shows the classification logic, not observed payer reasons.

| Queue | CARC | Denial Reason | Claim Count | Share of Denials |
|-------|------|---------------|-------------|-----------------|
| Telehealth prior-auth | 197 | Prior authorization / precertification absent | 3,700 | 1.4% |
| Medicaid pharmacy formulary | 96 | Non-covered charge — drug not on Medicaid formulary | 23,900 | 9.3% |
| Default (no rule match) | 16 | Claim lacks information to adjudicate | 229,400 | 89.3% |
| **Total denied** | | | **257,000** | **51.9% denial rate** |

**Insight:** CARC 197 and 96 together represent ~27,600 systematic denials — claims where the denial pattern is deterministic and the fix is upstream of submission, not in the claim itself. The pipeline classifies every denial into one of these two work queues at the CARC level. The systematic claims carry **$1.2M+ in denied amount** (`sum(denied_amount)` in `fct_denials` where `denial_type = 'systematic'`; denied amount = submitted minus paid). That is an upper bound on what an upstream fix could recover in this test data, not realized revenue.

> **On the 51.9% denial rate:** Real-world rates run 5–15%. The elevated figure reflects Synthea's broad payer simulation across Medicaid, commercial, and self-pay — a simulation artifact. The CARC attribution methodology applies identically at production volumes.

---

## Two Different Problems, Two Different Fixes

257,000 denials aren't one problem. CARC 197 and 96 are systematic — same trigger, same code, deterministic upstream fix. CARC 16 at 89% is the default bucket, so it needs real remittance (835) reason codes before any root-cause call.

| CARC | Type | Root Cause | Fix |
|------|------|------------|-----|
| 197 | Systematic | PA reference number absent on telehealth claims | Enforce PA number as required field at claim submission |
| 96 | Systematic | Medicaid formulary conflict caught at adjudication instead of prescribing | Move formulary check upstream to point of prescribing |
| 16 | Default | Catch-all for unmatched denials; typical causes include missing notes, wrong modifiers, credentialing mismatches | Submission quality audit to identify dominant subtype; workflow fix at encounter close |

**Typical CARC 16 causes to check against real remittance data (not observed in this dataset):**

| Root Cause | Mitigation |
|------------|------------|
| Missing PA reference on authorized claims | PA number required field at claim creation |
| Missing medical necessity documentation | Enforce note completion at encounter close before billing |
| Incorrect CPT modifiers (e.g., -95 absent on telehealth) | Automated modifier scrub at claim creation |
| Missing referring provider NPI / referral docs | Referral ID required in visit record, linked to scheduling |
| Rendering provider credentialing mismatch | Real-time payer roster check; 90/60/30-day re-credentialing alerts |

---

## RWE: Same Data, Second Question

The same OMOP layer answers a second question without rebuilding the pipeline: are the right patients getting the right drugs? ADA guidelines name metformin first-line for T2D, but CKD complicates dosing at eGFR thresholds — a clinically significant gap where underprescription is common.

**T2D + CKD Metformin Utilization (104-patient cohort)**

| Metric | Value |
|--------|-------|
| Cohort size (T2D + CKD) | 104 patients |
| On metformin | 57 (54.8%) |
| Not on metformin | 47 (45.2%) |

A 45.2% gap on a 104-patient Synthea cohort is descriptive only: it shows the query works, not a clinical prevalence. It is a meaningful signal, not a concluded finding — the starting point for stratification by CKD stage, eGFR band, payer, and age. Adding a new cohort requires one row in `seeds/condition_codes.csv`, no SQL changes.

---

## Design Decisions

| Decision | Why |
|---|---|
| **OMOP CDM** | FDA/NIH/OHDSI standard — the RWE methodology reproduces against any OMOP dataset, not just this pipeline |
| **Seed-based CARC attribution** | Synthea emits FHIR, not X12 835 remittances — attribution rules live in a seed CSV; a real 835 feed replaces the seed, mart SQL unchanged |
| **Externalized condition codes** | A new RWE cohort is a seed row, not a model rewrite — clinical knowledge stays out of SQL |
| **DuckDB for dev + CI** | Identical SQL dialect locally and in GitHub Actions at zero cost — no Snowflake credits in CI |
| **Pydantic at the parser boundary** | Malformed FHIR raises at parse time, not silently downstream in the mart layer |
| **`TRANSFORMER` role** | Least-privilege — dbt never touches `ACCOUNTADMIN`; the required pattern in HIPAA-adjacent environments |
| **Dagster over Airflow** | Software-defined assets describe data lineage, not just execution order — asset-level re-runs, native lineage graph |
| **No intermediate dbt layer** | Staging views share no business logic — an intermediate layer adds materialization cost with no clarity gain |
| **RxNorm IDs for metformin** | `LIKE '%metformin%'` false-positives on combination therapies; concept IDs are exact and reproducible |

---

## Stack

[![Release](https://img.shields.io/github/v/release/ericg1212/healthcare-claims-pipeline?style=flat-square)](https://github.com/ericg1212/healthcare-claims-pipeline/releases) ![HL7 FHIR](https://img.shields.io/badge/HL7%20FHIR-R4-E8670A?style=flat-square) ![Python](https://img.shields.io/badge/Python-3.13-3776AB?style=flat-square&logo=python&logoColor=white) ![Snowflake](https://img.shields.io/badge/Snowflake-29B5E8?style=flat-square&logo=snowflake&logoColor=white) ![dbt](https://img.shields.io/badge/dbt-1.10-FF694B?style=flat-square) ![Dagster](https://img.shields.io/badge/Dagster-1.13-4F4FE6?style=flat-square)

| Layer | Technology | Role |
|-------|-----------|------|
| Data generation | Synthea 3.x (Java) | Generated HL7 FHIR R4 test population — no real PHI |
| Ingestion | Python 3.13 + Pydantic v2 | HL7 FHIR R4 parser, OMOP mapping, field selection |
| Storage | Snowflake | RAW, STAGING, MART schemas; TRANSFORMER role |
| Transformation | dbt 1.10 + dbt-snowflake | 12 models, 2 seeds, 73 tests |
| Orchestration | Dagster 1.13 | Multi-asset pipeline, full dependency graph |
| CI | GitHub Actions (SHA-pinned) | lint (flake8 + bandit + pip-audit), pytest, dbt compile |
| Dev adapter | dbt-duckdb | Zero-cost local dev and CI — no Snowflake credits in CI |
| Security | TRANSFORMER role, SECURITY.md, Dependabot, secret scanning | Least-privilege, supply chain and credential protection |

---

## Data Model

### Staging layer (views — always fresh, zero storage)

Seven OMOP CDM staging views clean and type-coerce the RAW tables. The denial flag is derived at this layer: a claim is denied when `is_insured = true AND submitted_amount > 0 AND payment_amount = 0`. `NO_INSURANCE` (Synthea self-pay) is explicitly excluded — a zero payment on an uninsured claim is patient responsibility, not a payer denial.

### Mart layer (tables — pre-computed for BI queries)

`fct_denials` applies CARC attribution from `seeds/denial_rules.csv` — adding a new denial rule requires one CSV row, no SQL changes. `fct_rwe_cohort` identifies the T2D+CKD cohort by joining `seeds/condition_codes.csv` against OMOP condition records — adding a new cohort definition requires adding rows to the seed, not editing model SQL. Both seeds externalize clinical knowledge from transformation logic.

### dbt tests

73 tests across 12 models: `not_null`, `unique`, `accepted_values`, `relationships`. Every primary key, every foreign key, every categorical field is tested. The `accepted_values` test on `carc_code` (`'197'`, `'96'`, `'16'`) and `denial_type` (`'systematic'`, `'random'`) ensures CARC attribution logic never silently produces invalid output.

---

## Testing

```bash
make test
# pytest: 40 tests — parser utilities, edge cases, denial flag derivation
# dbt compile: validates all 12 models + 2 seeds resolve without errors
```

pytest covers `extract_uuid`, `parse_datetime`, `hash_id`, `get_coding`, `is_insured`, and `derive_denial_flag` with parametrized inputs including boundary values, null handling, and malformed FHIR references.

---

## Project Structure

```
healthcare-claims-pipeline/
├── synthea_parser/      # FHIR → OMOP parser (6 resource types)
├── scripts/             # Snowflake bulk load, fixtures, connection factory
├── dbt_project/         # 7 staging views + 5 mart tables · 2 externalized seeds
├── dagster_pipelines/   # raw_claims_load multi_asset + dbt assets, one pipeline job
├── tests/               # 40 pytest tests — parser utils, edge cases
└── Makefile             # generate, load-snowflake, dbt-snowflake, dagster, test
```

---

## Quickstart

Requires Python 3.13, Java 17+ (Synthea), and a Snowflake account with a `TRANSFORMER` role (`SYNTHEA` JAR path configurable in the Makefile).

```bash
cp .env.example .env             # SNOWFLAKE_ACCOUNT, SNOWFLAKE_USER, SNOWFLAKE_PASSWORD
pip install -r requirements.txt
make generate                    # 2,000-patient FHIR population
make load-snowflake              # schema + fixture load (first time only)
python scripts/load_to_snowflake.py --fhir-dir data/synthea_output
make dbt-snowflake               # run transformations
make dagster                     # localhost:3000 → healthcare_pipeline → Launch run
```

Dev mode — no Snowflake, no credits:

```bash
make dbt-dev    # identical SQL against local DuckDB
make test       # pytest + dbt compile
```

---

## Data Privacy Note

This pipeline uses **Synthea test data** — 100% generated, zero real PHI. The parser does not extract names, SSNs or street addresses (state only). It does not de-identify: patient IDs are the Synthea UUIDs, and birth year, month and day are loaded to RAW and carried through staging; `dim_patient` keeps birth year and age bands. `synthea_parser/utils.py::hash_id` is a tested helper that is not wired into the load. Real patient data would need a de-identification step before the load. Snowflake access uses a least-privilege `TRANSFORMER` role — no `ACCOUNTADMIN` in the transformation path.

---

## Author

**Eric B. Grynspan** — Data Engineer · Healthcare & Fintech

[![LinkedIn](https://img.shields.io/badge/LinkedIn-Eric%20Grynspan-0A66C2?style=flat-square)](https://www.linkedin.com/in/ericgrynspan/)

---

**More from Eric B. Grynspan** · Healthcare: [Cleared](https://github.com/ericg1212/agentic-rcm-pipeline) · **Denied** · [Trust but Verify](https://github.com/ericg1212/ai-healthcare-pipeline) · Finance: [Sharpe Premium](https://github.com/ericg1212/sharpe-premium-pipeline) · [ericg1212.github.io](https://ericg1212.github.io/)
