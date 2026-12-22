{% docs __overview__ %}
# Healthcare Claims Intelligence Pipeline

CMS denial data and FHIR R4 claims → dbt → Dagster. Three outputs from one project:

- **Denials** — `fct_issuer_denials`, `fct_denial_reasons`: what 135 marketplace insurers reported to CMS, 534M in-network claims at a 15.7% denial rate

- **RCM** — `fct_denials`: rule-based CARC attribution on FHIR claims; rules live in a seed, ready for a real 835 feed
- **RWE** — `fct_rwe_cohort`: T2D+CKD metformin utilization cohort, defined entirely by seed rows

**Structure:** 8 staging views → 7 mart tables · 3 seeds (`cms_plan_denials`, `denial_rules`, `condition_codes`) · 89 tests.

Start with `fct_issuer_denials` in the mart layer — the lineage graph traces every column back to its source.

[Repository](https://github.com/ericg1212/healthcare-claims-pipeline) · by [Eric Grynspan](https://www.linkedin.com/in/ericgrynspan/)
{% enddocs %}
