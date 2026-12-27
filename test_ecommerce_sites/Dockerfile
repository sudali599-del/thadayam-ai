FROM python:3.11-slim

WORKDIR /app

RUN pip install --no-cache-dir fastapi uvicorn pydantic

COPY test_ecommerce_sites /app/test_ecommerce_sites

EXPOSE 8100

CMD ["sh", "-c", "uvicorn test_ecommerce_sites.server:app --host 0.0.0.0 --port ${PORT:-8100}"]
