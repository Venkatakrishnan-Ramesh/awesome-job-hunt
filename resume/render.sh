#!/usr/bin/env bash
# Render a resume HTML to PDF and enforce the basics recruiters (and ATS parsers) care about.
#   resume/render.sh path/to/resume.html [out.pdf] [--facts private/facts.json]
# Fails if: claims check flags anything, the PDF is not exactly 1 page, or text does not extract.
set -euo pipefail

html="${1:?usage: render.sh resume.html [out.pdf] [--facts facts.json]}"
pdf="${2:-${html%.html}.pdf}"
facts="private/facts.json"
if [[ "${3:-}" == "--facts" ]]; then facts="${4:?--facts needs a path}"; fi

if [[ -f "$facts" ]]; then
  python3 -m jobhunt.claims "$html" --facts "$facts"
else
  echo "warning: $facts not found, skipping claims check" >&2
fi

uv run --with weasyprint weasyprint "$html" "$pdf"

pages=$(pdfinfo "$pdf" | awk '/^Pages:/ {print $2}')
if [[ "$pages" != "1" ]]; then
  echo "FAIL: $pdf is $pages pages; trim content or spacing until it fits on 1" >&2
  exit 1
fi

if ! pdftotext "$pdf" - | grep -q '[A-Za-z]'; then
  echo "FAIL: no extractable text (ATS parsers would see an empty resume)" >&2
  exit 1
fi

echo "ok: $pdf (1 page)"
echo "links:"
pdfinfo -url "$pdf" | tail -n +2 | awk '{print "  " $3}' | sort -u
