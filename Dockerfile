FROM node:24.15.0-bookworm-slim@sha256:4e6b70dd6cbfc88c8157ba19aa3d9f9cce6ba4703576d55459e45efcbc9c5f5d AS ui
WORKDIR /ui
COPY ui/package*.json ./
RUN npm ci --ignore-scripts --no-audit --no-fund
COPY ui/ ./
RUN ./node_modules/.bin/vite build

FROM python:3.13.9-slim-bookworm@sha256:b685a4fa58bb19d1814d78a1ec0f0208f351452724f78b20212c984d6e124a34
WORKDIR /app
COPY requirements.lock .
RUN pip install --no-cache-dir --require-hashes -r requirements.lock
COPY *.py schema.sql ./
COPY data ./data
COPY --from=ui /ui/dist ./dist
USER 65534:65534
CMD ["uvicorn", "service:app", "--host", "0.0.0.0", "--port", "8000"]
