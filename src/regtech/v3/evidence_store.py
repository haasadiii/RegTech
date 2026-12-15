"""Safe storage of (synthetic) evidence files.

Controls implemented:
* extension allow-list AND content sniffing (magic bytes) must agree;
* any dangerous extension anywhere in the name is rejected (``invoice.pdf.exe``);
* Office files must be OOXML without macros (no ``vbaProject.bin``) and must not be zip bombs;
* text formats must be valid UTF-8 without NUL bytes; JSON must parse;
* PDF files containing JavaScript / launch actions are rejected;
* size limit (configurable, default 5 MB) and no empty files;
* the stored file name is generated (``<EVD-ID>/v<n>_<sha8>.<ext>``); the user's
  file name is kept only as escaped metadata, so path traversal is impossible;
* the resolved target path is checked to stay inside the store directory;
* SHA-256 is computed on the exact bytes stored and re-verified on demand.
"""

from __future__ import annotations

import hashlib
import io
import json
import re
import unicodedata
import zipfile
from dataclasses import dataclass
from pathlib import Path

ALLOWED = {
    ".pdf": "pdf",
    ".png": "png",
    ".jpg": "jpeg",
    ".jpeg": "jpeg",
    ".txt": "text",
    ".csv": "text",
    ".md": "text",
    ".json": "json",
    ".xlsx": "ooxml",
    ".docx": "ooxml",
}
DANGEROUS = {
    ".exe",
    ".dll",
    ".bat",
    ".cmd",
    ".com",
    ".scr",
    ".js",
    ".vbs",
    ".ps1",
    ".sh",
    ".jar",
    ".msi",
    ".hta",
    ".html",
    ".htm",
    ".svg",
    ".xlsm",
    ".docm",
    ".pptm",
    ".php",
    ".py",
    ".lnk",
    ".iso",
    ".zip",
    ".7z",
    ".rar",
}
MAGIC = {"pdf": [b"%PDF-"], "png": [b"\x89PNG\r\n\x1a\n"], "jpeg": [b"\xff\xd8\xff"], "ooxml": [b"PK\x03\x04"]}
MAX_ZIP_RATIO = 100  # uncompressed / compressed
MAX_ZIP_UNCOMPRESSED = 50 * 1024 * 1024


class UploadRejected(ValueError):
    """Raised with a user-safe message when a file fails validation."""


@dataclass(frozen=True)
class ValidatedFile:
    data: bytes
    extension: str
    detected_type: str
    sha256: str
    display_name: str


def safe_display_name(name: str) -> str:
    """Basename only, normalised, limited charset. Used for display/metadata, never as a path."""
    name = unicodedata.normalize("NFKC", str(name)).replace("\\", "/").split("/")[-1]
    name = re.sub(r"[^A-Za-z0-9._ \-()]", "_", name).strip(" .")
    return (name or "file")[:120]


def validate_upload(filename: str, data: bytes, max_bytes: int) -> ValidatedFile:
    if not isinstance(data, (bytes, bytearray)):
        raise UploadRejected("no file content received")
    data = bytes(data)
    if len(data) == 0:
        raise UploadRejected("empty file")
    if len(data) > max_bytes:
        raise UploadRejected(
            f"file exceeds the {max_bytes // (1024 * 1024) or max_bytes} MB limit"
            if max_bytes >= 1024 * 1024
            else "file too large"
        )
    display = safe_display_name(filename)
    lowered = str(filename).lower()
    suffixes = re.findall(r"\.[a-z0-9]{1,5}", lowered.replace("\\", "/").split("/")[-1])
    if not suffixes:
        raise UploadRejected("file has no extension")
    if any(s in DANGEROUS for s in suffixes):
        raise UploadRejected("file type not allowed")
    ext = suffixes[-1]
    if ext not in ALLOWED:
        raise UploadRejected(f"unsupported file type {ext}; allowed: {', '.join(sorted(ALLOWED))}")
    kind = ALLOWED[ext]
    if kind in MAGIC and not any(data.startswith(m) for m in MAGIC[kind]):
        raise UploadRejected("file content does not match its extension")
    if kind == "pdf":
        head = data[:2_000_000]
        if re.search(rb"/(JavaScript|JS|Launch|EmbeddedFile|OpenAction)\b", head):
            raise UploadRejected("PDF contains active content (JavaScript, launch actions or embedded files)")
    if kind == "ooxml":
        _check_ooxml(data, ext)
    if kind in ("text", "json"):
        if b"\x00" in data:
            raise UploadRejected("binary content in a text file")
        try:
            text = data.decode("utf-8")
        except UnicodeDecodeError:
            raise UploadRejected("text files must be UTF-8") from None
        if kind == "json":
            try:
                json.loads(text)
            except json.JSONDecodeError:
                raise UploadRejected("invalid JSON") from None
    return ValidatedFile(
        data, ext, kind if kind != "ooxml" else ext.lstrip("."), hashlib.sha256(data).hexdigest(), display
    )


def _check_ooxml(data: bytes, ext: str) -> None:
    try:
        zf = zipfile.ZipFile(io.BytesIO(data))
    except zipfile.BadZipFile:
        raise UploadRejected("corrupt Office file") from None
    names = zf.namelist()
    if "[Content_Types].xml" not in names:
        raise UploadRejected("not an Office Open XML document")
    if any(n.lower().endswith("vbaproject.bin") for n in names):
        raise UploadRejected("macro-enabled documents are not accepted")
    if any(n.startswith("/") or ".." in n.split("/") for n in names):
        raise UploadRejected("archive contains unsafe paths")
    total = sum(i.file_size for i in zf.infolist())
    if total > MAX_ZIP_UNCOMPRESSED or total > MAX_ZIP_RATIO * max(len(data), 1):
        raise UploadRejected("archive expands too much (possible zip bomb)")
    expected = "xl/" if ext == ".xlsx" else "word/"
    if not any(n.startswith(expected) for n in names):
        raise UploadRejected("Office file content does not match its extension")


class EvidenceStore:
    def __init__(self, base_dir: Path, max_bytes: int):
        self.base = Path(base_dir).resolve()
        self.base.mkdir(parents=True, exist_ok=True)
        self.max_bytes = max_bytes

    def _target(self, evidence_id: str, version: int, vf: ValidatedFile) -> Path:
        if not re.fullmatch(r"EVD-\d{3}", evidence_id):
            raise UploadRejected("invalid evidence id")
        target = (self.base / evidence_id / f"v{version}_{vf.sha256[:12]}{vf.extension}").resolve()
        if self.base not in target.parents:  # defence in depth against traversal
            raise UploadRejected("invalid storage path")
        return target

    def save(self, evidence_id: str, version: int, filename: str, data: bytes) -> tuple[ValidatedFile, str]:
        vf = validate_upload(filename, data, self.max_bytes)
        target = self._target(evidence_id, version, vf)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(vf.data)
        return vf, str(target.relative_to(self.base))

    def path_for(self, stored_name: str) -> Path:
        p = (self.base / stored_name).resolve()
        if self.base not in p.parents:
            raise UploadRejected("invalid storage path")
        return p

    def verify(self, stored_name: str, expected_sha256: str) -> bool:
        p = self.path_for(stored_name)
        return p.exists() and hashlib.sha256(p.read_bytes()).hexdigest() == expected_sha256

    def read(self, stored_name: str) -> bytes:
        return self.path_for(stored_name).read_bytes()
