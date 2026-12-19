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
        if claim.get("parameters"):
            content["components"] = [{"type": "body", "parameters": [
                {"type": "text", "text": value} for value in claim["parameters"]
            ]}]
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
    payload = {"messaging_product": "whatsapp", "to": phone, "type": kind, kind: content}
    if claim.get("reply_to"):
        payload["context"] = {"message_id": claim["reply_to"]}
    body = json.dumps(payload)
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


def upload_voice(raw):
    import subprocess

    import httpx
    from imageio_ffmpeg import get_ffmpeg_exe

    from .media import audio_limit

    encoded = subprocess.run([
        get_ffmpeg_exe(), "-nostdin", "-v", "error", "-protocol_whitelist", "pipe",
        "-format_whitelist", "ogg,matroska,webm,mov,mp4,m4a,3gp,3g2,mj2,wav,mp3,aac",
        "-i", "pipe:0", "-vn", "-ac", "1", "-ar", "48000", "-c:a", "libopus",
        "-b:a", "32k", "-fs", str(audio_limit()), "-f", "ogg", "pipe:1",
    ], input=raw, capture_output=True, timeout=25, check=True).stdout
    if not encoded.startswith(b"OggS") or len(encoded) >= audio_limit():
        raise ValueError("Invalid voice recording")
    version, account = os.environ["WA_GRAPH_VERSION"], os.environ["WA_PHONE_ID"]
    if not re.fullmatch(r"v[0-9]+[.]0", version) or not account.isdigit():
        raise ValueError("Invalid configuration")
    response = httpx.post(
        f"https://graph.facebook.com/{version}/{account}/media",
        headers={"Authorization": "Bearer " + os.environ["WA_ACCESS_TOKEN"]},
        data={"messaging_product": "whatsapp", "type": "audio/ogg"},
        files={"file": ("voice.ogg", encoded, "audio/ogg")}, timeout=20,
    )
    return response.raise_for_status().json()["id"]
