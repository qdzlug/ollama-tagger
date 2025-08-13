#!/usr/bin/env python3
from __future__ import annotations

import argparse
import concurrent.futures
import json
import os
import re
import sys
import time
from collections import Counter
from dataclasses import dataclass, asdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Iterable, List, Optional, Tuple

import chardet
import requests
from tqdm import tqdm
import ollama  # <-- official client

SKIP_EXTENSIONS = {
    ".exe", ".dll", ".so", ".dylib", ".o", ".a",
    ".iso", ".img", ".qcow2", ".vmdk", ".vdi", ".dmg",
    ".zip", ".tar", ".gz", ".tgz", ".bz2", ".xz", ".7z", ".rar", ".zst",
    ".mp3", ".mp4", ".m4a", ".mkv", ".avi", ".mov", ".flac", ".wav", ".webm",
    ".jpg", ".jpeg", ".png", ".webp", ".tiff", ".bmp", ".heic", ".gif", ".svg",
    ".ttf", ".otf", ".woff", ".woff2",
    ".parquet", ".feather", ".avro",
    ".pptx", ".docx", ".xlsx",
}

DEFAULT_MAX_BYTES = 5 * 1024 * 1024
DEFAULT_MAX_CHARS_TO_SEND = 4000
DEFAULT_WORKERS = min(32, (os.cpu_count() or 4) * 2)
MAX_RETRIES = 3
RETRY_BACKOFF_SECS = 2.0

def iso_utc(ts: float) -> str:
    return datetime.fromtimestamp(ts, tz=timezone.utc).isoformat()

def is_probably_binary(sample: bytes) -> bool:
    if not sample:
        return False
    if b"\x00" in sample:
        return True
    text_bytes = bytearray({7, 8, 9, 10, 12, 13, 27} | set(range(32, 127)) | set(range(160, 256)))
    nontext = sum(1 for b in sample if b not in text_bytes)
    return (nontext / len(sample)) > 0.30

def should_skip(path: Path, max_bytes: int) -> Tuple[bool, str]:
    if not path.is_file():
        return True, "not_a_file"
    if path.suffix.lower() in SKIP_EXTENSIONS:
        return True, f"skipped_extension:{path.suffix.lower()}"
    try:
        st = path.stat()
    except OSError as e:
        return True, f"stat_error:{e}"
    if st.st_size > max_bytes:
        return True, f"too_large:{st.st_size}"
    try:
        with path.open("rb") as f:
            head = f.read(8192)
            if is_probably_binary(head):
                return True, "binary_header"
    except OSError as e:
        return True, f"read_error:{e}"
    return False, ""

def detect_and_read_text(path: Path, max_chars: int) -> Tuple[str, str]:
    data = path.read_bytes()
    det = chardet.detect(data[:1_000_000])
    encoding = det.get("encoding") or "utf-8"
    try:
        text = data.decode(encoding, errors="ignore")
    except LookupError:
        encoding = "utf-8"
        text = data.decode("utf-8", errors="ignore")
    if len(text) <= max_chars:
        return text, encoding
    head_chars = max_chars // 2
    tail_chars = max_chars - head_chars
    sample = text[:head_chars] + "\n...\n" + text[-tail_chars:]
    return sample, encoding

def build_prompt(file_path: Path, rel_dir: str, sample_text: str) -> str:
    return f"""
You are a file-tagging assistant. Read the provided file sample and suggest 3–8 concise, meaningful tags.

Return ONLY valid JSON of the form:
{{
  "tags": ["tag1", "tag2", "..."]
}}

Guidelines:
- Tags should help classify content by topic, purpose, or format (e.g., "proposal", "meeting-notes", "python", "kubernetes", "legal", "invoice", "resume", "design", "blog-draft").
- Prefer lowercase-kebab-case tags.
- Avoid personally identifiable info or secrets.
- If content is unclear, prefer generic but useful tags like "notes", "misc", "reference".

File metadata:
- name: {file_path.name}
- directory: {rel_dir}
- extension: {file_path.suffix.lower()}

--- BEGIN FILE SAMPLE ---
{sample_text}
--- END FILE SAMPLE ---
""".strip()

@dataclass
class FileResult:
    path: str
    directory: str
    name: str
    extension: str
    size_bytes: int
    atime: str
    processing_seconds: float
    tags: List[str]
    skipped_reason: Optional[str] = None
    error: Optional[str] = None
    encoding: Optional[str] = None

class LLMBackend:
    def tags_for(self, prompt: str) -> List[str]:
        raise NotImplementedError

class OllamaBackend(LLMBackend):
    """
    Uses the official ollama-python client.
    Host defaults to $OLLAMA_HOST or http://localhost:11434
    """
    def __init__(self, model: str, host: Optional[str] = None, timeout: int = 120):
        self.model = model
        self.host = (host or os.environ.get("OLLAMA_HOST", "http://localhost:11434")).rstrip("/")
        self.client = ollama.Client(host=self.host)
        self.timeout = timeout  # reserved for future per-call timeouts if added

    def tags_for(self, prompt: str) -> List[str]:
        resp = self.client.generate(model=self.model, prompt=prompt, stream=False)
        text = resp.get("response", "")
        return parse_tags_from_llm_text(text)

