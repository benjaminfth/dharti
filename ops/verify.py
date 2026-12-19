"""One-shot local Compose checks. Stop at the first failure."""
import os
import subprocess
import sys


def run(*args, **env):
    print("+ python", *args)
    subprocess.run([sys.executable, *args], check=True, env={**os.environ, **env})


def verify():
    seed = os.environ.pop("DHARTI_SEED_DEMO", "false")
    password = os.environ.pop("DEMO_PASSWORD", "")
    if seed not in ("true", "false"):
        raise SystemExit("DHARTI_SEED_DEMO must be true or false.")
    if seed == "true" and not 12 <= len(password.strip()) <= 255:
        raise SystemExit("Set DEMO_PASSWORD to 12–255 characters for demo seeding.")

    run("planning/docs/check_contract.py")
    run("manage.py", "check", "--database", "default")
    run("manage.py", "makemigrations", "--check", "--dry-run")
    # Django builds a separate test database before touching the local schema.
    # Keep collision prompts enabled so an existing test database is never dropped.
    run("manage.py", "test")
    run("manage.py", "migrate", "--noinput")
    run("manage.py", "migrate", "--check")
    run("manage.py", "shell", "-c", "from desk.models import Gate; Gate.objects.get(pk=1)")
    if seed == "true":
        run("manage.py", "seed_demo", "--scenario", "monsoon",
            DHARTI_ENV="demo", DEMO_MODE="true", DEMO_PASSWORD=password)
    print("Verification complete. Ready to start Django.")


if __name__ == "__main__":
    try:
        verify()
    except subprocess.CalledProcessError as error:
        sys.exit(error.returncode)
