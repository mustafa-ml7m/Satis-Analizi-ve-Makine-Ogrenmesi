FROM python:3.11-slim
WORKDIR /app
ENV PYTHONPATH=/app
COPY requirements.txt .
RUN grep -E '^(numpy|pandas|pyarrow|streamlit|plotly|requests)==' requirements.txt > /tmp/ui.txt && pip install --no-cache-dir -r /tmp/ui.txt
RUN pip check && python -c "import numpy, pandas, pyarrow as pa; print(numpy.__version__, pa.__version__); assert pa.Table.from_pandas(pandas.DataFrame({'x':[1]})).num_rows == 1"
COPY ui ui
COPY docs/architecture docs/architecture
WORKDIR /app/ui
CMD ["streamlit","run","app.py","--server.address=0.0.0.0","--server.port=8501"]
