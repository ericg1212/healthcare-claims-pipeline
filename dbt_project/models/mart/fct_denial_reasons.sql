-- Copyright (c) 2026 Eric Grynspan. All rights reserved.
{{ config(materialized='table') }}

{% set reasons = [
    'administrative', 'service_excluded', 'referral_required', 'member_not_covered',
    'medical_necessity', 'medical_necessity_behavioral', 'benefit_limit_reached',
    'investigational', 'other'
] %}

-- One row per plan and reason. A claim can carry several reasons, so shares are
-- shares of reported reasons, not of denied claims.
{% for reason in reasons %}
select
    plan_id,
    issuer_id,
    state,
    '{{ reason }}' as denial_reason,
    {{ reason }}   as reported_count
from {{ ref('stg_cms_plan_denials') }}
where {{ reason }} is not null
{{ "union all" if not loop.last }}
{% endfor %}
