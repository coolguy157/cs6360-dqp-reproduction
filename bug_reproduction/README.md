# DQP Bug Reproduction (CS 6360 Group 1)

Automated reproduction harness for Section 6.2 (RQ2) of *"Keep It Simple, Reproduced: Differential Query Plan Testing for MySQL, MariaDB, and TiDB"*.

## Requirements
- Docker Desktop running
- Python 3.10+ with `pymysql`:
  ```bash
  pip install pymysql
  ```

## Usage
Run all 10 documented optimizer bugs across MySQL, MariaDB, and TiDB:
```bash
python reproduce_bugs.py
```

Filter to a single DBMS (e.g., `MySQL`, `MariaDB`, or `TiDB`):
```bash
python reproduce_bugs.py --filter-dbms TiDB
```

## Outputs
- `results.json` — Full structured output (observed `SELECT VERSION()`, `EXPLAIN` plans, row counts, sample rows, and multiset comparison results).
- `table4_report.md` — Ready-to-use Markdown for Section 6.2 (Table 4, Table 6 row, and a worked example with SQL and both `EXPLAIN` plans).

## Bugs Tested (`bugs.json`)
- **MySQL**: `#106713` (`8.0.28`), `#109211` (`8.0.31`)
- **MariaDB**: `MDEV-28214`, `MDEV-28215`, `MDEV-28216` (`10.8.2`), `MDEV-29695` (`10.8.5`)
- **TiDB**: `#33039`, `#33041`, `#33042`, `#33046` (`v5.4.0`)
