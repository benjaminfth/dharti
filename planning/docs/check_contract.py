"""Run with openapi-spec-validator and openapi-schema-validator installed locally."""
from pathlib import Path

import yaml
from openapi_schema_validator import OAS30Validator
from openapi_spec_validator import validate

doc = yaml.safe_load(Path(__file__).with_name("openapi.yaml").read_text(encoding="utf-8"))
validate(doc)
paths = doc["paths"]
schemas = doc["components"]["schemas"]
validator = OAS30Validator(doc)
for name, schema in schemas.items():
    if "example" in schema:
        validator.evolve(schema=schema).validate(schema["example"])
for path, operations in paths.items():
    if path.startswith("/api/"):
        read = operations["get"]
        original = paths[path[4:]]["get"]
        for key in ("x-roles", "security", "parameters", "tags"):
            assert read[key] == original[key], (path, key)
        ref = read["responses"]["200"]["content"]["application/json"]["schema"]["$ref"]
        assert "example" in schemas[ref.split("/")[-1]]

reserve = paths["/requests/{id}/reserve/"]["post"]["requestBody"]["content"]["application/json"]
check = validator.evolve(schema=reserve["schema"])
check.validate(reserve["example"])
assert not check.is_valid(dict(reserve["example"], resources=[1, 1]))
assert not check.is_valid(dict(reserve["example"], version=0))
notice = schemas["Messages"]["example"]["items"][0]
check = validator.evolve(schema=schemas["Notice"])
for state in schemas["Notice"]["properties"]["state"]["enum"]:
    check.validate(dict(notice, state=state))
assert not check.is_valid(dict(notice, state="unknown"))
assert not validator.evolve(schema=schemas["Error"]).is_valid({"code": "forbidden"})
assert not validator.evolve(schema=schemas["WorkQuote"]).is_valid(
    dict(schemas["WorkQuote"]["example"], amount=3000)
)
print(f"{len(paths)} paths validated with examples, roles and negative cases.")
