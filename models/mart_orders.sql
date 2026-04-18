{{ config(materialized='view') }}

with source_data as (
    select
        'o_1' as order_id,
        'c_1' as customer_id,
        'paid' as order_status,
        125.0 as order_total,
        cast('2026-04-17 10:00:00' as timestamp) as ordered_at
)

select
    order_id,
    customer_id,
    order_status,
    order_total,
    ordered_at
from source_data
