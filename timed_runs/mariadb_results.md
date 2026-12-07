# MariaDB 10.11 — 1-Hour Timed Run Results (Section 6.3 / Table 5)

**Configuration:**
- **DBMS:** `mariadb:10.11` (Docker)
- **SQLancer:** `2.0.0` (commit `a513c87`), `--num-threads 1`, `--timeout-seconds 3600`
- **Oracles:** `DQP` and `NOREC` (upstream SQLancer `a513c87` provides `DQP` and `NOREC` for MariaDB; `TLP_WHERE` is not implemented for MariaDB in this version)

## Table 5 Rows (MariaDB 10.11)

| DBMS | Oracle | Elapsed (s) | Queries | Queries / hour | Mismatches raised | Notes |
| --- | --- | --- | --- | --- | --- | --- |
| MariaDB 10.11 | DQP | 3604.45 | 20,891 | 20,865.2 | 0 | Clean 1-hour run; 99% successful statements |
| MariaDB 10.11 | NOREC | 3632.34 | 1,664,318 | 1,649,500.0 | 2 | ~79x higher raw throughput than DQP; **2 confirmed real**, 0 false positives |

## Mismatches Raised by NOREC (Manually Triaged on Clean `mariadb:10.11`)
Both mismatches reproduce cleanly on a fresh `mariadb:10.11` (`10.11.20-MariaDB-ubu2204`) session without any `SET GLOBAL` / `SET SESSION` overrides, and neither matched an existing wrong-result ticket in our `jira.mariadb.org` search:

1. **`database0.log` (Confirmed real — `23` rows vs. `0`):**
   - `CREATE TABLE t0(c0 REAL UNIQUE NOT NULL) engine=MyISAM;` (23 integer rows)
   - `SELECT * FROM t0 WHERE (t0.c0 >= (-1992435196 >> (t0.c0 IS NULL)));` returns **23** rows, whereas `SELECT SUM(count) FROM (SELECT ((t0.c0 >= (-1992435196 >> (t0.c0 IS NULL))) IS TRUE) as count FROM t0) as asdf;` returns **0**.
2. **`database1.log` (Confirmed real — `2` rows vs. `0`):**
   - `CREATE TABLE t0(c0 VARCHAR(100) UNIQUE) engine=MyISAM;` (11 string rows)
   - `SELECT * FROM t0 WHERE (('1e500' | 884216902) IN ((- t0.c0), ORD(t0.c0)));` returns **2** rows, whereas `SELECT SUM(count) FROM (SELECT ((('1e500' | 884216902) IN ((- t0.c0), ORD(t0.c0))) IS TRUE) as count FROM t0) as asdf;` returns **0**.

## Key Takeaway for Section 6.3
On MariaDB 10.11 in a 1-hour single-threaded run, **NOREC** achieved **1,649,500 queries/hour** (~79x higher than **DQP**'s **20,865 queries/hour**) because DQP executes each query across multiple plan-control variants and `EXPLAIN` checks. NOREC raised 2 `WHERE`-predicate mismatches (involving bitwise/shift and `1e500` literal expressions), whereas DQP raised 0 mismatches on the newer 10.11 release within 1 hour.
