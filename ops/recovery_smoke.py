"""Run via rehearse.py in the web container, pointing only at its restored DB."""
import os
import re
import socket
import time
from urllib.parse import urlencode, urlsplit

import django

name = os.environ["RECOVERY_DB"]
db = urlsplit(os.environ["DATABASE_URL"])
if not re.fullmatch("rehearsal_[0-9a-f]{12}", name) or db.hostname != "db":
    raise SystemExit("Expected a private recovery database.")
os.environ["DATABASE_URL"] = db._replace(path="/" + name).geturl()
os.environ["DJANGO_SETTINGS_MODULE"] = "config.settings"
django.setup()

from django.db import connection, transaction
from django.test import Client
from shared.permissions import LANDINGS

with connection.cursor() as cursor:
    cursor.execute("SELECT current_database()")
    if cursor.fetchone()[0] != name:
        raise SystemExit("Wrong database.")


def deny_network(*args, **kwargs):
    raise RuntimeError("Unexpected outbound connection in local fallback")


# Reuse the already open PostgreSQL connection and local Django test client.
socket.socket.connect = deny_network
socket.getaddrinfo = deny_network
password = os.environ.pop("DEMO_PASSWORD")
with transaction.atomic():
    for role, user in zip("DOFM", ("dispatcher", "owner", "operator01", "mechanic")):
        client = Client(enforce_csrf_checks=True, HTTP_HOST="localhost")
        start = time.perf_counter()
        client.get("/login/")
        response = client.post("/login/", urlencode({"username": user, "password": password}),
                               content_type="application/x-www-form-urlencoded",
                               HTTP_X_CSRFTOKEN=client.cookies["csrftoken"].value)
        if response.status_code != 302 or response.url != LANDINGS[role]:
            raise SystemExit(f"{role} login failed")
        page = client.get(response.url)
        if page.status_code != 200 or "no-store" not in page["Cache-Control"]:
            raise SystemExit(f"{role} landing failed")
        print(role, response.url, round(1000 * (time.perf_counter() - start)), "ms")
        if role != "O" and client.get("/owner/").status_code != 403:
            raise SystemExit("Unexpected owner access")
    transaction.set_rollback(True)
