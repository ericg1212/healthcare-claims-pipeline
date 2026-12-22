-- Every headline number in the README. Fails if the data or the grain moves.
with actual as (
    select
        count(*)                as issuers,
        count(distinct state)   as states,
        sum(claims_received)    as received,
        sum(claims_denied)      as denied,
        sum(case when appeals_filed is not null and appeals_overturned is not null then appeals_filed end)      as appeals_filed,
        sum(case when appeals_filed is not null and appeals_overturned is not null then appeals_overturned end) as appeals_overturned
    from {{ ref('fct_issuer_denials') }}
)

select *
from actual
where issuers != 135
   or states != 29
   or received != 533960787
   or denied != 83907852
   or appeals_filed != 241328
   or appeals_overturned != 64636
