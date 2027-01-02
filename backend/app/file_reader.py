"""Read files for the MCP tools, so long text goes from disk to Toksnip without passing through the
AI model first. Only files inside the allowed folders are read, and secret-looking files never are.

Allowed folders: TOKSNIP_ALLOWED_DIRS (separated by the system path separator), otherwise the
folder the MCP host started the server in. If that is the filesystem root, as some desktop hosts do,
the home folder is used instead.
"""
import os
import re
import zipfile
from pathlib import Path

MAX_FILE_BYTES = 50 * 1024 * 1024
TEXT_SUFFIXES = {".txt", ".log", ".md", ".markdown", ".csv", ".tsv", ".json", ".jsonl", ".yaml", ".yml",
                 ".xml", ".html", ".htm", ".rst", ".ini", ".toml", ".out", ".err", ".trace", ""}
LOG_SUFFIXES = {".log", ".out", ".err", ".trace"}

_SECRET_NAME = re.compile(
    r"^(?:\.env(?:\..*)?|.*\.(?:pem|key|p12|pfx|keystore|jks|kdbx)|id_(?:rsa|dsa|ecdsa|ed25519)(?:\.pub)?|"
    r"_?\.?netrc|\.pgpass|\.npmrc|\.pypirc|\.?(?:git-)?credentials(?:\..*)?|.*_credentials\.json|.*secret.*|"
    r"\.claude\.json(?:\..*)?|\.my\.cnf|\.vault-token|\.[a-z_]*history)$", re.I)
_SECRET_DIRS = {".ssh", ".aws", ".gnupg", ".kube", ".docker", "keychains", ".password-store", ".git", ".azure", ".terraform.d"}
# Sign-in files with an ordinary name, told apart by the folder they are in.
_SECRET_PATHS = {(".codex", "auth.json"), ("gh", "hosts.yml"), ("gcloud", "credentials.db"), ("gcloud", "access_tokens.db"),
                 (".m2", "settings.xml"), (".composer", "auth.json"), ("composer", "auth.json")}


class FileRefused(ValueError):
    """The file is outside the allowed folders, looks secret, or cannot be read as text."""


def allowed_roots() -> list[Path]:
    configured = os.getenv("TOKSNIP_ALLOWED_DIRS", "")
    roots = [Path(p).expanduser() for p in configured.split(os.pathsep) if p.strip()]
    if not roots:
        cwd = Path.cwd()
        roots = [Path.home() if cwd == Path(cwd.anchor) else cwd]
    return [r.resolve() for r in roots]


def resolve(path: str) -> Path:
    roots = allowed_roots()
    candidate = Path(path).expanduser()
    if not candidate.is_absolute():
        candidate = roots[0] / candidate
    target = candidate.resolve()
    if not any(target == r or r in target.parents for r in roots):
        shown = ", ".join(str(r) for r in roots)
        raise FileRefused(f"{path} is outside the folders Toksnip may read ({shown}). "
                          "Set TOKSNIP_ALLOWED_DIRS to allow another folder.")
    parts = {p.lower() for p in target.relative_to(target.anchor).parts[:-1]}
    if (_SECRET_NAME.match(target.name) or parts & _SECRET_DIRS
            or (target.parent.name.lower(), target.name.lower()) in _SECRET_PATHS):
        raise FileRefused(f"{target.name} looks like a secret or credentials file, so Toksnip will not read it.")
    if not target.is_file():
        raise FileRefused(f"{path} is not a file (looked for {target}). Give the full path.")
    if target.stat().st_size > MAX_FILE_BYTES:
        raise FileRefused(f"{path} is over 50 MB. Use tail_lines to read the end of it.")
    return target


def _pdf_text(path: Path) -> str:
    try:
        from pypdf import PdfReader
    except ImportError as exc:
        raise FileRefused("Reading PDFs needs the pypdf package (pip install pypdf).") from exc
    try:
        reader = PdfReader(str(path))
        if reader.is_encrypted:
            raise FileRefused("This PDF is password protected.")
        text = "\n\n".join((page.extract_text() or "").strip() for page in reader.pages)
    except FileRefused:
        raise
    except Exception as exc:
        raise FileRefused("This PDF could not be read. It may be damaged.") from exc
    if not text.strip():
        raise FileRefused("No text found in this PDF. It is probably a scan, which cannot be read.")
    return text


def _docx_text(path: Path) -> str:
    try:
        with zipfile.ZipFile(path) as archive:
            xml = archive.read("word/document.xml").decode("utf-8", "replace")
    except (zipfile.BadZipFile, KeyError) as exc:
        raise FileRefused("This Word file could not be read. Save it as .docx and try again.") from exc
    paragraphs = []
    for para in re.findall(r"<w:p[ >].*?</w:p>", xml, re.S):
        para = re.sub(r"<w:tab/>", "\t", para)
        para = re.sub(r"<w:br/>", "\n", para)
        text = "".join(re.findall(r"<w:t(?: [^>]*)?>([^<]*)</w:t>", para))
        paragraphs.append(text)
    text = "\n".join(paragraphs)
    for entity, char in (("&lt;", "<"), ("&gt;", ">"), ("&quot;", '"'), ("&apos;", "'"), ("&amp;", "&")):
        text = text.replace(entity, char)
    return re.sub(r"\n{3,}", "\n\n", text).strip()


def text_of(target: Path) -> str:
    """The text of a file the caller may already read: no folder or secret checks here."""
    suffix = target.suffix.lower()
    if suffix == ".pdf":
        return _pdf_text(target)
    if suffix == ".docx":
        return _docx_text(target)
    if suffix == ".doc":
        raise FileRefused("Old .doc files are not supported. Save it as .docx.")
    raw = target.read_bytes()
    if b"\x00" in raw[:8192]:
        raise FileRefused(f"{target.name} does not look like a text file.")
    return raw.decode("utf-8", "replace").replace("\r\n", "\n")


def read_text(path: str, tail_lines: int = 0) -> tuple[Path, str, bool]:
    """(resolved path, text, looks like a log by its name)."""
    target = resolve(path)
    text = text_of(target)
    if tail_lines > 0:
        text = "\n".join(text.split("\n")[-tail_lines:])
    if not text.strip():
        raise FileRefused(f"{target.name} has no text.")
    return target, text, target.suffix.lower() in LOG_SUFFIXES
