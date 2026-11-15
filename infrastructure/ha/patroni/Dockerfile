FROM postgres:16.15-bookworm

RUN apt-get update \
    && apt-get install -y --no-install-recommends python3 python3-venv \
    && python3 -m venv /opt/patroni \
    && /opt/patroni/bin/pip install --no-cache-dir 'patroni[etcd3]==4.1.5' 'psycopg2-binary==2.9.10' \
    && rm -rf /var/lib/apt/lists/*

COPY infrastructure/ha/patroni/start.py /usr/local/bin/start-patroni.py
COPY infrastructure/ha/patroni/create-db.sh /usr/local/bin/create-db.sh
RUN chmod +x /usr/local/bin/create-db.sh

ENTRYPOINT ["python3", "/usr/local/bin/start-patroni.py"]
