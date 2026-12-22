-- Copyright (c) 2026 Eric Grynspan. All rights reserved.
{{ config(materialized='view') }}

{% set counts = [
    'issuer_claims_received', 'issuer_claims_denied',
    'issuer_appeals_filed', 'issuer_appeals_overturned',
    'administrative', 'service_excluded', 'referral_required', 'member_not_covered',
    'medical_necessity', 'medical_necessity_behavioral', 'benefit_limit_reached',
    'investigational', 'other'
] %}

-- CMS markers ('**' small cell, 'N/A' new issuer) become null, never zero
select
    plan_id,
    issuer_id,
    issuer_name,
    state,
    plan_type,
    metal_level,
    {% for column in counts -%}
    try_cast({{ column }} as bigint) as {{ column }}{{ "," if not loop.last }}
    {% endfor %}
from {{ ref('cms_plan_denials') }}
