import json
from itertools import islice

from sqlalchemy import text


def rows(conn, sql, **params):
    return [dict(row) for row in conn.execute(text(sql), params).mappings()]


def one(conn, sql, **params):
    row = conn.execute(text(sql), params).mappings().first()
    return dict(row) if row else None


def insert(conn, table, records):
    """Only use internal table and column names."""
    it = iter(records)
    result = None
    while chunk := list(islice(it, 10_000)):
        keys = list(chunk[0])
        sql = f"INSERT INTO {table} ({','.join(keys)}) VALUES ({','.join(':'+k for k in keys)})"
        result = conn.execute(text(sql), chunk)
    return result.lastrowid if result is not None else None


def active(conn):
    return one(conn, "SELECT * FROM model_runs WHERE is_active=1")


def decode(value):
    return json.loads(value) if isinstance(value, str) else value


def validate_db(c):
    counts = {}
    for table, count, stores in [
        ("stores",1115,1115), ("daily_sales",1017209,1115), ("v_sales_features",1017209,1115),
        ("planned_store_days",41088,856), ("v_plan_features",41088,856),
        ("sales_docs",1017209,1115)
    ]:
        key = "g_store_id" if table == "sales_docs" else "store_id"
        observed = one(c, f"SELECT COUNT(*) AS n,COUNT(DISTINCT {key}) AS k FROM {table}")
        if (observed["n"],observed["k"]) != (count, stores):
            raise ValueError(f"{table}: {observed}")
        counts[table] = observed
    missing = c.scalar(text("""SELECT COUNT(*) FROM stores s WHERE has_promo2=0
        AND NOT EXISTS (SELECT 1 FROM v_sales_features v WHERE v.store_id=s.store_id)"""))
    if missing:
        raise ValueError(f"Promo2 kapsamı dışında kayıp mağaza: {missing}")
    return counts
