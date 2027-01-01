"""Download official free Quaternius animation packs without an account."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import zipfile

import requests

PROJECT = Path(__file__).resolve().parents[2]
OUT_ROOT = PROJECT / "SourceAssets" / "Animations" / "Quaternius"
PACKS = {
    "ual1": {
        "page": "https://quaternius.itch.io/universal-animation-library",
        "upload_id": 17958403,
        "sha256": "cc73fc4e495b82958207316596317a3f40b9fa38065bde1027937452da537724",
        "zip": "Universal_Animation_Library_Standard.zip",
    },
    "ual2": {
        "page": "https://quaternius.itch.io/universal-animation-library-2",
        "upload_id": 17958478,
        "sha256": "4008ea208a604773a2b2177d965f0f5d3195498b5bf838c3f5785d68e95f2a68",
        "zip": "Universal_Animation_Library_2_Standard.zip",
    },
}


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("pack", choices=sorted(PACKS))
    args = parser.parse_args()
    spec = PACKS[args.pack]
    out = OUT_ROOT / args.pack.upper()
    out.mkdir(parents=True, exist_ok=True)
    archive = out / spec["zip"]

    if not archive.exists() or sha256(archive) != spec["sha256"]:
        endpoint = f"{spec['page']}/file/{spec['upload_id']}?source=game_download&as_props=1"
        response = requests.post(endpoint, timeout=30)
        response.raise_for_status()
        payload = response.json()
        signed_url = payload.get("url")
        if not signed_url:
            raise RuntimeError(f"Official itch.io response has no download URL: {payload}")
        with requests.get(signed_url, stream=True, timeout=60) as download:
            download.raise_for_status()
            with archive.open("wb") as stream:
                for chunk in download.iter_content(1024 * 1024):
                    if chunk:
                        stream.write(chunk)

    actual_hash = sha256(archive)
    if actual_hash != spec["sha256"]:
        raise RuntimeError(f"Unexpected archive hash for {archive}: {actual_hash}")

    extracted = out / "extracted"
    extracted.mkdir(exist_ok=True)
    with zipfile.ZipFile(archive) as bundle:
        for member in bundle.infolist():
            target = (extracted / member.filename).resolve()
            if extracted.resolve() not in target.parents and target != extracted.resolve():
                raise RuntimeError(f"Unsafe archive path: {member.filename}")
        bundle.extractall(extracted)
        names = bundle.namelist()

    report = {
        "pack": args.pack.upper(),
        "source": spec["page"],
        "archive": str(archive),
        "sha256": actual_hash,
        "files": names,
    }
    (out / "download_report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps({"pack": args.pack.upper(), "archive": str(archive), "sha256": actual_hash, "files": len(names)}, indent=2))


if __name__ == "__main__":
    main()
