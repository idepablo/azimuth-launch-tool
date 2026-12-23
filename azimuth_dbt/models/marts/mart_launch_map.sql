-- Orbital attempts with a known outcome, by place, year and provider, for the
-- Launch Map. A place is normally a launch site. The source also has four
-- "sites" that are really collections of positions (sea platforms, submarines,
-- the coast off Haiyang, and air launches); averaging those gives a point where
-- nothing ever launched, so there each pad is its own place.

with launches as (

    select
        *
    from {{ ref('stg_launches') }}
    where scope_class = 'orbital'
      and is_outcome_known

),

placed as (

    select
        case
            when pad_id = '13' then 'Sea Launch platform, Pacific'
            when pad_id in ('147', '148', '149') then 'Submarine, Barents Sea'
            when location_id = '3' then 'Offshore platform, South Korea'
            when location_id in ('20', '144') then concat('Air launch from ', pad_name)
            when location_id = '185' then concat(pad_name, ', China')
            else location_name
        end                                                      as place_name,
        case
            when location_id in ('20', '144') then 'air'
            when location_id in ('3', '185') then 'sea'
            else 'site'
        end                                                      as place_type,
        case
            -- every air launch in the data was by an American rocket
            when location_country_code = 'USA' or location_id in ('20', '144')
              -- the US Army test site at Kwajalein, in the Marshall Islands
              or location_country_code = 'MHL' then 'United States'
            -- Baikonur is in Kazakhstan but has always been run from Moscow
            when location_country_code in ('RUS', 'KAZ')
              or pad_id in ('147', '148', '149') then 'Soviet Union and Russia'
            when location_country_code = 'CHN' then 'China'
            when location_country_code in ('GUF', 'FRA', 'ITA', 'NOR') then 'Europe'
            else 'Everyone else'
        end                                                      as region,
        pad_latitude,
        pad_longitude,
        year(launched_at)                                        as launch_year,
        provider_id                                              as provider_key,
        is_success
    from launches

),

-- one position per place, from all of its launches
positions as (

    select
        place_name,
        region,
        place_type,
        avg(pad_latitude)  as latitude,
        avg(pad_longitude) as longitude
    from placed
    group by 1, 2, 3

)

select
    p.place_name,
    p.place_type,
    p.region,
    pos.latitude,
    pos.longitude,
    p.launch_year,
    p.provider_key,
    count(*)                                     as attempts,
    sum(case when p.is_success then 1 else 0 end) as successes
from placed p
inner join positions pos
    on p.place_name = pos.place_name
group by 1, 2, 3, 4, 5, 6, 7
