import pytest


@pytest.fixture(scope="session")
def engine():
    from sales.db import make_engine
    db = make_engine()
    yield db
    db.dispose()
