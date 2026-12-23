from pathlib import Path
from unittest.mock import patch

from streamlit.testing.v1 import AppTest


def test_arrow_table():
    import pandas as pd
    import pyarrow as pa

    df = pd.DataFrame({"Mağaza":[1,2],"Tahmin (€)":[1452.37,0.0],"Değişim":[None,0.1]})
    pd.testing.assert_frame_equal(pa.Table.from_pandas(df).to_pandas(),df)


def test_empty_state():
    with patch("ui.api_client.get",return_value=None):
        from ui import components
        assert components.pct(.15)=="%15,00"
    for page in Path("ui/pages").glob("*.py"):
        compile(page.read_text(encoding="utf8"),str(page),"exec")
    with patch("ui.api_client.get",side_effect=lambda path,**kw: None if path=="/models/active" else {"n_stores":0}):
        result = AppTest.from_file("ui/app.py").run(timeout=30)
        assert not result.exception
