"""Server transport. Only a committed desk claim may supply the recipient."""
import json
import os
import re
from http.client import HTTPSConnection, HTTPException


def submit(claim, *, connection=HTTPSConnection):
    phone = claim["phone"]
    if not (claim["verified"] is True and claim["consent"] is True
            and claim["opted_out"] is False and claim["authorized"] is True
            and re.fullmatch(r"[1-9][0-9]{7,14}", phone)):
        return "blocked", None
    kind = claim["type"]
    if kind == "template" and claim["approved"] is True:
        content = {"name": claim["name"], "language": {"code": claim["language"]}}
    elif kind == "text" and claim["in_window"] is True and 0 < len(claim["body"]) <= 4096:
        content = {"body": claim["body"]}
    elif kind == "audio" and claim["in_window"] is True and claim["voice"] is True:
        content = {"id": claim["media_id"], "voice": True}
    else:
        return "blocked", None
    version, account = os.environ["WA_GRAPH_VERSION"], os.environ["WA_PHONE_ID"]
    if not re.fullmatch(r"v[0-9]+[.]0", version) or not re.fullmatch("[0-9]+", account):
        raise ValueError("Invalid Meta configuration")
    headers = {"Authorization": "Bearer " + os.environ["WA_ACCESS_TOKEN"],
               "Content-Type": "application/json"}
    body = json.dumps({"messaging_product": "whatsapp", "to": phone,
                       "type": kind, kind: content})
    client = connection("graph.facebook.com", timeout=10)
    try:
        client.request("POST", f"/{version}/{account}/messages", body, headers)
        response = client.getresponse()
        if response.status == 429:
            return "rate_limited", None
        if 400 <= response.status < 500 and response.status != 408:
            return "failed", None
        if response.status == 200:
            mid = json.loads(response.read())["messages"][0]["id"]
            if isinstance(mid, str) and mid:
                return "accepted", mid
    except (OSError, HTTPException, ValueError, KeyError, IndexError, TypeError):
        pass
    finally:
        client.close()
    return "uncertain", None
