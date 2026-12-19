"""Initial local setup on an unprovisioned database. No default credentials."""
from getpass import getpass
from uuid import uuid4

from django.contrib.auth.models import User
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from desk.employees import create_employee
from desk.models import Event
from shared.commands import lock_gate
from shared.errors import Problem


class Command(BaseCommand):
    help = "Provision the first business owner interactively, once."

    def handle(self, **options):
        if User.objects.exists():
            raise CommandError("Accounts already exist. Use the owner settings.")
        data = {"role": "O", "name": input("Name: ").strip(), "phone": "",
                "code": input("Employee code: ").strip(), "username": input("Username: ").strip(),
                "password": getpass("Temporary password: ")}
        if not data["name"] or data["password"] != getpass("Repeat password: "):
            raise CommandError("Check the name and password confirmation.")
        with transaction.atomic(durable=True):
            lock_gate()
            if User.objects.exists():
                raise CommandError("Accounts already exist.")
            try:
                pk, status = create_employee(None, None, data)
            except Problem as exc:
                raise CommandError(exc.data["message"]) from None
            Event.objects.create(actor_id=pk, token=uuid4(), action="bootstrap_owner",
                                 subject=f"employee:{pk}", digest="initial-owner",
                                 result={"id": pk, "status": status})
        self.stdout.write("Owner created.")
