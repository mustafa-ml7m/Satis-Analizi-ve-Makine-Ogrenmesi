FROM node:22-bookworm-slim AS browser
WORKDIR /checks
RUN npm install --no-audit --no-fund playwright-core@1.52.0 swagger-ui-dist@5.21.0

FROM python:3.11-slim-bookworm
WORKDIR /app
RUN apt-get update && apt-get install -y --no-install-recommends chromium fonts-dejavu-core && rm -rf /var/lib/apt/lists/*
COPY --from=browser /usr/local/bin/node /usr/local/bin/node
COPY --from=browser /checks/node_modules /app/node_modules
RUN pip install --no-cache-dir reportlab==4.4.2 pypdf==5.7.0 pypdfium2==4.30.1
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=/app/src
ENV CHROMIUM_PATH=/usr/bin/chromium TEST_API=http://api:8000 TEST_UI=http://ui:8501 MEASUREMENTS=results/measurements.json
CMD ["python", "scripts/deliver.py"]
