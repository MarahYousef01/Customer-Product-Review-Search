"""Index Compression API router (Phase 2, Step 4).

Compresses the saved positional_index.json using gzip (level 6, mtime=0),
verifies byte-level equality, index equivalence, and phrase search consistency,
and caches metrics between read-only requests unless refresh=true is requested.
"""

import gzip
import json
from threading import Lock

from fastapi import APIRouter, Query

from src.positional_index import INDEX, phrase_search


def create_compression_router(engine):
    router = APIRouter(
        prefix="/api/compression",
        tags=["Index Compression"],
    )

    compression_lock = Lock()
    cached_result = {"payload": None, "index_mtime": None}

    @router.get("/metrics")
    def compression_metrics(refresh: bool = Query(False)):
        try:
            with compression_lock:
                current_mtime = INDEX.stat().st_mtime_ns
                archive = INDEX.with_suffix(".json.gz")

                # Return cached verified result on ordinary read-only requests
                # if the index file has not changed and the archive exists.
                if (
                    not refresh
                    and cached_result["payload"] is not None
                    and cached_result["index_mtime"] == current_mtime
                    and archive.exists()
                ):
                    return cached_result["payload"]

                raw = INDEX.read_bytes()
                original_size = len(raw)

                if original_size == 0:
                    return {
                        "status": "error",
                        "message": "The index file is empty.",
                    }

                compressed = gzip.compress(raw, compresslevel=6, mtime=0)
                archive.write_bytes(compressed)
                compressed_size = archive.stat().st_size

                restored = gzip.decompress(archive.read_bytes())
                restored_index = json.loads(restored)

                bytes_identical = restored == raw
                index_identical = restored_index == engine.positional_index

                ratio = original_size / compressed_size
                space_saved = (1 - compressed_size / original_size) * 100

                phrase = "battery life"
                before = phrase_search(engine.positional_index, phrase)
                after = phrase_search(restored_index, phrase)
                phrase_verified = before == after

                lossless = bytes_identical and index_identical

                payload = {
                    "status": "ok",
                    "algorithm": "GZIP",
                    "compression_level": 6,
                    "original_file": INDEX.name,
                    "compressed_file": archive.name,
                    "original_size_bytes": original_size,
                    "compressed_size_bytes": compressed_size,
                    "compression_ratio": round(ratio, 3),
                    "space_saved_percent": round(space_saved, 2),
                    "remaining_size_percent": round(
                        compressed_size / original_size * 100, 2
                    ),
                    "bytes_identical": bytes_identical,
                    "index_identical": index_identical,
                    "lossless": lossless,
                    "phrase_test": {
                        "query": phrase,
                        "before_count": len(before),
                        "after_count": len(after),
                        "verified": phrase_verified,
                    },
                    "message": (
                        "Compression and integrity checks passed."
                        if lossless and phrase_verified
                        else "Integrity verification failed."
                    ),
                }

                cached_result["payload"] = payload
                cached_result["index_mtime"] = current_mtime
                return payload

        except Exception as error:
            return {"status": "error", "message": str(error)}

    return router
