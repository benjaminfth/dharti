from django.contrib.auth.models import Group
from django.db import connection, transaction
from django.test import TransactionTestCase


class DatabaseSmokeTests(TransactionTestCase):
    def test_postgres_rolls_back_failed_transaction(self):
        self.assertEqual(connection.vendor, "postgresql")
        with self.assertRaisesRegex(RuntimeError, "forced failure"):
            with transaction.atomic():
                Group.objects.create(name="bootstrap-test")
                raise RuntimeError("forced failure")
        self.assertFalse(Group.objects.filter(name="bootstrap-test").exists())
