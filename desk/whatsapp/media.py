"""Fetch only account-bound Meta media. Never forward authorization on redirects."""
import json
import os
import re
from http.client import HTTPSConnection
from tempfile import TemporaryFile
from urllib.parse import urlsplit

AUDIO_TYPES = {
    "audio/ogg", "audio/opus", "audio/aac", "audio/mp4", "audio/m4a", "audio/mpeg",
    "audio/mp3", "audio/wav", "audio/webm", "audio/amr",
}


def audio_limit():
    limit = min(int(os.getenv("WHATSAPP_MAX_AUDIO_BYTES", "16777216")),
                int(os.getenv("GEMINI_MAX_INLINE_AUDIO_BYTES", "15728640")))
    if not 0 < limit <= 16777216:
        raise ValueError("Invalid audio limit")
    return limit


def _get(host, path, limit, connection):
    token = os.environ["WA_ACCESS_TOKEN"]
    timeout = int(os.getenv("WHATSAPP_REQUEST_TIMEOUT_SECONDS", "20"))
    if not token or not 1 <= timeout <= 120:
        raise ValueError("Invalid media configuration")
    client = connection(host, timeout=timeout)
    try:
        client.request("GET", path, headers={"Authorization": "Bearer " + token})
        response = client.getresponse()
        if response.status != 200 or int(response.getheader("Content-Length", "0")) > limit:
            raise ValueError("Media unavailable or too large")
        # The OS cleans up the private temporary file even on failure.
        with TemporaryFile() as staged:
            while chunk := response.read(65536):
                if staged.tell() + len(chunk) > limit:
                    raise ValueError("Oversized media")
                staged.write(chunk)
            if not staged.tell():
                raise ValueError("Empty media")
            staged.seek(0)
            return staged.read(), response.getheader("Content-Type", "")
    finally:
        client.close()


def download_audio(media_id: str, account: str, *, connection=HTTPSConnection):
    version = os.environ["WA_GRAPH_VERSION"]
    if (not re.fullmatch(r"v[0-9]+\.0", version) or not re.fullmatch("[0-9]{1,32}", media_id)
            or account != os.environ["WA_PHONE_ID"] or not re.fullmatch("[0-9]{1,32}", account)):
        raise ValueError("Invalid media reference")
    path = f"/{version}/{media_id}?phone_number_id={account}"
    raw, _ = _get("graph.facebook.com", path, 65536, connection)
    info = json.loads(raw)
    url = urlsplit(info["url"])
    if (url.scheme != "https" or url.netloc != "lookaside.fbsbx.com"
            or not url.path.startswith("/") or url.fragment or info.get("id") != media_id):
        raise ValueError("Untrusted media target")
    limit = audio_limit()
    if int(info.get("file_size", 0)) > limit:
        raise ValueError("Oversized media")
    mime = info["mime_type"].split(";", 1)[0].strip().lower()
    if mime not in AUDIO_TYPES:
        raise ValueError("Unsupported media type")
    path = url.path + ("?" + url.query if url.query else "")
    data, content_type = _get(url.netloc, path, limit, connection)
    actual = content_type.partition(";")[0].strip().lower()
    if actual not in ("", "application/octet-stream", mime):
        raise ValueError("Unexpected media type")
    if info.get("file_size") is not None and len(data) != int(info["file_size"]):
        raise ValueError("Incomplete media")
    return data, mime
