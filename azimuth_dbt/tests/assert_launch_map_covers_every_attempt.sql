-- The map must hold every orbital attempt with a known outcome, once each,
-- and every place must have a position. Any row returned is a failure.

select 'attempts differ' as problem, m.n as map_value, c.n as expected
from (select sum(attempts) as n from {{ ref('mart_launch_map') }}) m
cross join (select sum(attempts) as n from {{ ref('mart_cadence_yearly') }}) c
where m.n <> c.n

union all

select concat('no position: ', place_name), 0, 0
from {{ ref('mart_launch_map') }}
where latitude is null or longitude is null
