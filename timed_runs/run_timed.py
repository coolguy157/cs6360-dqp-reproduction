"""
Run 1-hour timed SQLancer experiments for MySQL 8.0, MariaDB 10.11, or TiDB v7.5.

Example:
  python run_timed.py --dbms mysql --duration 3600
  python run_timed.py --dbms mariadb --oracles DQP NOREC --duration 3600
  python run_timed.py --dbms tidb --oracles DQP QUERY_PARTITIONING --duration 3600
"""

import argparse
from datetime import datetime
import json
from pathlib import Path
import subprocess
import sys
import time
import pymysql

REPO_ROOT = Path(__file__).resolve().parent.parent
SQLANCER_TARGET = REPO_ROOT / "sqlancer" / "target"
LOGS_DIR = Path(__file__).resolve().parent / "logs"

DBMS_CONFIG = {
    "mysql": {
        "image": "mysql:8.0",
        "port": 23306,
        "container_port": 3306,
        "env": ["-e", "MYSQL_ROOT_PASSWORD=dqp_pass"],
        "password": "dqp_pass",
        "sqlancer_dbms": "mysql",
        "default_oracles": ["DQP", "TLP_WHERE"],
    },
    "mariadb": {
        "image": "mariadb:10.11",
        "port": 23307,
        "container_port": 3306,
        "env": ["-e", "MARIADB_ROOT_PASSWORD=dqp_pass"],
        "password": "dqp_pass",
        "sqlancer_dbms": "mariadb",
        "default_oracles": ["DQP", "NOREC"],
    },
    "tidb": {
        "image": "pingcap/tidb:v7.5.0",
        "port": 24000,
        "container_port": 4000,
        "env": [],
        "password": "",
        "sqlancer_dbms": "tidb",
        "default_oracles": ["DQP", "QUERY_PARTITIONING"],
    },
}


def find_sqlancer_jar() -> Path:
    jars = [
        j for j in SQLANCER_TARGET.glob("sqlancer-*.jar")
        if not j.name.startswith("original-")
    ]
    if not jars:
        raise FileNotFoundError(
            f"No sqlancer-*.jar found in {SQLANCER_TARGET}. Run setup_sqlancer.py first."
        )
    return jars[0]


def start_dbms(dbms: str) -> str:
    cfg = DBMS_CONFIG[dbms]
    cname = f"dqp_timed_{dbms}"
    subprocess.run(["docker", "rm", "-f", cname], capture_output=True)
    print(f"[docker] Starting {cfg['image']} on port {cfg['port']}...", flush=True)
    subprocess.run(
        [
            "docker", "run", "-d",
            "--name", cname,
            *cfg["env"],
            "-p", f"{cfg['port']}:{cfg['container_port']}",
            cfg["image"],
        ],
        check=True,
    )

    deadline = time.time() + 120
    while time.time() < deadline:
        try:
            conn = pymysql.connect(
                host="127.0.0.1",
                port=cfg["port"],
                user="root",
                password=cfg["password"],
                connect_timeout=3,
            )
            conn.close()
            print(f"[docker] {cfg['image']} is ready.", flush=True)
            return cname
        except Exception:
            time.sleep(2)
    raise RuntimeError(f"Timed out waiting for {cfg['image']}")


def run_oracle(dbms: str, oracle: str, duration: int, threads: int, jar_path: Path) -> dict:
    cfg = DBMS_CONFIG[dbms]
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    run_dir = LOGS_DIR / dbms / f"{oracle}_{ts}"
    run_dir.mkdir(parents=True, exist_ok=True)

    cname = start_dbms(dbms)
    start_t = time.time()
    try:
        sqlancer_args = [
            "java", "-jar", f"/target/{jar_path.name}",
            "--num-threads", str(threads),
            "--timeout-seconds", str(duration),
            "--username", "root",
            "--password", cfg["password"],
            "--host", "host.docker.internal",
            "--port", str(cfg["port"]),
            cfg["sqlancer_dbms"],
            "--oracle", oracle,
        ]
        docker_cmd = [
            "docker", "run", "--rm",
            "--add-host=host.docker.internal:host-gateway",
            "-v", f"{SQLANCER_TARGET}:/target:ro",
            "-v", f"{run_dir}:/runlog",
            "-w", "/runlog",
            "eclipse-temurin:17-jre",
            *sqlancer_args,
        ]
        print(f"[run] {dbms} | {oracle} | {duration}s -> {run_dir}", flush=True)
        stdout_path = run_dir / "stdout.log"
        stderr_path = run_dir / "stderr.log"
        with open(stdout_path, "w", encoding="utf-8") as fout, open(stderr_path, "w", encoding="utf-8") as ferr:
            proc = subprocess.run(docker_cmd, stdout=fout, stderr=ferr)
        elapsed = round(time.time() - start_t, 2)
        meta = {
            "dbms": dbms,
            "image": cfg["image"],
            "oracle": oracle,
            "duration_requested_s": duration,
            "elapsed_s": elapsed,
            "threads": threads,
            "exit_code": proc.returncode,
            "run_dir": str(run_dir),
        }
        (run_dir / "meta.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")
        print(f"[run] Finished {dbms} | {oracle} in {elapsed}s (exit={proc.returncode})", flush=True)
        return meta
    finally:
        subprocess.run(["docker", "rm", "-f", cname], capture_output=True)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--dbms", required=True, choices=["mysql", "mariadb", "tidb"])
    parser.add_argument("--oracles", nargs="+", help="Oracles to run (defaults per DBMS)")
    parser.add_argument("--duration", type=int, default=3600, help="Seconds per oracle (default: 3600)")
    parser.add_argument("--threads", type=int, default=1, help="SQLancer threads (default: 1)")
    args = parser.parse_args()

    jar_path = find_sqlancer_jar()
    oracles = args.oracles or DBMS_CONFIG[args.dbms]["default_oracles"]
    for oracle in oracles:
        run_oracle(args.dbms, oracle, args.duration, args.threads, jar_path)
    return 0


if __name__ == "__main__":
    sys.exit(main())
