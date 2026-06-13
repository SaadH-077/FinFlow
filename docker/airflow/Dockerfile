FROM apache/airflow:2.10.4-python3.11

# Pipeline dependencies baked into the image (faster, reproducible startup
# vs _PIP_ADDITIONAL_REQUIREMENTS which installs on every boot).
RUN pip install --no-cache-dir \
    "dbt-postgres>=1.8,<2" \
    "great-expectations>=1.3,<2" \
    "yfinance>=0.2.40" \
    "pandas>=2.1,<3" \
    "tenacity>=8.2,<10" \
    "psycopg2-binary>=2.9,<3"
