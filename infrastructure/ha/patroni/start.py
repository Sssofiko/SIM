import json
import os
from pathlib import Path
import pwd
import shutil
import tempfile


def quoted(value: str) -> str:
    return json.dumps(value)


def main() -> None:
    name = os.environ["PATRONI_NAME"]
    user = os.environ["SIM_DB_USER"]
    password = os.environ["SIM_DB_PASSWORD"]
    postgres = pwd.getpwnam("postgres")
    data_dir = Path("/var/lib/postgresql/data/pgdata")
    data_dir.mkdir(parents=True, exist_ok=True)
    os.chown(data_dir, postgres.pw_uid, postgres.pw_gid)
    data_dir.chmod(0o700)
    config = f"""
scope: sim-ha
namespace: /service/
name: {quoted(name)}
restapi:
  listen: 0.0.0.0:8008
  connect_address: {quoted(name + ':8008')}
etcd3:
  hosts: etcd1:2379,etcd2:2379,etcd3:2379
bootstrap:
  dcs:
    ttl: 20
    loop_wait: 5
    retry_timeout: 5
    maximum_lag_on_failover: 1048576
    synchronous_mode: true
    synchronous_node_count: 1
    postgresql:
      use_pg_rewind: true
      use_slots: true
      parameters:
        wal_level: replica
        hot_standby: 'on'
        max_wal_senders: 10
        max_replication_slots: 10
        wal_log_hints: 'on'
  initdb:
    - encoding: UTF8
    - data-checksums
  post_bootstrap: /usr/local/bin/create-db.sh
  pg_hba:
    - host replication replicator 0.0.0.0/0 scram-sha-256
    - host all all 0.0.0.0/0 scram-sha-256
postgresql:
  listen: 0.0.0.0:5432
  connect_address: {quoted(name + ':5432')}
  data_dir: {quoted(str(data_dir))}
  bin_dir: /usr/lib/postgresql/16/bin
  authentication:
    superuser:
      username: {quoted(user)}
      password: {quoted(password)}
    replication:
      username: replicator
      password: {quoted(password)}
  parameters:
    unix_socket_directories: /var/run/postgresql
  pg_hba:
    - host replication replicator 0.0.0.0/0 scram-sha-256
    - host all all 0.0.0.0/0 scram-sha-256
"""
    descriptor, filename = tempfile.mkstemp(prefix="patroni-", suffix=".yml")
    config_path = Path(filename)
    with os.fdopen(descriptor, "w", encoding="utf-8") as target:
        target.write(config)
    os.chmod(config_path, 0o600)
    os.chown(config_path, postgres.pw_uid, postgres.pw_gid)
    gosu = shutil.which("gosu")
    if gosu is None:
        raise RuntimeError("gosu не найден в образе PostgreSQL")
    os.execv(gosu, ["gosu", "postgres", "/opt/patroni/bin/patroni", str(config_path)])


if __name__ == "__main__":
    main()
