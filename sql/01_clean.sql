CREATE OR REPLACE TABLE raw AS SELECT * FROM read_csv('raw/orders.csv', header=true,
  types={'created_at':'VARCHAR','city':'VARCHAR'});
CREATE OR REPLACE TABLE stores AS SELECT * FROM read_csv('raw/stores.csv');
CREATE OR REPLACE TABLE exp AS SELECT * FROM read_csv('raw/experiment_assignment.csv');
CREATE OR REPLACE TABLE rider AS SELECT * FROM read_csv('raw/cost_rider_by_hour.csv');

-- UTC rows end in 'Z' (all legacy_pos); shift them to IST. City spellings mapped.
CREATE OR REPLACE TABLE std AS
SELECT * EXCLUDE (city, created_at),
  CAST(replace(rtrim(created_at,'Z'),'T',' ') AS TIMESTAMP)
    + CASE WHEN created_at LIKE '%Z' THEN INTERVAL 330 MINUTE ELSE INTERVAL 0 MINUTE END AS ts,
  CASE lower(trim(city)) WHEN 'bombay' THEN 'Mumbai' WHEN 'mumbai' THEN 'Mumbai'
    WHEN 'bangalore' THEN 'Bengaluru' WHEN 'blr' THEN 'Bengaluru' WHEN 'bengaluru' THEN 'Bengaluru'
    WHEN 'gurgaon' THEN 'Gurugram' WHEN 'gurugram' THEN 'Gurugram'
    WHEN 'hyd' THEN 'Hyderabad' WHEN 'hyderabad' THEN 'Hyderabad' END AS city
FROM raw;

-- one row per order_id (refund rows have their own '-R' id)
CREATE OR REPLACE TABLE dedup AS SELECT * FROM std
QUALIFY row_number() OVER (PARTITION BY order_id ORDER BY source_system)=1;
CREATE OR REPLACE TABLE clean AS SELECT * FROM dedup WHERE NOT is_test;

CREATE OR REPLACE TABLE refunds AS
SELECT regexp_replace(order_id,'-R$','') AS order_id, -sum(gmv) AS refund
FROM clean WHERE status='REFUNDED' GROUP BY 1;

-- delivered orders with unit economics. Refunds are attributed to the ORIGINAL order's time.
CREATE OR REPLACE TABLE orders AS
WITH d AS (
  SELECT c.order_id, c.customer_id, c.store_id, c.city, c.ts, c.gmv, c.discount, c.delivery_fee,
    hour(c.ts) AS hr, hour(c.ts)<4 AS is_night, c.ts>=TIMESTAMP '2026-09-28' AS since_launch,
    date_trunc('week', c.ts)::DATE AS week, c.delivered_minutes<=c.promised_minutes AS on_time,
    coalesce(r.refund,0) AS refund, e.experiment_group AS grp
  FROM clean c LEFT JOIN refunds r USING(order_id) LEFT JOIN exp e USING(customer_id)
  WHERE c.status='DELIVERED'),
-- every night-enabled store pays for every night, with or without orders (7 nights x Rs 2300)
cost AS (SELECT city, count(*)*7*2300.0 AS week_cost FROM stores WHERE night_enabled GROUP BY 1),
n AS (SELECT city, week, count(*) AS n FROM d WHERE is_night AND since_launch GROUP BY 1,2)
SELECT d.*, (0.22*(d.gmv-d.discount)+d.delivery_fee)::DOUBLE AS net_revenue,
  rider.rider_cost_per_order AS rider_cost, 7.0::DOUBLE AS packaging,
  CASE WHEN d.is_night AND d.since_launch THEN cost.week_cost/n.n ELSE 0 END::DOUBLE AS store_cost,
  (0.22*(d.gmv-d.discount)+d.delivery_fee-rider.rider_cost_per_order-7.0
    - CASE WHEN d.is_night AND d.since_launch THEN cost.week_cost/n.n ELSE 0 END)::DOUBLE AS cm
FROM d JOIN rider ON rider.hour=d.hr LEFT JOIN cost USING(city) LEFT JOIN n USING(city,week);
