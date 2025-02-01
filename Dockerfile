FROM python:3.11-slim

ENV POETRY_VIRTUALENVS_CREATE=false \
    POETRY_VERSION=1.8 \
    PYTHONPATH=${PYTHONPATH}:${PWD} \
    PYTHONUNBUFFERED=1
SHELL ["/bin/bash", "-c"]

# Install dependencies
RUN apt-get update && apt-get install -y \
    build-essential \
    libpq-dev \
    && pip install --no-cache-dir "poetry==$POETRY_VERSION" \
    && apt-get clean \
    && rm -rf /var/lib/apt/lists/*

# Copy only requirements to cache them in docker layer
WORKDIR /code
COPY pyproject.toml poetry.lock ./

# install dependencies
RUN poetry install --no-dev --no-interaction --no-ansi --no-root

# Creating folders, and files for a project:
COPY . /code

EXPOSE 8000

CMD ["uvicorn", "src.main:app", "--host", "0.0.0.0", "--port", "8000", "--workers", "1", "--forwarded-allow-ips", "*", "--log-level", "critical"]