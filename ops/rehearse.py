"""Rehearse recovery against a new private database on the local Compose host."""
import os
from pathlib import Path
import secrets
import subprocess

ROOT = Path(__file__).resolve().parents[1]
DB = ["docker", "compose", "exec", "-T", "db"]
USER = ["-U", "dharti"]
TABLES = r"""
SELECT format('SELECT %L AS name, count(*) FROM %I.%I;', tablename, schemaname, tablename)
FROM pg_tables WHERE schemaname='public' ORDER BY tablename
\gexec
"""


def run(args, **kwargs):
    return subprocess.run(args, cwd=ROOT, check=True, **kwargs)


def counts(name):
    result = run(DB + ["psql", *USER, "-XAt", "-v", "ON_ERROR_STOP=1", "-d", name],
                 input=TABLES.encode(), stdout=subprocess.PIPE)
    return dict(line.split("|") for line in result.stdout.decode().splitlines())


def rehearse():
    key, _, password = (ROOT / ".env.demo").read_text(encoding="ascii").strip().partition("=")
    if key != "DEMO_PASSWORD" or not password or "\n" in password:
        raise SystemExit("Use the private demo credentials created by ops/seed_local.py.")
    name = "rehearsal_" + secrets.token_hex(6)
    expected = counts("dharti")
    if expected.get("desk_gate") != "1" or expected.get("desk_farmer") != "1200":
        raise SystemExit("Expected a seeded monsoon demo. Check the Compose project.")
    # The archive stays in memory. Never restore over an existing database.
    archive = run(DB + ["pg_dump", *USER, "-Fc", "dharti"], stdout=subprocess.PIPE).stdout
    run(DB + ["createdb", *USER, name])
    print("Private rehearsal database", name, flush=True)
    run(DB + ["pg_restore", *USER, "--single-transaction", "--exit-on-error", "-d", name],
        input=archive)
    if counts(name) != expected:
        raise SystemExit("Counts differ. Pause local writes and rerun with a new database.")
    print("Matched", len(expected), "table counts including", expected["desk_request"], "requests.")
    run(["docker", "compose", "exec", "-T", "-e", "DEMO_PASSWORD", "-e", "RECOVERY_DB",
         "web", "python", "-"], input=(ROOT / "ops/recovery_smoke.py").read_bytes(),
        env={**os.environ, "DEMO_PASSWORD": password, "RECOVERY_DB": name})


if __name__ == "__main__":
    rehearse()
