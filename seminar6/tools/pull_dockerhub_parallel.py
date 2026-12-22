#!/usr/bin/env python3

import argparse
import concurrent.futures
import hashlib
import json
import math
import os
from pathlib import Path
import tarfile
import threading
import time
import urllib.error
import urllib.request


CHUNK = 4 * 1024 * 1024
WORKERS = 24


def sha256(path):
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        while block := stream.read(CHUNK):
            digest.update(block)
    return "sha256:" + digest.hexdigest()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("repository", help="Docker Hub repo, e.g. kicbase/stable")
    parser.add_argument("tag")
    parser.add_argument("archive", type=Path)
    args = parser.parse_args()
    repository = args.repository if "/" in args.repository else "library/" + args.repository
    base = f"https://registry-1.docker.io/v2/{repository}"
    work = args.archive.with_suffix(".oci")
    lock = threading.Lock()
    state = {"token": ""}

    def refresh_token():
        url = f"https://auth.docker.io/token?service=registry.docker.io&scope=repository:{repository}:pull"
        with urllib.request.urlopen(url, timeout=30) as response:
            state["token"] = json.load(response)["token"]

    def fetch(url, headers=None):
        for attempt in range(4):
            request = urllib.request.Request(url, headers={
                "Authorization": "Bearer " + state["token"],
                "Accept": "application/vnd.oci.image.index.v1+json, application/vnd.docker.distribution.manifest.list.v2+json, application/vnd.oci.image.manifest.v1+json, application/vnd.docker.distribution.manifest.v2+json",
                **(headers or {}),
            })
            try:
                with urllib.request.urlopen(request, timeout=120) as response:
                    return response.status, response.read()
            except urllib.error.HTTPError as error:
                if error.code == 401 and attempt < 3:
                    with lock:
                        refresh_token()
                elif attempt == 3:
                    raise
                else:
                    time.sleep(attempt + 1)
            except Exception:
                if attempt == 3:
                    raise
                time.sleep(attempt + 1)
        raise RuntimeError("download failed")

    def blob_path(digest):
        algorithm, value = digest.split(":", 1)
        if algorithm != "sha256" or len(value) != 64:
            raise ValueError("unsupported image digest")
        return work / "blobs" / "sha256" / value

    def save_manifest(descriptor):
        _, data = fetch(f"{base}/manifests/{descriptor['digest']}")
        path = blob_path(descriptor["digest"])
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
        if sha256(path) != descriptor["digest"]:
            raise RuntimeError("manifest digest mismatch")
        return json.loads(data)

    def download_blob(descriptor):
        digest = descriptor["digest"]
        size = descriptor["size"]
        path = blob_path(digest)
        path.parent.mkdir(parents=True, exist_ok=True)
        if path.exists() and path.stat().st_size == size and sha256(path) == digest:
            print(f"cached and verified {digest} ({size} bytes)", flush=True)
            return
        print(f"downloading {digest} ({size} bytes, {WORKERS} connections)", flush=True)
        fd = os.open(path, os.O_CREAT | os.O_RDWR | os.O_TRUNC, 0o644)
        os.ftruncate(fd, size)
        count = math.ceil(size / CHUNK)
        completed = 0
        started = time.monotonic()

        def part(index):
            nonlocal completed
            first = index * CHUNK
            last = min(size, first + CHUNK) - 1
            status, data = fetch(f"{base}/blobs/{digest}", {"Range": f"bytes={first}-{last}"})
            if status != 206 or len(data) != last - first + 1:
                raise RuntimeError(f"invalid blob range {index}: HTTP {status}, {len(data)} bytes")
            if os.pwrite(fd, data, first) != len(data):
                raise RuntimeError("short write")
            with lock:
                completed += 1
                if completed % 12 == 0 or completed == count:
                    print(f"  {completed}/{count} parts in {time.monotonic() - started:.0f}s", flush=True)

        try:
            with concurrent.futures.ThreadPoolExecutor(max_workers=WORKERS) as pool:
                list(pool.map(part, range(count)))
        finally:
            os.close(fd)
        if sha256(path) != digest:
            raise RuntimeError(f"SHA-256 mismatch: {digest}")
        print(f"verified {digest}", flush=True)

    refresh_token()
    _, index_data = fetch(f"{base}/manifests/{args.tag}")
    index = json.loads(index_data)
    if "manifests" in index:
        selected = next(item for item in index["manifests"]
                        if item.get("platform", {}).get("os") == "linux"
                        and item.get("platform", {}).get("architecture") == "arm64")
        manifest = save_manifest(selected)
    else:
        raise RuntimeError("expected a multi-platform index with a linux/arm64 image")
    descriptors = [manifest["config"], *manifest["layers"]]
    for descriptor in descriptors:
        download_blob(descriptor)
    work.mkdir(parents=True, exist_ok=True)
    (work / "oci-layout").write_text('{"imageLayoutVersion":"1.0.0"}')
    (work / "index.json").write_text(json.dumps({
        "schemaVersion": 2,
        "mediaType": "application/vnd.oci.image.index.v1+json",
        "manifests": [{**selected, "annotations": {
            "io.containerd.image.name": f"docker.io/{repository}:{args.tag}",
            "org.opencontainers.image.ref.name": args.tag,
        }}],
    }, separators=(",", ":")))
    (work / "manifest.json").write_text(json.dumps([{
        "Config": "blobs/sha256/" + manifest["config"]["digest"].split(":")[1],
        "RepoTags": [f"{args.repository}:{args.tag}"],
        "Layers": ["blobs/sha256/" + layer["digest"].split(":")[1] for layer in manifest["layers"]],
    }], separators=(",", ":")))
    with tarfile.open(args.archive, "w") as archive:
        for name in ("oci-layout", "index.json", "manifest.json"):
            archive.add(work / name, arcname=name)
        for descriptor in [selected, *descriptors]:
            path = blob_path(descriptor["digest"])
            archive.add(path, arcname=f"blobs/sha256/{path.name}")
    print(f"ready: {args.archive} ({args.archive.stat().st_size} bytes)", flush=True)


if __name__ == "__main__":
    main()
