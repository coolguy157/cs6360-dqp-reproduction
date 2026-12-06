# Section 6.2 Bug Reproduction Report

**Summary:** Reproduced **8 of 10** documented optimizer bugs across MySQL, MariaDB, and TiDB using Docker containers of the affected versions.

## Table 4. Documented optimizer bugs we tried to reproduce

| Bug ID / link | DBMS and affected version | Plan controls that disagree | Reproduced? | Notes |
| --- | --- | --- | --- | --- |
| [MySQL #106713](https://bugs.mysql.com/bug.php?id=106713) | MySQL 8.0.28 | `default (semijoin=on)` vs. `no_semijoin() hint` | Yes | 2 rows vs. 0 rows; EXPLAIN plans differ: Yes. |
| [MySQL #109211](https://bugs.mysql.com/bug.php?id=109211) | MySQL 8.0.31 | `default (block_nested_loop=on / hash_join)` vs. `block_nested_loop=off` | Yes | 6 rows vs. 4 rows; EXPLAIN plans differ: Yes. |
| [MDEV-28214](https://jira.mariadb.org/browse/MDEV-28214) | MariaDB 10.8.2 | `default (join_cache_bka=on)` vs. `join_cache_bka=off` | No | Both returned 6 rows; EXPLAIN plans differ: No. |
| [MDEV-28215](https://jira.mariadb.org/browse/MDEV-28215) | MariaDB 10.8.2 | `join_cache_level=4, join_cache_hashed=on` vs. `join_cache_level=4, join_cache_hashed=off` | No | Both returned 4 rows; EXPLAIN plans differ: Yes. |
| [MDEV-28216](https://jira.mariadb.org/browse/MDEV-28216) | MariaDB 10.8.2 | `default (outer_join_with_cache=on)` vs. `outer_join_with_cache=off` | Yes | 3 rows vs. 4 rows; EXPLAIN plans differ: Yes. |
| [MDEV-29695](https://jira.mariadb.org/browse/MDEV-29695) | MariaDB 10.8.5 | `join_cache_level=7, join_cache_incremental=on` vs. `join_cache_level=7, join_cache_incremental=off` | Yes | 3 rows vs. 4 rows; EXPLAIN plans differ: Yes. |
| [TiDB #33039](https://github.com/pingcap/tidb/issues/33039) | TiDB v5.4.0 | `HASH_JOIN(t1, t3)` vs. `MERGE_JOIN(t1, t3)` | Yes | 11 rows vs. 11 rows; EXPLAIN plans differ: Yes. |
| [TiDB #33041](https://github.com/pingcap/tidb/issues/33041) | TiDB v5.4.0 | `HASH_JOIN(t4, t3)` vs. `MERGE_JOIN(t4, t3)` | Yes | 19 rows vs. 19 rows; EXPLAIN plans differ: Yes. |
| [TiDB #33042](https://github.com/pingcap/tidb/issues/33042) | TiDB v5.4.0 | `HASH_JOIN(t3, t4, t1, t2)` vs. `MERGE_JOIN(t3, t4, t1, t2)` | Yes | 1 rows vs. 0 rows; EXPLAIN plans differ: Yes. |
| [TiDB #33046](https://github.com/pingcap/tidb/issues/33046) | TiDB v5.4.0 | `HASH_JOIN(t3, t1, t2)` vs. `MERGE_JOIN(t3, t1, t2)` | Yes | 114 rows vs. 14 rows; EXPLAIN plans differ: Yes. |

## Table 6 Row (for Comparison with Original Paper)

- **Known TQS bugs reproduced:** `8 of 10` tried

## Worked Example (MySQL #106713 — MySQL 8.0.28)

Bug: [MySQL #106713](https://bugs.mysql.com/bug.php?id=106713) (Incorrect Semi-join Execution).

- **Variant A (`default (semijoin=on)`)** returned **2** row(s):
```sql
SELECT t0.c0 FROM t0 WHERE t0.c0 IN (SELECT t0.c0 FROM t0 WHERE (t0.c0 NOT IN (SELECT t0.c0 FROM t0 WHERE t0.c0)) = (t0.c0));
```
EXPLAIN output:
```text
+----+--------------------+-------------+------------+------+---------------+------+---------+------+------+----------+--------------------------------------------+
| id | select_type        | table       | partitions | type | possible_keys | key  | key_len | ref  | rows | filtered | Extra                                      |
+----+--------------------+-------------+------------+------+---------------+------+---------+------+------+----------+--------------------------------------------+
| 1  | PRIMARY            | <subquery2> | NULL       | ALL  | NULL          | NULL | NULL    | NULL | NULL | 100.0    | NULL                                       |
| 1  | PRIMARY            | t0          | NULL       | ALL  | NULL          | NULL | NULL    | NULL | 5    | 20.0     | Using where; Using join buffer (hash join) |
| 2  | MATERIALIZED       | t0          | NULL       | ALL  | NULL          | NULL | NULL    | NULL | 5    | 20.0     | NULL                                       |
| 3  | DEPENDENT SUBQUERY | t0          | NULL       | ALL  | NULL          | NULL | NULL    | NULL | 5    | 80.0     | Using where                                |
+----+--------------------+-------------+------------+------+---------------+------+---------+------+------+----------+--------------------------------------------+
```

- **Variant B (`no_semijoin() hint`)** returned **0** row(s):
```sql
SELECT t0.c0 FROM t0 WHERE t0.c0 IN (SELECT /*+ no_semijoin() */ t0.c0 FROM t0 WHERE (t0.c0 NOT IN (SELECT t0.c0 FROM t0 WHERE t0.c0)) = (t0.c0));
```
EXPLAIN output:
```text
+----+-------------+-------+------------+------+---------------+------+---------+------+------+----------+-------------+
| id | select_type | table | partitions | type | possible_keys | key  | key_len | ref  | rows | filtered | Extra       |
+----+-------------+-------+------------+------+---------------+------+---------+------+------+----------+-------------+
| 1  | PRIMARY     | t0    | NULL       | ALL  | NULL          | NULL | NULL    | NULL | 5    | 100.0    | Using where |
| 2  | SUBQUERY    | t0    | NULL       | ALL  | NULL          | NULL | NULL    | NULL | 5    | 20.0     | Using where |
| 3  | SUBQUERY    | t0    | NULL       | ALL  | NULL          | NULL | NULL    | NULL | 5    | 80.0     | Using where |
+----+-------------+-------+------------+------+---------------+------+---------+------+------+----------+-------------+
```