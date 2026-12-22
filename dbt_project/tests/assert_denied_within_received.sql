select issuer_id, claims_received, claims_denied
from {{ ref('fct_issuer_denials') }}
where claims_denied > claims_received
   or claims_denied < 0
