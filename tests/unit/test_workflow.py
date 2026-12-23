from contextlib import nullcontext
from unittest.mock import MagicMock

import pandas as pd
import pytest

from sales import benchmark, ingest, workflow


def test_ingest_once(monkeypatch):
    db = MagicMock()
    connection = db.begin.return_value.__enter__.return_value
    connection.scalar.side_effect = [0, 1]
    history = pd.DataFrame({"sales": range(10001)})
    sample = MagicMock(return_value=([{"store_id":1}], history, pd.DataFrame({"plan_id":[1]})))
    check = MagicMock(return_value={})
    inserted = {}
    def save(c,table,items):
        inserted.setdefault(table,[]).extend(items)
    monkeypatch.setattr(ingest,"read_input",sample)
    monkeypatch.setattr("sales.repository.insert",save)
    monkeypatch.setattr("sales.repository.validate_db",check)
    ingest.ingest(db,"input")
    ingest.ingest(db,"input")
    sample.assert_called_once_with("input")
    assert check.call_count==2 and len(inserted["daily_sales"])==10001
    assert len(inserted["calendar"])==1095
    assert {r["storage_type"] for r in inserted["benchmark_results"]}=={"json","relational"}
    assert not any("DELETE" in str(call.args[0]) for call in connection.execute.call_args_list)


@pytest.mark.parametrize("fresh", [False,True])
def test_resume(monkeypatch,tmp_path,fresh):
    db = MagicMock()
    conn = db.connect.return_value.__enter__.return_value
    conn.scalar.side_effect = ["8.0", not fresh, 0, 0] if fresh else ["8.0",1,1,41088,15]
    monkeypatch.setattr(workflow,"make_engine",lambda: db)
    monkeypatch.setattr(workflow,"OUT",tmp_path)
    monkeypatch.setattr(workflow,"rows",lambda *args:[{}]*20)
    monkeypatch.setattr(workflow,"active",lambda c: None if fresh else {"batch_id":"x","run_id":1})
    monkeypatch.setattr(workflow,"load_bundle",MagicMock())
    monkeypatch.setattr(workflow,"snapshot",MagicMock())
    calls = []
    monkeypatch.setattr(workflow,"run",lambda *args:calls.append(args))
    workflow.main()
    assert calls[0][0]=="ruff"
    commands = [c[3] for c in calls if "sales.cli" in c]
    if fresh:
        assert commands==["ingest","ingest","train","forecast","forecast","smoke","benchmark"]
    else:
        assert commands==["ingest","smoke"]


def test_experiment_protocol(monkeypatch):
    engine = MagicMock()
    c = MagicMock()
    engine.connect.side_effect = lambda: nullcontext(c)
    c.scalar.return_value = 1
    frame = pd.DataFrame({"sales":[1,2]})
    checks = []
    def read(conn,sql,params):
        checks.append(sql)
        return frame
    monkeypatch.setattr(benchmark,"active",lambda conn:dict(batch_id="1",algorithm="ridge"))
    monkeypatch.setattr(benchmark,"read",read)
    monkeypatch.setattr(benchmark,"one",lambda *args,**kw:dict(rmspe=.15,mae=25,n_test=2))
    monkeypatch.setattr(benchmark,"rows",lambda *args,**kw:[dict(type="range")])
    monkeypatch.setattr(benchmark,"normalize",lambda d:d)
    monkeypatch.setattr(benchmark,"load",lambda *args:(frame,0))
    monkeypatch.setattr(benchmark,"engineering",lambda d:d)
    monkeypatch.setattr(benchmark,"build_history_features",lambda d,*args:d)
    monkeypatch.setattr(benchmark,"FEATURES",["sales"])
    transformer = MagicMock()
    transformer.fit_transform.side_effect = lambda df: df.to_numpy()
    monkeypatch.setattr(benchmark,"prep",lambda *args:transformer)
    saved = []
    monkeypatch.setattr(benchmark,"insert",lambda conn,table,records:saved.extend(records))
    benchmark.benchmark(engine,repeats=2)
    assert len(checks)==3*2*3+2*6
    assert len({(r["experiment"],r["storage_type"]) for r in saved})==15
    assert all(r["repetition"]>0 for r in saved)
    assert len([r for r in saved if r["experiment"]=="full_fetch"])==10
    monkeypatch.setattr(benchmark,"rows",lambda *args,**kw:saved)
    results = benchmark.summary(c)
    assert len(results)==15 and all(x["n"] in (1,2,5) for x in results)
    with pytest.raises(ValueError):
        benchmark.benchmark(engine,0)
