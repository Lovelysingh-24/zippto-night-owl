"""python run.py  (put the dataset CSVs in ./raw first). Builds data/, answers.md."""
import duckdb, pathlib, re
db = duckdb.connect()
db.execute(pathlib.Path('sql/01_clean.sql').read_text())
out = ['# Answer table']
for block in re.split(r'(?m)^-- (?=Q\d)', pathlib.Path('sql/02_questions.sql').read_text())[1:]:
    q, sql = block.split('\n', 1)
    res = db.execute(sql).df().to_string(index=False)
    out.append(f'## {q}\n```\n{res}\n```\n```sql\n{sql.strip()}\n```')
pathlib.Path('answers.md').write_text('\n\n'.join(out))
db.execute("COPY (SELECT order_id,customer_id,store_id,city,ts,week,hr,is_night,gmv,refund,on_time,"
           "net_revenue,rider_cost,packaging,store_cost,cm,grp FROM orders) TO 'data/orders.parquet' (COMPRESSION zstd)")
