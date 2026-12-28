
import gzip
import json
from threading import Lock

from fastapi import APIRouter

from src.positional_index import (
    INDEX,
    phrase_search
)


def create_compression_router(engine):

    router = APIRouter(
        prefix="/api/compression",
        tags=["Index Compression"]
    )

    compression_lock = Lock()

    @router.get("/metrics")
    def compression_metrics():

        try:

            with compression_lock:

                # Read the original index
                raw = INDEX.read_bytes()

                original_size = len(raw)

                if original_size == 0:

                    return {
                        "status": "error",
                        "message": "The index file is empty."
                    }

                # Use the team's original compression settings
                compressed = gzip.compress(
                    raw,
                    compresslevel=6,
                    mtime=0
                )

                archive = INDEX.with_suffix(".json.gz")

                # Save the compressed index
                archive.write_bytes(compressed)

                compressed_size = archive.stat().st_size

                # Restore the saved compressed index
                restored = gzip.decompress(
                    archive.read_bytes()
                )

                restored_index = json.loads(restored)

                # Verify byte-level integrity
                bytes_identical = restored == raw

                # Verify index structure
                index_identical = (
                    restored_index ==
                    engine.positional_index
                )

                # Calculate compression metrics
                ratio = (
                    original_size / compressed_size
                )

                space_saved = (
                    1 - compressed_size / original_size
                ) * 100

                # Verify phrase search after decompression
                phrase = "battery life"

                before = phrase_search(
                    engine.positional_index,
                    phrase
                )

                after = phrase_search(
                    restored_index,
                    phrase
                )

                phrase_verified = before == after

                lossless = (
                    bytes_identical
                    and index_identical
                )

                return {
                    "status": "ok",
                    "algorithm": "GZIP",
                    "compression_level": 6,
                    "original_file": INDEX.name,
                    "compressed_file": archive.name,
                    "original_size_bytes": original_size,
                    "compressed_size_bytes": compressed_size,
                    "compression_ratio": round(ratio, 3),
                    "space_saved_percent": round(
                        space_saved, 2
                    ),
                    "remaining_size_percent": round(
                        compressed_size /
                        original_size * 100,
                        2
                    ),
                    "bytes_identical": bytes_identical,
                    "index_identical": index_identical,
                    "lossless": lossless,
                    "phrase_test": {
                        "query": phrase,
                        "before_count": len(before),
                        "after_count": len(after),
                        "verified": phrase_verified
                    },
                    "message": (
                        "Compression and integrity checks passed."
                        if lossless and phrase_verified
                        else "Integrity verification failed."
                    )
                }

        except Exception as error:

            return {
                "status": "error",
                "message": str(error)
            }

    return router
