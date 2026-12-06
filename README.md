# CS 6360 Group 1 — DQP Reproduction (`Keep It Simple, Reproduced`)

Differential Query Plan (DQP) testing reproduction for **MySQL 8.0**, **MariaDB 10.11**, and **TiDB v7.5** in SQLancer.

## Structure
- `bug_reproduction/` — Automated Docker + Python reproduction harness for Section 6.2 / Table 4 (10 documented TQS/optimizer bugs; 8 of 10 reproduced).
- `timed_runs/` — Setup, 1-hour timed-run scripts (DQP vs. NoREC vs. TLP), and log parser for Section 6.1 & 6.3 (Tables 3 & 5).

## Quick Start

### 1. Bug Reproduction (Section 6.2 / Table 4)
```bash
cd bug_reproduction
pip install pymysql
python reproduce_bugs.py
```

### 2. Timed Runs (1 hour per oracle per DBMS)
```bash
cd timed_runs
python setup_sqlancer.py
python run_timed.py --dbms mysql --oracle all --duration 3600
python parse_logs.py
```