class OpenAICompatBackend(LLMBackend):
    def __init__(self, model: Optional[str] = None, base_url: Optional[str] = None, timeout: int = 120):
        self.api_key = os.environ.get("OPENAI_API_KEY")
        if not self.api_key:
            raise RuntimeError("OPENAI_API_KEY not set in environment.")
        self.base_url = (base_url or os.environ.get("OPENAI_BASE_URL", "https://api.openai.com/v1")).rstrip("/")
        self.model = model or os.environ.get("OPENAI_MODEL", "gpt-4o-mini")
        self.timeout = timeout

    def tags_for(self, prompt: str) -> List[str]:
        url = f"{self.base_url}/chat/completions"
        headers = {"Authorization": f"Bearer {self.api_key}"}
        payload = {
            "model": self.model,
            "messages": [
                {"role": "system", "content": "You generate helpful tags for files and respond ONLY with strict JSON."},
                {"role": "user", "content": prompt},
            ],
            "temperature": 0.2,
        }
        resp = requests.post(url, headers=headers, json=payload, timeout=self.timeout)
        resp.raise_for_status()
        data = resp.json()
        text = data["choices"][0]["message"]["content"]
        return parse_tags_from_llm_text(text)

JSON_OBJECT_RE = re.compile(r"\{.*\}", re.DOTALL)

def parse_tags_from_llm_text(text: str) -> List[str]:
    match = JSON_OBJECT_RE.search(text.strip())
    if not match:
        raise ValueError("LLM did not return JSON.")
    obj = json.loads(match.group(0).strip().strip("`"))
    tags = obj.get("tags", [])
    if not isinstance(tags, list):
        raise ValueError("JSON 'tags' is not a list.")
    norm = []
    for t in tags:
        if isinstance(t, str):
            t = re.sub(r"\s+", "-", t.strip().lower())
            t = re.sub(r"[^a-z0-9\-]+", "", t)
            if t:
                norm.append(t)
    seen, out = set(), []
    for t in norm:
        if t not in seen:
            seen.add(t)
            out.append(t)
    return out

def iter_files(root: Path) -> Iterable[Path]:
    for p in root.rglob("*"):
        if p.is_symlink():
            try:
                if p.is_file():
                    yield p
            except OSError:
                continue
            continue
        if p.is_file():
            yield p

def process_one(path: Path, root: Path, backend: LLMBackend, max_bytes: int, max_chars_to_send: int) -> FileResult:
    t0 = time.perf_counter()
    try:
        skip, reason = should_skip(path, max_bytes)
        st = path.stat()
        rel_dir = str(path.parent.relative_to(root)) if path.parent != root else "."
        atime = iso_utc(st.st_atime)

        if skip:
            return FileResult(
                path=str(path),
                directory=rel_dir,
                name=path.name,
                extension=path.suffix.lower(),
                size_bytes=st.st_size,
                atime=atime,
                processing_seconds=time.perf_counter() - t0,
                tags=[],
                skipped_reason=reason,
            )

        text, encoding = detect_and_read_text(path, max_chars_to_send)
        prompt = build_prompt(path, rel_dir, text)

        last_err = None
        for attempt in range(1, MAX_RETRIES + 1):
            try:
                tags = backend.tags_for(prompt)
                return FileResult(
                    path=str(path),
                    directory=rel_dir,
                    name=path.name,
                    extension=path.suffix.lower(),
                    size_bytes=st.st_size,
                    atime=atime,
                    processing_seconds=time.perf_counter() - t0,
                    tags=tags,
                    encoding=encoding,
                )
            except Exception as e:
                last_err = e
                if attempt < MAX_RETRIES:
                    time.sleep(RETRY_BACKOFF_SECS * attempt)
                else:
                    raise

    except Exception as e:
        return FileResult(
            path=str(path),
            directory=str(path.parent.relative_to(root)) if path.parent != root else ".",
            name=path.name,
            extension=path.suffix.lower(),
            size_bytes=path.stat().st_size if path.exists() else 0,
            atime=iso_utc(path.stat().st_atime) if path.exists() else iso_utc(time.time()),
            processing_seconds=time.perf_counter() - t0,
            tags=[],
            error=f"{type(e).__name__}: {e}",
        )

def make_backend(args) -> LLMBackend:
    if args.backend == "ollama":
        model = args.model or os.environ.get("OLLAMA_MODEL", "llama3")
        host = args.ollama_host or os.environ.get("OLLAMA_HOST")
        return OllamaBackend(model=model, host=host)
    elif args.backend == "openai":
        return OpenAICompatBackend(model=args.model, base_url=args.openai_base)
    else:
        raise ValueError(f"Unknown backend: {args.backend}")

