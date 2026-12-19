"""Validate the standalone C01 preview against A01 using the contract tools."""
import json
import re
from pathlib import Path

import yaml
from openapi_schema_validator import OAS30Validator

from desk.whatsapp.readiness import notice_example


def check():
    doc = yaml.safe_load(Path("planning/docs/openapi.yaml").read_text(encoding="utf8"))
    schemas = doc["components"]["schemas"]
    page = Path("mobile/release/c01/work.html").read_text(encoding="utf8")
    work = json.loads(re.search(r'id="work">([^<]+)', page).group(1))
    assert work == schemas["Work"]["example"]
    notice = notice_example()
    assert dict(notice, body="Booking 41") == schemas["Messages"]["example"]["items"][0]
    for name, data in [("Work", work), ("Notice", notice)]:
        OAS30Validator(doc).evolve(schema=schemas[name]).validate(data)
    print("Work and Hindi notice fixtures match OpenAPI")


if __name__ == "__main__":
    check()
