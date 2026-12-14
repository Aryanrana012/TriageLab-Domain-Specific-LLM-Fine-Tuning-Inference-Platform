"""Offline, append-only import. Never use an archive member name as a disk path."""

import argparse
import hashlib
import json
import re
import stat
import zipfile
from pathlib import Path, PurePosixPath
from tempfile import TemporaryDirectory

from pydantic import BaseModel, Field

from .config import Q4_MODEL, Q4_SHA256, ROOT, env

HASH = r"[0-9a-f]{64}"
# Original Chapter 6 quantization report. Only these fine-tuned exports belong to this deployment.
MODEL_HASHES = {
    "95f6ad34e050310e83522bc97d056215fc70e1ee9cd446511f66d441fd983e05": "FP16",
    "99a0d25dc9370a5c27babdf49e7cb9adf7a5ff68ea55a87372154ce112dc2a9e": "Q8_0",
    Q4_SHA256: "Q4_K_M",
}
PROMPT_HASH = "8c6e8b87167ec8c345c3d2fcc57132af80c8197192f96a1ca97f659de6ca9490"
KINDS = [
    "model",
    "prompt",
    "template",
    "adapter",
    "training",
    "evaluation",
    "quantization",
    "dataset",
    "checksums",
    "other",
]


class Asset(BaseModel):
    name: str
    source: str
    kind: str = Field(pattern="^(" + "|".join(KINDS) + ")$")
    sha256: str = Field(pattern="^" + HASH + "$")
    size: int
    recorded: bool = False
    intact: bool = False
    variant: str = ""
    approved: bool = False
    local_path: str | None = None

    @property
    def path(self):
        if self.kind == "model" and self.sha256 == Q4_SHA256:
            local = ROOT / Q4_MODEL
            if local.resolve() != local:
                raise ValueError("Local model must not redirect outside its location")
            return local
        path = env.data / self.kind / self.sha256
        if not path.resolve().is_relative_to(env.data.resolve()):
            raise ValueError("Unsafe artifact directory")
        return path


