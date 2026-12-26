-- Q1
SELECT count(*) AS delivered_orders FROM orders;
-- Q2
SELECT city, round(sum(gmv),2) gmv, round(sum(refund),2) refunds, round(sum(gmv-refund),2) net_gmv
FROM orders WHERE since_launch GROUP BY 1 ORDER BY net_gmv DESC;
-- Q3
SELECT round(100.0*avg(is_night::INT),3) AS night_share_pct FROM orders WHERE since_launch;
-- Q4
SELECT is_night, round(avg(gmv),2) AS aov FROM orders WHERE since_launch GROUP BY 1 ORDER BY 1 DESC;
-- Q5
SELECT is_night, round(100*avg(on_time::INT),3) AS on_time_pct FROM orders WHERE since_launch GROUP BY 1 ORDER BY 1 DESC;
-- Q6
SELECT is_night, count(*) orders, round(avg(cm),2) AS cm_per_order,
  round(avg(cm-0.22*refund),2) AS cm_if_refunds_lose_margin,
  round(avg(cm-refund),2) AS cm_if_refunds_lose_full_value
FROM orders WHERE since_launch GROUP BY 1 ORDER BY 1 DESC;
-- Q7
SELECT city, round(avg(cm),2) AS night_cm_per_order FROM orders WHERE since_launch AND is_night GROUP BY 1 ORDER BY 2;
-- Q8
WITH c AS (SELECT customer_id, count(*) n FROM orders WHERE since_launch AND is_night GROUP BY 1)
SELECT count(*) night_customers, count(*) FILTER (n>=2) repeaters, round(100.0*count(*) FILTER (n>=2)/count(*),3) repeat_pct FROM c;
-- Q9
SELECT is_night, round(100*sum(refund)/sum(gmv),3) AS refund_rate_pct FROM orders WHERE since_launch GROUP BY 1 ORDER BY 1 DESC;
-- Q10
SELECT (SELECT count(*) FROM raw)-(SELECT count(*) FROM dedup) AS duplicate_rows_removed;
-- Q11
SELECT count(*) AS utc_rows FROM raw WHERE created_at LIKE '%Z';
-- Q12
WITH u AS (SELECT experiment_group g, count(*) users FROM exp GROUP BY 1),
o AS (SELECT grp g, count(*) n FROM orders WHERE since_launch AND is_night GROUP BY 1),
r AS (SELECT g, users, n, n*1.0/users AS per_user FROM u JOIN o USING(g))
SELECT g, users, n AS night_orders, round(per_user,4) per_user,
  round(100*(per_user/(SELECT per_user FROM r WHERE g='control')-1),2) AS lift_pct FROM r ORDER BY g;
