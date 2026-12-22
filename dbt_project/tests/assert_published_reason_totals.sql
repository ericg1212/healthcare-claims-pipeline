-- Reason counts behind the README table
with expected as (
    select 'administrative' as denial_reason, 15675997 as total
    union all select 'referral_required', 9392638
    union all select 'member_not_covered', 7061384
    union all select 'service_excluded', 13325954
    union all select 'benefit_limit_reached', 5035141
    union all select 'medical_necessity', 5485996
    union all select 'medical_necessity_behavioral', 180560
    union all select 'investigational', 81983
    union all select 'other', 30421762
),

actual as (
    select denial_reason, sum(reported_count) as total
    from {{ ref('fct_denial_reasons') }}
    group by denial_reason
)

select e.denial_reason, e.total as expected_total, a.total as actual_total
from expected e
full outer join actual a on e.denial_reason = a.denial_reason
where a.total is null or e.total is null or a.total != e.total
