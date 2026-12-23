import json
import os
import urllib.error
import urllib.request

# The original address, kept because it answers directly and never redirects.
DEFAULT_BASE_URL = "https://toksnip.vercel.app/api"


class ToksnipError(RuntimeError):
    pass


class Toksnip:
    """The hosted API (needs a key from your Toksnip account)."""

    def __init__(self, api_key=None, base_url=None, timeout=30):
        self.api_key = api_key or os.getenv("TOKSNIP_API_KEY")
        if not self.api_key:
            raise ToksnipError("Pass api_key= or set TOKSNIP_API_KEY.")
        self.base_url = (base_url or os.getenv("TOKSNIP_BASE_URL") or DEFAULT_BASE_URL).rstrip("/")
        self.timeout = timeout

    def compress(self, text, **options):
        body = json.dumps({"text": text, "method": "auto", **options}).encode()
        request = urllib.request.Request(
            f"{self.base_url}/v1/compress", data=body, method="POST",
            headers={"Authorization": f"Bearer {self.api_key}", "Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(request, timeout=self.timeout) as response:
                return json.load(response)
        except urllib.error.HTTPError as exc:
            try:
                detail = json.load(exc).get("detail")
            except Exception:
                detail = None
            raise ToksnipError(f"Toksnip API {exc.code}: {detail or exc.reason}") from exc
        except (urllib.error.URLError, TimeoutError) as exc:
            raise ToksnipError(f"Could not reach Toksnip: {exc}") from exc


class LocalToksnip:
    """Compress on this machine with the installed `toksnip` package; nothing leaves the computer."""

    def __init__(self):
        try:
            from toksnip import services  # the PyPI package
        except ImportError:
            try:
                from app import services  # a checkout of the backend
            except ImportError as exc:
                raise ToksnipError("Install the toksnip package for local compression.") from exc
        self._services = services

    def compress(self, text, **options):
        options = {"method": "auto", "tokenizers": ["gpt-4o"], **options}
        if "tokenizers" in options:
            options["tokenizer_ids"] = options.pop("tokenizers")
        try:
            return self._services.compress_prompt(text, **options)
        except (self._services.ServiceInputError, self._services.ServiceDependencyError) as exc:
            raise ToksnipError(str(exc)) from exc
