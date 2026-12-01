#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
mkdir -p "$ROOT/bin"

SDK="${OCR_SDK:-}"
if [ -z "$SDK" ]; then
  for candidate in \
    /Library/Developer/CommandLineTools/SDKs/MacOSX26.5.sdk \
    /Library/Developer/CommandLineTools/SDKs/MacOSX26.sdk \
    /Library/Developer/CommandLineTools/SDKs/MacOSX15.4.sdk \
    /Library/Developer/CommandLineTools/SDKs/MacOSX15.sdk; do
    if [ -d "$candidate" ]; then SDK="$candidate"; break; fi
  done
fi
if [ -z "$SDK" ]; then
  SDK="$(xcrun --show-sdk-path)"
fi

echo "Using SDK: $SDK"
swiftc -O -sdk "$SDK" "$ROOT/scripts/ocr_pdf.swift" -o "$ROOT/bin/ocr_pdf"
chmod +x "$ROOT/bin/ocr_pdf"
echo "Built $ROOT/bin/ocr_pdf"
