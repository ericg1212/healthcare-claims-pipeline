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
%%{init: {"theme":"base","fontFamily":"Segoe UI, Helvetica, Arial, sans-serif","flowchart":{"curve":"linear","nodeSpacing":22,"rankSpacing":30,"padding":8,"diagramPadding":4,"wrappingWidth":300},"themeVariables":{"fontFamily":"Segoe UI, Helvetica, Arial, sans-serif","fontSize":"13px","textColor":"#E8EEF6","primaryTextColor":"#E8EEF6","lineColor":"#8FA3BF","edgeLabelBackground":"#16263D","clusterBkg":"#0F1B2D","clusterBorder":"#33475F","titleColor":"#E8EEF6"}}}%%
flowchart TB
    classDef src fill:#16263D,stroke:#56B4E9,stroke-width:2px,color:#E8EEF6
    classDef proc fill:#16263D,stroke:#009E73,stroke-width:2px,color:#E8EEF6
    classDef gate fill:#16263D,stroke:#E69F00,stroke-width:2px,color:#E8EEF6
    classDef key fill:#E69F00,stroke:#E69F00,stroke-width:2px,color:#0F1B2D
    classDef out fill:#16263D,stroke:#D55E00,stroke-width:2px,color:#E8EEF6
    classDef orch fill:#16263D,stroke:#8FA3BF,stroke-width:1.5px,stroke-dasharray:4 3,color:#E8EEF6
    G["CMS public use file<br/>real denial data"] --> H["SHA-256 gate<br/>stops if file changed"] --> Z[("dbt seed, 3,717 plans<br/>versioned in Git")]
    A["Synthea FHIR R4<br/>generated test claims"] --> B["Python parser<br/>FHIR to OMOP standard"] --> C[("Snowflake RAW, 7 tables<br/>patient-level claims")]
    Z --> S["dbt staging, 8 views<br/>two paths, never mixed"]
    C --> S
    S --> K["<b>One row per insurer</b><br/>54.4B down to 534M"] --> T{{"89 dbt tests<br/>published totals pinned"}}
    S --> D["Claim marts<br/>denials + patient cohort"] --> T
    T --> R["<b>15.7% denied</b><br/>CMS data only, 135 insurers"]

    class G,A src
    class B,C,Z,S,D proc
    class H,T gate
    class K key
    class R out
```

### How it works

**Denied turns CMS's [Transparency in Coverage file](https://www.cms.gov/marketplace/resources/data/public-use-files) into denial rates and reasons you can check.** `scripts/extract_cms_denials.py` downloads the plan year 2027 file, verifies its SHA-256 and writes a 3,717-plan seed. dbt types it, collapses it to one row per insurer, and pins the published totals with tests.

A second path runs patient-level claims: a FHIR R4 parser maps generated Synthea records to OMOP, and a rules seed assigns denial codes. The rules stand in for the denial codes a real remittance (835) feed would carry on each claim. None of this path feeds the CMS numbers below.

Both run on a laptop against DuckDB with no cloud account; there the second path uses a small sample. The CMS models have been built on DuckDB so far; the Snowflake target is configured but has not run them yet.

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

**Scope:** individual-market medical plans on HealthCare.gov exchanges, self-reported by insurers. An insurer is one CMS issuer ID, so a company with several IDs counts more than once (135 IDs, 112 company names). Another 17 issuer IDs in the file have no usable claim counts and are left out. Counts that CMS masks are also left out. Reasons are reported per plan and a claim can carry several, so shares are of reasons, not claims. One insurer reports a 96% denial rate; without it the overall rate is 15.6%.

---

## Design Decisions

| Decision | Why |
|---|---|
| **SHA-256 pin on the CMS file** | A silent republish stops the extract instead of moving a published number; the trade-off is a manual update each year |
| **Markers become null, not zero** | CMS writes `**` for small cells and `N/A` for new insurers; zero would understate denials |
| **CMS file as a dbt seed** | 460 KB and yearly, so version control beats a load job; a daily feed would go to RAW |
| **DuckDB for dev + CI** | The same dbt models build locally and in GitHub Actions at zero cost — no Snowflake credits in CI |
| **Dagster over Airflow** | Software-defined assets describe data lineage, not just execution order — asset-level re-runs, native lineage graph |

---

## Quickstart

Runs locally on DuckDB with Python 3.13, no Snowflake account needed:

```bash
make install
make dbt-dev    # 3 seeds, 15 models, 89 dbt tests
make test       # 49 pytest tests
```

Snowflake setup is in [docs/details.md](docs/details.md#full-setup-on-snowflake).

---

## More detail

[docs/details.md](docs/details.md) has the full stack, data model, FHIR mapping, tests, project layout, Snowflake setup, data privacy note and seven more design decisions.

The CMS file holds insurer-level counts, no patient records. The patient-level path runs on Synthea test data, so no real PHI is involved.

---

**Part of a three-project series:** [Cleared](https://github.com/ericg1212/agentic-rcm-pipeline) is built to catch likely denials before submission · [Denied](https://github.com/ericg1212/healthcare-claims-pipeline) shows why claims get denied, from CMS data · [Trust but Verify](https://github.com/ericg1212/ai-healthcare-pipeline) governs the AI that touches the records.

## Author

**Eric B. Grynspan** — Data Engineer · Healthcare & Fintech

[![LinkedIn](https://img.shields.io/badge/LinkedIn-Eric%20Grynspan-0A66C2?style=flat-square)](https://www.linkedin.com/in/ericgrynspan/)

---

**More from Eric B. Grynspan** · Healthcare: [Cleared](https://github.com/ericg1212/agentic-rcm-pipeline) · **Denied** · [Trust but Verify](https://github.com/ericg1212/ai-healthcare-pipeline) · Finance: [Sharpe Premium](https://github.com/ericg1212/sharpe-premium-pipeline) · [ericg1212.github.io](https://ericg1212.github.io/)