def digest(path: Path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def inventory(check=False) -> list[Asset]:
    file = env.data / "manifest.json"
    rows = (
        [Asset.model_validate(x) for x in json.loads(file.read_bytes())]
        if file.exists()
        else []
    )
    for a in rows:
        a.local_path = (
            Q4_MODEL.as_posix()
            if a.kind == "model" and a.sha256 == Q4_SHA256
            else None
        )
        a.intact = check and a.path.is_file() and digest(a.path) == a.sha256
        if a.kind == "model":
            a.recorded = a.sha256 in MODEL_HASHES
            a.variant = MODEL_HASHES.get(a.sha256, a.variant)
            a.approved = a.approved and a.recorded
        if a.kind == "prompt":
            a.approved = a.approved and a.sha256 == PROMPT_HASH
        if a.intact and a.kind == "model":
            with a.path.open("rb") as f:
                a.intact = f.read(4) == b"GGUF"
    return rows


def classify(name):
    n = name.lower()
    if n.endswith(".gguf"):
        return "model"
    if n.endswith("dataset_metadata.json"):
        return "checksums"
    if "sha256" in n or "fingerprint" in n or "checksum" in n:
        return "checksums"
    if n.endswith((".safetensors", ".bin")):
        return "adapter"
    if n.endswith((".jinja", ".jinja2")) or "template" in n and n.endswith(".txt"):
        return "template"
    if "prompt" in n and n.endswith((".txt", ".md")):
        return "prompt"
    if "predic" in n or n.endswith("validation_labels.jsonl"):
        return "evaluation"
    if n.endswith(".jsonl"):
        return "dataset"
    if "quant" in n or "compression" in n:
        return "quantization"
    if any(k in n for k in ("trainer", "training", "adapter", "history", "lora")):
        return "training"
    if n.endswith((".json", ".csv")):
        return "evaluation"
    return "other"


def members(z):
    seen = set()
    total = 0
    for m in z.infolist():
        n = m.filename.replace("\\", "/")
        total += m.file_size
        if total > 4 * 1024**3 or len(seen) >= 5000 or len(n) > 512:
            raise ValueError("Archive limit")
        if (
            n.startswith("/")
            or ":" in n
            or ".." in n.split("/")
            or stat.S_ISLNK(m.external_attr >> 16)
            or n.casefold() in seen
        ):
            raise ValueError("Unsafe or duplicate member")
        seen.add(n.casefold())
        if not m.is_dir():
            yield m, n


def recorded(path):
    if path.stat().st_size > 4_000_000:
        raise ValueError("Oversized checksum list")
    s = path.read_text("utf-8-sig")
    pairs = re.findall(r"(?im)^([a-f0-9]{64})\s+\*?(.+?)\s*$", s)
    pairs.extend(
        (h, n)
        for n, h in re.findall(r'(?i)"([^"]+\.[a-z0-9]+)"\s*:\s*"([a-f0-9]{64})"', s)
    )
    if s.lstrip().startswith("{"):
        metadata = json.loads(s)
        pairs.extend(
            (h, k + ".jsonl")
            for k, h in metadata.get("fingerprints", {}).items()
            if isinstance(h, str) and re.fullmatch(HASH, h)
        )
        pairs.extend(
            (x["sha256"], x["filename"])
            for x in metadata.get("artifacts", [])
            if isinstance(x, dict) and "filename" in x and "sha256" in x
        )
    if not pairs:
        print("Unrecognized checksum format, verify manually:", path.name)
    return pairs


def save(rows):
    path = env.data / "manifest.json"
    tmp = path.with_suffix(".tmp")
    tmp.write_text(
        json.dumps([a.model_dump(exclude={"intact"}) for a in rows], indent=2), "utf8"
    )
    tmp.replace(path)


def ingest(archive: Path, inspect=False):
    env.data.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(archive) as z, TemporaryDirectory(dir=env.data) as tmp:
        rows = inventory()
        pending = []
        checks = []
        for m, n in members(z):
            kind = classify(n)
            print(kind, m.file_size, repr(n))
            if inspect:
                continue
            p = Path(tmp) / str(len(pending))
            with z.open(m) as src, p.open("xb") as dst:
                while b := src.read(1024 * 1024):
                    dst.write(b)
            if kind == "checksums":
                checks += recorded(p)
            variant = re.search(r"Q4_K_M|Q8_0|FP16|F16", n.upper())
            a = Asset(
                name=n,
                source=archive.name,
                kind=kind,
                size=m.file_size,
                sha256=digest(p),
                variant=variant[0] if variant else "",
            )
            pending.append((a, p))
        if inspect:
            return
        for h, n in checks:
            matches = [a for a, _ in pending if a.name == n]
            if not matches:
                matches = [
                    a
                    for a, _ in pending
                    if PurePosixPath(a.name).name == PurePosixPath(n).name
                ]
            if not matches:
                print("Missing checksum target", repr(n))
            for a in matches:
                if a.sha256 != h.lower():
                    raise ValueError("Fingerprint mismatch " + a.name)
                a.recorded = True
        for a, p in pending:
            a.path.parent.mkdir(exist_ok=True)
            if a.path.exists():
                if digest(a.path) != a.sha256:
                    raise ValueError("Existing artifact damaged")
            else:
                p.rename(a.path)
            if a.kind == "model" and a.sha256 not in MODEL_HASHES:
                print("Incompatible GGUF fingerprint", repr(a.name))
            if not any(x.sha256 == a.sha256 and x.kind == a.kind for x in rows):
                rows.append(a)
            print(a.kind, a.sha256)
        save(rows)
        print("Missing kinds:", sorted(set(KINDS[:-1]) - {a.kind for a in rows}))


def approve(ids):
    if ids[0] not in MODEL_HASHES or ids[1] != PROMPT_HASH:
        raise ValueError("Model or system prompt differs from the recovered experiment")
    rows = inventory(True)
    for kind, h in zip(("model", "prompt", "template"), ids, strict=True):
        a = next(
            (a for a in rows if a.kind == kind and a.sha256 == h and a.intact), None
        )
        if not a:
            raise ValueError("Missing or incompatible " + kind)
        if kind != "model":
            if a.size > 100000 or not a.path.read_text("utf8").strip():
                raise ValueError("Invalid text")
            for x in rows:
                if x.kind == kind:
                    x.approved = False
        a.approved = True
    save(rows)


def activate(h: str):
    from .gguf import template

    if h not in MODEL_HASHES:
        raise ValueError("Unknown GGUF fingerprint")
    model = next(
        (
            a
            for a in inventory(True)
            if a.kind == "model" and a.intact and a.sha256 == h
        ),
        None,
    )
    if not model:
        raise ValueError("Import the matching GGUF first")
    text = template(model.path)
    with TemporaryDirectory(dir=env.data) as tmp:
        path = Path(tmp) / ("embedded-" + h[:12] + ".zip")
        with zipfile.ZipFile(path, "w") as z:
            z.writestr("chat_template.jinja", text)
        ingest(path)
    approve([h, PROMPT_HASH, hashlib.sha256(text).hexdigest()])


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("archives", type=Path, nargs="*")
    parser.add_argument("--inspect", action="store_true")
    parser.add_argument("--approve", nargs=3, metavar=("GGUF", "PROMPT", "TEMPLATE"))
    parser.add_argument("--activate", choices=list(MODEL_HASHES))
    args = parser.parse_args()
    if args.inspect and (args.activate or args.approve):
        parser.error("Inspection cannot activate models")
    for archive in args.archives:
        ingest(archive, args.inspect)
    if args.activate:
        activate(args.activate)
    if args.approve:
        approve(args.approve)
    if not args.inspect:
        for a in inventory(True):
            print(
                a.sha256, a.kind, repr(a.name), "intact" if a.intact else "INCOMPATIBLE"
            )
