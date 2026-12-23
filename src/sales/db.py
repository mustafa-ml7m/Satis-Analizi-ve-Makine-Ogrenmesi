from contextlib import contextmanager

from sqlalchemy import URL, create_engine, text

from .config import settings


def make_engine():
    s = settings()
    url = URL.create("mysql+pymysql", username=s.mysql_user, password=s.mysql_password,
                     host=s.mysql_host, port=s.mysql_port, database=s.mysql_database,
                     query={"charset": "utf8mb4"})
    return create_engine(url, pool_pre_ping=True, pool_recycle=1800)


@contextmanager
def transaction(engine):
    with engine.begin() as connection:
        yield connection


@contextmanager
def writer_lock(engine):
    with engine.connect() as conn:
        if conn.scalar(text("SELECT GET_LOCK('sales_pipeline', 0)")) != 1:
            raise RuntimeError("Başka bir veri işlemi sürüyor.")
        try:
            yield
        finally:
            conn.execute(text("SELECT RELEASE_LOCK('sales_pipeline')"))
