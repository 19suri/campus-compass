"""Supported inference destinations. Never forward a personal key to arbitrary hosts."""
from urllib.parse import urlparse


def connection_kind(base_url):
    parsed = urlparse(base_url)
    try:
        port = parsed.port
    except ValueError as error:
        raise ValueError("Use a valid AI server port.") from error
    if parsed.username or parsed.password or parsed.query or parsed.fragment or parsed.path.rstrip("/") != "/v1":
        raise ValueError("Use an AI base URL ending in /v1, without credentials, queries or fragments.")
    if parsed.hostname in ("localhost", "127.0.0.1", "::1") and parsed.scheme in ("http", "https"):
        return "local"
    if parsed.scheme == "https" and port in (None, 443):
        if parsed.hostname == "api.openai.com":
            return "openai"
        if parsed.hostname == "api.anthropic.com":
            return "claude"
    raise ValueError("Choose a loopback local AI server, https://api.openai.com/v1, or https://api.anthropic.com/v1.")


def ai_headers(kind, key):
    headers = {"Content-Type": "application/json"}
    if kind != "local" and not key:
        raise ValueError("Enter your own API key for the selected OpenAI or Claude connection.")
    if kind == "claude":
        headers.update({"x-api-key": key, "anthropic-version": "2023-06-01"})
    elif key:
        headers["Authorization"] = f"Bearer {key}"
    return headers
