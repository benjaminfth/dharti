"""Generate local Compose credentials once, without printing or replacing them."""
from pathlib import Path
from secrets import token_hex

path = Path(__file__).resolve().parents[1] / ".env"
try:
    with path.open("x", encoding="ascii") as env:
        env.write(f"DJANGO_SECRET_KEY={token_hex(48)}\n")
        env.write(f"POSTGRES_PASSWORD={token_hex(32)}\n")
except FileExistsError:
    raise SystemExit("Existing .env left unchanged.")
