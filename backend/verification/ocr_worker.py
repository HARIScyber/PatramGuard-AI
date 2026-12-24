"""Terminable OCR worker process. It prints one JSON result and exits."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from backend.verification.ocr_reader import OCRStatus, _run_ocr_engine


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--image", required=True)
    parser.add_argument("--engine", required=True)
    parser.add_argument("--version", required=True)
    parser.add_argument("--timeout", type=int, required=True)
    parser.add_argument("--tesseract-command")
    args = parser.parse_args()
    result = _run_ocr_engine(
        Path(args.image),
        OCRStatus(True, args.engine, args.version),
        args.timeout,
        tesseract_command=args.tesseract_command,
    )
    print(json.dumps(result.to_dict(), separators=(",", ":")))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
