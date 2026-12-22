-- Copyright (c) 2026 Eric Grynspan. All rights reserved.
{{ config(materialized='table') }}

-- Portable date spine: the same SQL runs on Snowflake (prod) and DuckDB (dev and CI).
with digits as (
    select 0 as d union all select 1 union all select 2 union all select 3 union all select 4
    union all select 5 union all select 6 union all select 7 union all select 8 union all select 9
),

numbers as (
    select o.d + 10 * t.d + 100 * h.d + 1000 * th.d as n
    from digits o
    cross join digits t
    cross join digits h
    cross join digits th
),

date_spine as (
    select cast({{ dbt.dateadd('day', 'n', "cast('2020-01-01' as date)") }} as date) as date_day
    from numbers
    where n < 3653  -- 2020-01-01 through 2029-12-31
)

select
    date_day,
    year(date_day)                  as year,
    month(date_day)                 as month,
    day(date_day)                   as day,
    quarter(date_day)               as quarter,
    dayofweek(date_day)             as day_of_week,
    left(dayname(date_day), 3)      as day_name,
    left(monthname(date_day), 3)    as month_name,
    case when dayofweek(date_day) in (0, 6) then true else false end as is_weekend,
    cast(year(date_day) as varchar) || '-' || lpad(cast(month(date_day) as varchar), 2, '0') as year_month
from date_spine
