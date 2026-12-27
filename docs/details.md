# Denied: technical details

Supporting detail for the [main README](../README.md).

## Stack

| Layer | Technology | Role |
|-------|-----------|------|
| Denial data | CMS Transparency in Coverage, plan year 2027 | Insurer and plan denial counts |
| Claims data | Synthea 3.x (Java) | Generated HL7 FHIR R4 test population — no real PHI |
| Ingestion | Python 3.13 + Pydantic v2 | HL7 FHIR R4 parser, OMOP mapping, field selection |
| Storage | Snowflake | RAW, STAGING, MART schemas; TRANSFORMER role |
| Transformation | dbt 1.12 + dbt-snowflake (CI installs the same pinned version) | 15 models, 3 seeds, 89 tests |
| Orchestration | Dagster 1.13 | Multi-asset pipeline, full dependency graph |
| CI | GitHub Actions (SHA-pinned) | lint (flake8 + bandit + pip-audit), pytest, dbt build |
| Dev adapter | dbt-duckdb | Zero-cost local dev and CI — no Snowflake credits in CI |
| Security | TRANSFORMER role, SECURITY.md, Dependabot, secret scanning | Least-privilege, supply chain and credential protection |

## Data Model

### Staging layer (views — always fresh, zero storage)

`stg_cms_plan_denials` types the CMS file. Seven OMOP CDM staging views clean and type-coerce the RAW tables. The denial flag is derived at this layer: a claim is denied when `is_insured = true AND submitted_amount > 0 AND payment_amount = 0` and at least one line carries a price. Synthea writes pharmacy claims with no line price, so a $0 payment there says nothing about the payer's decision. `NO_INSURANCE` (Synthea self-pay) is explicitly excluded — a zero payment on an uninsured claim is patient responsibility, not a payer denial.

### Mart layer (tables — pre-computed for BI queries)

`fct_issuer_denials` holds one row per insurer and `fct_denial_reasons` one row per plan and reason. `fct_denials` applies CARC attribution from `seeds/denial_rules.csv` — a new denial rule is one CSV row (a new code also goes in the `accepted_values` test). `fct_rwe_cohort` identifies the T2D+CKD cohort by joining `seeds/condition_codes.csv` against OMOP condition records — adding a new cohort definition requires adding rows to the seed, not editing model SQL. Both rule seeds externalize clinical knowledge from transformation logic.

### dbt tests

89 tests across 15 models: `not_null`, `unique`, `accepted_values`, `relationships`, plus three SQL tests that pin the published totals and hold denied at or below received. Every single-column primary key is tested for nulls and duplicates. The `accepted_values` test on `carc_code` (`'197'`, `'96'`, `'16'`) and `denial_type` (`'systematic'`, `'random'`) ensures CARC attribution logic never silently produces invalid output.

## FHIR Resource Mapping

| FHIR Resource | OMOP CDM Target |
|---|---|
| Patient | PERSON |
| Encounter | VISIT_OCCURRENCE |
| Condition | CONDITION_OCCURRENCE (ICD-10 + SNOMED) |
| MedicationRequest | DRUG_EXPOSURE (RxNorm) |
| ExplanationOfBenefit | CLAIM_HEADER + CLAIM_LINE |
| Coverage | PAYER_PLAN_PERIOD |

Pydantic v2 validation runs at the FHIR parser boundary before any data reaches Snowflake.

## More design decisions

| Decision | Why |
|---|---|
| **OMOP CDM** | FDA/NIH/OHDSI standard — the RWE methodology reproduces against any OMOP dataset, not just this pipeline |
| **Seed-based CARC attribution** | Synthea emits FHIR, not X12 835 remittances — attribution rules live in a seed CSV; a real 835 feed carries its own codes and would replace this rules step |
| **Externalized condition codes** | A new RWE cohort is a seed row, not a model rewrite — clinical knowledge stays out of SQL |
| **Pydantic at the parser boundary** | A malformed resource is rejected, logged and counted at parse time, so it never reaches the marts; if more than 1% of files or resources are unreadable, the load rolls back and keeps the previous data |
| **`TRANSFORMER` role** | Least-privilege — dbt never touches `ACCOUNTADMIN`; the required pattern in HIPAA-adjacent environments |
| **No intermediate dbt layer** | Staging views share no business logic — an intermediate layer adds materialization cost with no clarity gain |
| **RxNorm IDs for metformin** | `LIKE '%metformin%'` false-positives on combination therapies; concept IDs are exact and reproducible |

## Testing

```bash
make test
# pytest: 49 tests — parser, denial flag, loader rollback, CMS extract
make dbt-dev
# dbt build: 3 seeds, 15 models, 89 tests on DuckDB
```

pytest covers `extract_uuid`, `parse_datetime`, `hash_id`, `get_coding`, `is_insured`, and `derive_denial_flag` with parametrized inputs including boundary values, null handling, and malformed FHIR references.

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

## Full setup on Snowflake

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

## Data Privacy Note

The CMS file holds insurer-level counts, no patient records. Patient-level claims are **Synthea test data** — 100% generated, zero real PHI. The parser does not extract names, SSNs or street addresses (state only). It does not de-identify: patient IDs are the Synthea UUIDs, and birth year, month and day are loaded to RAW and carried through staging; `dim_patient` keeps birth year and age bands. `synthea_parser/utils.py::hash_id` is a tested helper that is not wired into the load. Real patient data would need a de-identification step before the load. Snowflake access uses a least-privilege `TRANSFORMER` role — no `ACCOUNTADMIN` in the transformation path.
