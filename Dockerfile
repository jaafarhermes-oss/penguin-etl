FROM python:3.13-slim

WORKDIR /app

# install dependencies first so this layer is cached between code changes
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY src/ src/
COPY tests/ tests/
COPY data/ data/
COPY expected/ expected/
COPY pytest.ini .

ENV PYTHONPATH=/app/src \
    PYTHONUNBUFFERED=1

# default: run the pipeline on the sample data, write results to /app/output
CMD ["python", "-m", "penguin_etl.pipeline", "--input", "data/penguins_sample.csv", "--output", "output"]
