# Answer table

## Q1
```
 delivered_orders
           316981
```
```sql
SELECT count(*) AS delivered_orders FROM orders;
```

## Q2
```
     city         gmv   refunds     net_gmv
Bengaluru 32768928.70 645156.96 32123771.74
   Mumbai 29750190.00 586162.51 29164027.49
 Gurugram 17351666.92 334294.26 17017372.66
Hyderabad 17133019.82 317167.30 16815852.52
```
```sql
SELECT city, round(sum(gmv),2) gmv, round(sum(refund),2) refunds, round(sum(gmv-refund),2) net_gmv
FROM orders WHERE since_launch GROUP BY 1 ORDER BY net_gmv DESC;
```

## Q3
```
 night_share_pct
           16.89
```
```sql
SELECT round(100.0*avg(is_night::INT),3) AS night_share_pct FROM orders WHERE since_launch;
```

## Q4
```
 is_night    aov
     True 475.08
    False 575.30
```
```sql
SELECT is_night, round(avg(gmv),2) AS aov FROM orders WHERE since_launch GROUP BY 1 ORDER BY 1 DESC;
```

## Q5
```
 is_night  on_time_pct
     True       80.312
    False       66.584
```
```sql
SELECT is_night, round(100*avg(on_time::INT),3) AS on_time_pct FROM orders WHERE since_launch GROUP BY 1 ORDER BY 1 DESC;
```

## Q6
```
 is_night  orders  cm_per_order  cm_if_refunds_lose_margin  cm_if_refunds_lose_full_value
     True   29343        -21.52                     -24.36                         -34.44
    False  144383         97.17                      94.88                          86.76
```
```sql
SELECT is_night, count(*) orders, round(avg(cm),2) AS cm_per_order,
  round(avg(cm-0.22*refund),2) AS cm_if_refunds_lose_margin,
  round(avg(cm-refund),2) AS cm_if_refunds_lose_full_value
FROM orders WHERE since_launch GROUP BY 1 ORDER BY 1 DESC;
```

## Q7
```
     city  night_cm_per_order
Hyderabad              -52.14
 Gurugram              -50.65
   Mumbai               -9.41
Bengaluru               -1.77
```
```sql
SELECT city, round(avg(cm),2) AS night_cm_per_order FROM orders WHERE since_launch AND is_night GROUP BY 1 ORDER BY 2;
```

## Q8
```
 night_customers  repeaters  repeat_pct
            8968       7687      85.716
```
```sql
WITH c AS (SELECT customer_id, count(*) n FROM orders WHERE since_launch AND is_night GROUP BY 1)
SELECT count(*) night_customers, count(*) FILTER (n>=2) repeaters, round(100.0*count(*) FILTER (n>=2)/count(*),3) repeat_pct FROM c;
```

## Q9
```
 is_night  refund_rate_pct
     True            2.719
    False            1.810
```
```sql
SELECT is_night, round(100*sum(refund)/sum(gmv),3) AS refund_rate_pct FROM orders WHERE since_launch GROUP BY 1 ORDER BY 1 DESC;
```

## Q10
```
 duplicate_rows_removed
                   3702
```
```sql
SELECT (SELECT count(*) FROM raw)-(SELECT count(*) FROM dedup) AS duplicate_rows_removed;
```

## Q11
```
 utc_rows
   102224
```
```sql
SELECT count(*) AS utc_rows FROM raw WHERE created_at LIKE '%Z';
```

## Q12
```
            g  users  night_orders  per_user  lift_pct
      control  20902         13589    0.6501      0.00
free_delivery  21098         15754    0.7467     14.85
```
```sql
WITH u AS (SELECT experiment_group g, count(*) users FROM exp GROUP BY 1),
o AS (SELECT grp g, count(*) n FROM orders WHERE since_launch AND is_night GROUP BY 1),
r AS (SELECT g, users, n, n*1.0/users AS per_user FROM u JOIN o USING(g))
SELECT g, users, n AS night_orders, round(per_user,4) per_user,
  round(100*(per_user/(SELECT per_user FROM r WHERE g='control')-1),2) AS lift_pct FROM r ORDER BY g;
```