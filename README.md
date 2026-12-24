# Denied: Healthcare Claims Intelligence Pipeline

[![CI](https://github.com/ericg1212/healthcare-claims-pipeline/actions/workflows/ci.yml/badge.svg)](https://github.com/ericg1212/healthcare-claims-pipeline/actions/workflows/ci.yml) [![CodeQL](https://github.com/ericg1212/healthcare-claims-pipeline/actions/workflows/codeql.yml/badge.svg)](https://github.com/ericg1212/healthcare-claims-pipeline/actions/workflows/codeql.yml) [![dbt Docs](https://img.shields.io/badge/dbt%20Docs-live-D55E00?style=flat-square&logo=dbt&logoColor=white)](https://ericg1212.github.io/healthcare-claims-pipeline/) ![Source](https://img.shields.io/badge/source-CMS%20public%20data-009E73?style=flat-square) ![tests](https://img.shields.io/badge/tests-138-0072B2?style=flat-square) ![Python](https://img.shields.io/badge/Python-3.13-E69F00?style=flat-square&logo=python&logoColor=white) ![FHIR](https://img.shields.io/badge/FHIR-R4-D55E00?style=flat-square) ![Snowflake](https://img.shields.io/badge/Snowflake-warehouse-56B4E9?style=flat-square&logo=snowflake&logoColor=white) ![dbt](https://img.shields.io/badge/dbt-15%20models-D55E00?style=flat-square&logo=dbt&logoColor=white) ![Dagster](https://img.shields.io/badge/Dagster-orchestration-CC79A7?style=flat-square)

### At a glance

| | |
|:--|:--|
| **Problem** | CMS publishes every marketplace insurer's denial counts, but repeats insurer totals on each plan row. Sum the file as published and you get 54 billion claims. |
| **Result** | At the correct grain: **534M in-network claims, 83.9M denied (15.7%)**, across 135 insurers in 29 states. Administrative, referral and eligibility reasons make up 37% of reported denial reasons; medical necessity is 6.5%. |
| **Stack** | Python · dbt (15 models) · Snowflake · DuckDB · Dagster · HL7 FHIR R4 |
| **Verify** | 89 dbt + 49 pytest tests · published totals pinned by dbt tests · CI + CodeQL green · `make dbt-dev && make test` (local DuckDB, no Snowflake needed) |

**By [Eric B. Grynspan](https://www.linkedin.com/in/ericgrynspan/)** &nbsp;·&nbsp; [ericg1212.github.io](https://ericg1212.github.io/)

![Denied results: a 102x overcount removed, 534M in-network claims, 83.9M denied (15.7%); with the count fixed, the top 3 named reasons are administrative 18.1%, service excluded 15.4%, referral required 10.8%](docs/denied_panel.png)

## Architecture

```mermaid
%%{init: {"theme":"base","flowchart":{"curve":"basis","nodeSpacing":18,"rankSpacing":24,"padding":6,"diagramPadding":4},"themeVariables":{"fontFamily":"Segoe UI, Helvetica, Arial, sans-serif","fontSize":"13px","textColor":"#E8EEF6","primaryTextColor":"#E8EEF6","lineColor":"#8FA3BF","edgeLabelBackground":"#16263D","clusterBkg":"#0F1B2D","clusterBorder":"#33475F","titleColor":"#E8EEF6"}}}%%
flowchart LR
    classDef src fill:#16263D,stroke:#56B4E9,stroke-width:2px,color:#E8EEF6
    classDef proc fill:#16263D,stroke:#009E73,stroke-width:2px,color:#E8EEF6
    classDef ai fill:#16263D,stroke:#E69F00,stroke-width:2px,color:#E8EEF6
    classDef out fill:#16263D,stroke:#D55E00,stroke-width:2px,color:#E8EEF6
    classDef orch fill:#16263D,stroke:#8FA3BF,stroke-width:1.5px,stroke-dasharray:4 3,color:#E8EEF6
    G["CMS public use file<br/>pinned by SHA-256"] --> D
    A["Synthea FHIR R4"] --> B["Python parser<br/>OMOP CDM · Pydantic"]
    B --> C[("Snowflake RAW<br/>7 tables")]
    C --> D["dbt staging"]
    D --> E[("dbt marts<br/>fct_issuer_denials · fct_denials")]
    F["Dagster"] -.->|orchestrates| B & D & E

    class A,G src
    class B,C,D proc
    class E out
    class F orch
```

### How it works

**Denied turns CMS's [Transparency in Coverage file](https://www.cms.gov/marketplace/resources/data/public-use-files) into denial rates and reasons you can check.** `scripts/extract_cms_denials.py` downloads the plan year 2027 file, verifies its SHA-256 and writes a 3,717-plan seed. dbt types it, collapses it to one row per insurer, and tests every published number.

A second path runs patient-level claims: a FHIR R4 parser maps generated Synthea records to OMOP, and a rules seed assigns denial codes. It is built so a real remittance (835) feed can replace the seed with the mart SQL unchanged.

Both run on a laptop against DuckDB, with no cloud account.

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

---

## Findings: What 135 Insurers Reported to CMS

| Measure | Value |
|---|---|
| In-network claims received | 533,960,787 |
| In-network claims denied | 83,907,852 |
| **Denial rate** | **15.7%** |
| Middle half of insurers | 12.2% to 20.9% |
| Internal appeals overturned | 26.8% (64,636 of 241,328, across 117 insurers) |

### Grain is the whole problem

The file has one row per plan, but an insurer's totals repeat on every plan it sells. An insurer with 100 plans is counted 100 times.

| Method | Claims | Denial rate |
|---|---|---|
| Sum the file as published | 54.4 billion | 19.4% |
| **One row per insurer** | **534 million** | **15.7%** |

`fct_issuer_denials` uses `select distinct`, not `max()`. If CMS ever publishes two totals for one insurer, the `unique` test fails; `max()` would silently pick one.

### Reported reasons

| Reason | Reported | Share of reasons |
|---|---|---|
| Administrative | 15,675,997 | 18.1% |
| Service excluded | 13,325,954 | 15.4% |
| Referral required | 9,392,638 | 10.8% |
| Member not covered | 7,061,384 | 8.1% |
| Medical necessity, including behavioral health | 5,666,556 | 6.5% |
| Benefit limit reached | 5,035,141 | 5.8% |
| Investigational, experimental or cosmetic | 81,983 | 0.1% |
| Other (no category given) | 30,421,762 | 35.1% |

"Other" is CMS's catch-all: any reason not listed in another category. One insurer, Blue Cross Blue Shield of Texas, reports 30% of it.

**Insight:** referral and eligibility can be checked before a claim is sent, and together they are 18.9% of reported reasons, about three times medical necessity.

**Scope:** individual-market medical plans on HealthCare.gov exchanges, self-reported by insurers. Reasons are reported per plan and a claim can carry several, so shares are of reasons, not claims. One insurer reports a 96% denial rate; without it the overall rate is 15.6%.

---

## Design Decisions

| Decision | Why |
|---|---|
| **SHA-256 pin on the CMS file** | A silent republish stops the build instead of moving a published number; the trade-off is a manual update each year |
| **Markers become null, not zero** | CMS writes `**` for small cells and `N/A` for new insurers; zero would understate denials |
| **CMS file as a dbt seed** | 460 KB and yearly, so version control beats a load job; a daily feed would go to RAW |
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

| Layer | Technology | Role |
|-------|-----------|------|
| Denial data | CMS Transparency in Coverage, plan year 2027 | Insurer and plan denial counts |
| Claims data | Synthea 3.x (Java) | Generated HL7 FHIR R4 test population — no real PHI |
| Ingestion | Python 3.13 + Pydantic v2 | HL7 FHIR R4 parser, OMOP mapping, field selection |
| Storage | Snowflake | RAW, STAGING, MART schemas; TRANSFORMER role |
| Transformation | dbt 1.10 + dbt-snowflake | 15 models, 3 seeds, 89 tests |
| Orchestration | Dagster 1.13 | Multi-asset pipeline, full dependency graph |
| CI | GitHub Actions (SHA-pinned) | lint (flake8 + bandit + pip-audit), pytest, dbt build |
| Dev adapter | dbt-duckdb | Zero-cost local dev and CI — no Snowflake credits in CI |
| Security | TRANSFORMER role, SECURITY.md, Dependabot, secret scanning | Least-privilege, supply chain and credential protection |

---

## Data Model

### Staging layer (views — always fresh, zero storage)

`stg_cms_plan_denials` types the CMS file. Seven OMOP CDM staging views clean and type-coerce the RAW tables. The denial flag is derived at this layer: a claim is denied when `is_insured = true AND submitted_amount > 0 AND payment_amount = 0` and at least one line carries a price. Synthea writes pharmacy claims with no line price, so a $0 payment there says nothing about the payer's decision. `NO_INSURANCE` (Synthea self-pay) is explicitly excluded — a zero payment on an uninsured claim is patient responsibility, not a payer denial.

### Mart layer (tables — pre-computed for BI queries)

`fct_issuer_denials` holds one row per insurer and `fct_denial_reasons` one row per plan and reason. `fct_denials` applies CARC attribution from `seeds/denial_rules.csv` — adding a new denial rule requires one CSV row, no SQL changes. `fct_rwe_cohort` identifies the T2D+CKD cohort by joining `seeds/condition_codes.csv` against OMOP condition records — adding a new cohort definition requires adding rows to the seed, not editing model SQL. Both rule seeds externalize clinical knowledge from transformation logic.

### dbt tests

89 tests across 15 models: `not_null`, `unique`, `accepted_values`, `relationships`, plus three SQL tests that pin the published totals and hold denied at or below received. Every primary key, every foreign key, every categorical field is tested. The `accepted_values` test on `carc_code` (`'197'`, `'96'`, `'16'`) and `denial_type` (`'systematic'`, `'random'`) ensures CARC attribution logic never silently produces invalid output.

---

## Testing

```bash
make test
# pytest: 49 tests — parser, denial flag, loader rollback, CMS extract
make dbt-dev
# dbt build: 3 seeds, 15 models, 89 tests on DuckDB
```

pytest covers `extract_uuid`, `parse_datetime`, `hash_id`, `get_coding`, `is_insured`, and `derive_denial_flag` with parametrized inputs including boundary values, null handling, and malformed FHIR references.

---

## Project Structure

```
healthcare-claims-pipeline/
├── synthea_parser/      # FHIR → OMOP parser (6 resource types)
├── scripts/             # CMS extract, Snowflake bulk load, fixtures
├── dbt_project/         # 8 staging views + 7 mart tables · 3 seeds
├── dagster_pipelines/   # raw_claims_load multi_asset + dbt assets, one pipeline job
├── tests/               # 49 pytest tests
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
python scripts/load_to_snowflake.py --fhir-dir data/synthea_output/fhir
make dbt-snowflake               # run transformations
make dagster                     # localhost:3000 → healthcare_pipeline → Launch run
```

Dev mode — no Snowflake, no credits:

```bash
make dbt-dev    # identical SQL against local DuckDB
make test       # pytest
```

---

## Data Privacy Note

The CMS file holds insurer-level counts, no patient records. Patient-level claims are **Synthea test data** — 100% generated, zero real PHI. The parser does not extract names, SSNs or street addresses (state only). It does not de-identify: patient IDs are the Synthea UUIDs, and birth year, month and day are loaded to RAW and carried through staging; `dim_patient` keeps birth year and age bands. `synthea_parser/utils.py::hash_id` is a tested helper that is not wired into the load. Real patient data would need a de-identification step before the load. Snowflake access uses a least-privilege `TRANSFORMER` role — no `ACCOUNTADMIN` in the transformation path.

---

**Part of a three-project series:** [Cleared](https://github.com/ericg1212/agentic-rcm-pipeline) stops denials before submission · [Denied](https://github.com/ericg1212/healthcare-claims-pipeline) shows why claims get denied, from CMS data · [Trust but Verify](https://github.com/ericg1212/ai-healthcare-pipeline) governs the AI that touches the records.

## Author

**Eric B. Grynspan** — Data Engineer · Healthcare & Fintech

[![LinkedIn](https://img.shields.io/badge/LinkedIn-Eric%20Grynspan-0A66C2?style=flat-square)](https://www.linkedin.com/in/ericgrynspan/)

---

**More from Eric B. Grynspan** · Healthcare: [Cleared](https://github.com/ericg1212/agentic-rcm-pipeline) · **Denied** · [Trust but Verify](https://github.com/ericg1212/ai-healthcare-pipeline) · Finance: [Sharpe Premium](https://github.com/ericg1212/sharpe-premium-pipeline) · [ericg1212.github.io](https://ericg1212.github.io/)
