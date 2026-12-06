# Timed Runs (Section 6.1 & 6.3 / Tables 3 & 5)

Runs SQLancer (`a513c87`) against Dockerized **MySQL 8.0**, **MariaDB 10.11**, and **TiDB v7.5.0** for 1 hour (`3600s`) per oracle.

## 1. Build SQLancer (once)
```bash
python setup_sqlancer.py
```

## 2. Run 1-Hour Timed Benchmarks
Run your assigned database (e.g. `mysql`, `mariadb`, or `tidb`):
```bash
# MySQL 8.0 (runs DQP and TLP_WHERE, 1 hour each)
python run_timed.py --dbms mysql --duration 3600

# MariaDB 10.11 (runs DQP and NOREC, 1 hour each)
python run_timed.py --dbms mariadb --duration 3600

# TiDB v7.5.0 (runs DQP and QUERY_PARTITIONING, 1 hour each)
python run_timed.py --dbms tidb --duration 3600
```

For a quick 30-second smoke test before the 1-hour run:
```bash
python run_timed.py --dbms mysql --oracles DQP --duration 30
```

## 3. Parse Logs into Table 5
```bash
python parse_logs.py
```
This generates `table5_summary.md` from `logs/`.
