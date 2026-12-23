FROM python:3.11-slim
WORKDIR /app
ENV PYTHONPATH=/app/src:/app PYTHONUNBUFFERED=1 OMP_NUM_THREADS=4 OPENBLAS_NUM_THREADS=1
COPY requirements.txt requirements-dev.txt pyproject.toml ./
RUN pip install --no-cache-dir -r requirements-dev.txt
RUN pip check && python -c "import numpy, pyarrow; print(numpy.__version__, pyarrow.__version__)"
COPY src src
COPY api api
COPY tests tests
COPY ui ui
COPY docs/architecture docs/architecture
CMD ["uvicorn","api.main:app","--host","0.0.0.0","--port","8000"]
