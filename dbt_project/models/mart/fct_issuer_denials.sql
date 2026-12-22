-- Copyright (c) 2026 Eric Grynspan. All rights reserved.
{{ config(materialized='table') }}

-- CMS repeats each insurer's totals on every one of its plan rows. Collapse to one
-- row per insurer before any sum. DISTINCT, not MAX: if CMS ever publishes two totals
-- for one insurer, the unique test on issuer_id fails instead of a value being picked.
with issuers as (
    select distinct
        issuer_id,
        issuer_name,
        state,
        issuer_claims_received    as claims_received,
        issuer_claims_denied      as claims_denied,
        issuer_appeals_filed      as appeals_filed,
        issuer_appeals_overturned as appeals_overturned
    from {{ ref('stg_cms_plan_denials') }}
)

select
    *,
    round(1.0 * claims_denied / nullif(claims_received, 0), 4) as denial_rate
from issuers
where claims_received > 0
  and claims_denied is not null
