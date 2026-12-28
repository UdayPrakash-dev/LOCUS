from dataclasses import dataclass

from src.ingest.parsers import Section


def split_words(text: str, size: int = 250, overlap: int = 50) -> list[str]:
    """Split text into pieces of up to `size` words that share `overlap` words."""
    if overlap < 0 or overlap >= size:
        raise ValueError(
            "Give an appropriate size for overlap, it should be lesser than size of the chunk and non-negative"
        )
    words = text.split()
    if not words:
        return []

    chunks = []

    skip = (
        size - overlap
    )  # the amount of words to move forward with, or the amount in which the forward pointer should move
    for i in range(0, len(words), skip):
        window = words[i : i + size]
        chunks.append(" ".join(window))
        if i + size >= len(words):
            break

    return chunks


@dataclass
class TextChunk:
    """A piece of a section, ready to be saved and indexed"""

    position: int
    section: str | None
    text: str


def chunk_sections(
    sections: list[Section], size: int = 250, overlap: int = 50
) -> list[TextChunk]:
    """Split every section into chunks, numbered in document order."""
    pos = 0
    text_chunks = []
    for section in sections:
        chunks = split_words(text=section.text, size=size, overlap=overlap)
        for chunk in chunks:
            text_chunk = TextChunk(position=pos, section=section.title, text=chunk)
            pos += 1
            text_chunks.append(text_chunk)
    return text_chunks
