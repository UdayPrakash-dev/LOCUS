import sys
from pathlib import Path

from src.ingest.chunker import chunk_sections
from src.ingest.parsers import parse_markdown, parse_pdf

path = Path(sys.argv[1])
sections = parse_pdf(path) if path.suffix.lower() == ".pdf" else parse_markdown(path)

for chunk in chunk_sections(sections):
    print(f"\n--- {chunk.position} | {chunk.section} | {len(chunk.text.split())} words")
    print(chunk.text[:300])
