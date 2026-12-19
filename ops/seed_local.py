"""Seed a local Compose demo, keeping the disposable password out of command lines."""
import argparse
import os
from pathlib import Path
from secrets import token_hex
import subprocess

parser = argparse.ArgumentParser()
parser.add_argument("-p", "--project", default="dharti-a00")
parser.add_argument("--day")
args = parser.parse_args()
root = Path(__file__).resolve().parents[1]
credentials = root / ".env.demo"
if not credentials.exists():
    with credentials.open("x", encoding="ascii") as file:
        file.write(f"DEMO_PASSWORD={token_hex(18)}\n")
key, _, password = credentials.read_text(encoding="ascii").strip().partition("=")
if key != "DEMO_PASSWORD" or not password or "\n" in password:
    raise SystemExit("Expected only DEMO_PASSWORD in .env.demo")
command = [
    "docker", "compose", "-p", args.project, "exec", "-T",
    "-e", "DHARTI_ENV=demo", "-e", "DEMO_MODE=true", "-e", "DEMO_PASSWORD",
    "web", "python", "manage.py", "seed_demo", "--scenario", "monsoon",
]
if args.day:
    command.extend(["--day", args.day])
subprocess.run(command, check=True, cwd=root, env={**os.environ, "DEMO_PASSWORD": password})
