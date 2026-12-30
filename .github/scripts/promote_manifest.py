#!/usr/bin/env python3
"""Turn the signed beta manifest of one version into the signed stable one.

The channel is part of the signed payload, so the file cannot just be copied.
Nothing else changes. Refuses a manifest that is not ours, not the requested
version, older than what stable offers, or that does not match the release files.
"""

import argparse
import base64
import json
import os
from pathlib import Path

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from packaging.version import Version


def main() -> None:
    parser = argparse.ArgumentParser()
    for name in ("version", "repo"):
        parser.add_argument(f"--{name}", required=True)
    for name in ("manifest", "signature", "tauri", "assets", "current", "output-dir"):
        parser.add_argument(f"--{name}", required=True, type=Path)
    args = parser.parse_args()

    key = Ed25519PrivateKey.from_private_bytes(
        base64.b64decode(os.environ["UPDATE_SIGNING_KEY"].strip(), validate=True)
    )
    raw = args.manifest.read_bytes()
    # Raises InvalidSignature when the file was not signed with our key.
    key.public_key().verify(base64.b64decode(args.signature.read_text().strip()), raw)
    manifest = json.loads(raw)
    tauri = json.loads(args.tauri.read_text(encoding="utf-8"))
    if manifest["channel"] != "beta":
        raise SystemExit(f"expected a beta manifest, got {manifest['channel']}")
    for name, payload in (("manifest", manifest), ("tauri feed", tauri)):
        if payload["version"] != args.version:
            raise SystemExit(f"{name} is for {payload['version']}, not {args.version}")
    current = json.loads(args.current.read_text(encoding="utf-8"))["version"]
    if Version(args.version) < Version(current):
        raise SystemExit(f"stable already offers {current}, refusing to go back to {args.version}")

    assets = {a["name"]: a for a in json.loads(args.assets.read_text(encoding="utf-8"))}
    base = f"https://github.com/{args.repo}/releases/download/v{args.version}/"
    for item in manifest["artifacts"].values():
        asset = assets.get(item["filename"])
        if (
            item["url"] != base + item["filename"]
            or asset is None
            or asset["size"] != item["size"]
            or asset["digest"] != "sha256:" + item["sha256"]
        ):
            raise SystemExit(f"{item['filename']}: the release file does not match the manifest")
    for item in tauri["platforms"].values():
        name = item["url"].rsplit("/", 1)[-1]
        if item["url"] != base + name or name not in assets:
            raise SystemExit(f"{item['url']}: not a file of this release")

    manifest["channel"] = "stable"
    signed = json.dumps(manifest, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode()
    args.output_dir.mkdir(parents=True, exist_ok=True)
    (args.output_dir / "manifest.json").write_bytes(signed)
    (args.output_dir / "manifest.sig").write_text(base64.b64encode(key.sign(signed)).decode() + "\n")
    (args.output_dir / "tauri-latest.json").write_bytes(args.tauri.read_bytes())
    print(f"stable: {current} -> {args.version}, {len(manifest['artifacts'])} files checked")


if __name__ == "__main__":
    main()