def write_output(results: List[FileResult], out_path: Path, ndjson: bool) -> None:
    out_path.parent.mkdir(parents=True, exist_ok=True)
    if ndjson:
        with out_path.open("w", encoding="utf-8") as f:
            for r in results:
                f.write(json.dumps(asdict(r), ensure_ascii=False) + "\n")
    else:
        with out_path.open("w", encoding="utf-8") as f:
            json.dump([asdict(r) for r in results], f, ensure_ascii=False, indent=2)

def write_tag_summary(results: List[FileResult], summary_path: Path) -> None:
    counts = Counter()
    for r in results:
        counts.update(r.tags)
    payload = {
        "total_files": len(results),
        "tag_counts": dict(sorted(counts.items(), key=lambda kv: (-kv[1], kv[0]))),
    }
    summary_path.parent.mkdir(parents=True, exist_ok=True)
    with summary_path.open("w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, indent=2)

def parse_args(argv: Optional[List[str]] = None) -> argparse.Namespace:
    p = argparse.ArgumentParser(description="Tag files by content using an LLM.")
    p.add_argument("root", type=Path, help="Root directory to scan")
    p.add_argument("--backend", choices=["ollama", "openai"], default="ollama")
    p.add_argument("--model", help="Model name (e.g., 'llama3' for Ollama, 'gpt-4o-mini' for OpenAI-compatible).")
    p.add_argument("--ollama-host", help="Ollama base URL (default from $OLLAMA_HOST or http://localhost:11434).")
    p.add_argument("--openai-base", help="OpenAI-compatible base URL (default $OPENAI_BASE_URL or https://api.openai.com/v1).")
    p.add_argument("--max-bytes", type=int, default=DEFAULT_MAX_BYTES)
    p.add_argument("--max-chars", type=int, default=DEFAULT_MAX_CHARS_TO_SEND)
    p.add_argument("--workers", type=int, default=DEFAULT_WORKERS)
    p.add_argument("--out", type=Path, default=Path("tagged_files.json"))
    p.add_argument("--summary-out", type=Path, default=Path("tag_summary.json"))
    p.add_argument("--ndjson", action="store_true")
    p.add_argument("--include-ext", nargs="*")
    p.add_argument("--exclude-ext", nargs="*")
    p.add_argument("--dry-run", action="store_true")
    return p.parse_args(argv)

def iter_files(root: Path) -> Iterable[Path]:
    for p in root.rglob("*"):
        if p.is_symlink():
            try:
                if p.is_file():
                    yield p
            except OSError:
                continue
            continue
        if p.is_file():
            yield p

def main(argv: Optional[List[str]] = None) -> int:
    args = parse_args(argv)
    root = args.root.expanduser().resolve()
    if not root.exists() or not root.is_dir():
        print(f"Error: {root} is not a directory", file=sys.stderr)
        return 2

    extra_skips = {e.lower() if e.startswith(".") else f".{e.lower()}" for e in (args.exclude_ext or [])}
    include_ext = {e.lower() if e.startswith(".") else f".{e.lower()}" for e in (args.include_ext or [])} or None

    try:
        backend = make_backend(args)
    except Exception as e:
        if args.dry_run:
            backend = None
        else:
            print(f"Failed to initialize backend: {e}", file=sys.stderr)
            return 3

    candidates: List[Path] = []
    for p in iter_files(root):
        if include_ext and p.suffix.lower() not in include_ext:
            continue
        if p.suffix.lower() in extra_skips:
            continue
        candidates.append(p)

    if args.dry_run:
        rows = []
        for p in candidates:
            skip, reason = should_skip(p, args.max_bytes)
            rows.append({"path": str(p), "skip": skip, "reason": reason if skip else "", "size": p.stat().st_size if p.exists() else 0})
        print(json.dumps(rows, indent=2))
        return 0

    results: List[FileResult] = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=args.workers) as pool:
        futs = [pool.submit(process_one, p, root, backend, args.max_bytes, args.max_chars) for p in candidates]
        for fut in tqdm(concurrent.futures.as_completed(futs), total=len(futs), desc="Tagging"):
            try:
                results.append(fut.result())
            except Exception as e:
                results.append(FileResult(
                    path="(unknown)", directory=".", name="(unknown)", extension="", size_bytes=0,
                    atime=iso_utc(time.time()), processing_seconds=0.0, tags=[], error=f"unhandled: {type(e).__name__}: {e}",
                ))

    write_output(results, args.out, args.ndjson)
    write_tag_summary(results, args.summary_out)

    tagged = sum(1 for r in results if r.tags and not r.error and not r.skipped_reason)
    skipped = sum(1 for r in results if r.skipped_reason)
    errored = sum(1 for r in results if r.error and not r.skipped_reason)
    print(f"\nDone. Files: {len(results)} | Tagged: {tagged} | Skipped: {skipped} | Errors: {errored}")
    print(f"Per-file output: {args.out}")
    print(f"Tag summary:     {args.summary_out}")
    return 0

if __name__ == "__main__":
    sys.exit(main())
