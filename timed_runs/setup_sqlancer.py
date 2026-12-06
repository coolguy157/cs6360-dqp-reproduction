"""
Clone and build SQLancer inside a Docker Maven container (no local JDK/Maven needed).
Pinned to commit a513c87 for reproducibility across teammates.
"""

from pathlib import Path
import subprocess
import sys

REPO_ROOT = Path(__file__).resolve().parent.parent
SQLANCER_DIR = REPO_ROOT / "sqlancer"
PINNED_COMMIT = "a513c87"


def main() -> int:
    if not SQLANCER_DIR.exists():
        print("[setup] Cloning sqlancer/sqlancer...")
        subprocess.run(
            ["git", "clone", "https://github.com/sqlancer/sqlancer.git", str(SQLANCER_DIR)],
            check=True,
        )
        subprocess.run(["git", "-C", str(SQLANCER_DIR), "checkout", PINNED_COMMIT], check=True)
    else:
        print(f"[setup] Found existing {SQLANCER_DIR}")

    print("[setup] Building SQLancer with Docker (maven:3.9-eclipse-temurin-17)...")
    subprocess.run(
        [
            "docker", "run", "--rm",
            "-v", f"{SQLANCER_DIR}:/workspace",
            "-w", "/workspace",
            "maven:3.9-eclipse-temurin-17",
            "mvn", "package", "-DskipTests",
        ],
        check=True,
    )

    jars = list((SQLANCER_DIR / "target").glob("sqlancer-*.jar"))
    jars = [j for j in jars if not j.name.startswith("original-")]
    if not jars:
        print("[setup] ERROR: No sqlancer-*.jar found in target/", file=sys.stderr)
        return 1
    print(f"[setup] Built: {jars[0]}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
