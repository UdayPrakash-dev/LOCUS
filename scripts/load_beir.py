import argparse
import json
import sys
from collections.abc import Iterator
from pathlib import Path

from pydantic import BaseModel, Field, ValidationError


class BeirDocument(BaseModel):
    id: str = Field(alias="_id", min_length=1)
    title: str = Field(default="")
    text: str = Field(min_length=1)


# validation from file should be invoked manually
# className.model_validate(data)


### Funtion for streaming validated Beir Docs from JSONL file
def read_corpus(
    path: Path,
) -> Iterator[BeirDocument]:  # an iterator producing dictionaries
    with path.open("r", encoding="utf-8") as file:
        for line_number, line in enumerate(file, start=1):
            try:
                # document = BeirDocument.model_validate(json.loads(line))
                document = BeirDocument.model_validate_json(line)
            except ValidationError as exc:
                raise ValueError(
                    f"Invalid document in {path} at line {line_number}"
                ) from exc
            yield document
    # loads -> here s stands for string, pure load is to load a json file
    # Look before you Leap - LBYL
    # Easier to ask forgiveness than permission - EAFP
    # but with file reading -a specific race condition may occur when a person deletes the file we were reading
    # Time of Check to Time of Use(TOCTOU)


def parse_args() -> argparse.Namespace:
    # assert len(sys.argv) == 2
    # assert sys.argv[0] == "load_beir.py"
    # assert sys.argv[1] in ["fiqa", "nfcorpus"]
    # Dont use assert as python disables assertions when running in optimised mode
    # instead use command-line arguments
    parser = argparse.ArgumentParser(description="Load BEIR datasets into OpenSearch")
    parser.add_argument("dataset", choices=["fiqa", "nfcorpus"], help="Dataset to load")

    return parser.parse_args()


def main() -> None:
    args = parse_args()

    path = Path("data") / args.dataset / "corpus.jsonl"
    print(f"The selected dataset is {sys.argv[1]} in path: {path}")


if __name__ == "__main":
    path = Path("data") / "fiqa" / "corpus.jsonl"
    documents = read_corpus(path)
    print(next(documents))
    print(next(documents))


# Types of JSON validation:
# Syntax validation - checks if it is a valid JSON
# Schema validation - Does the JSON contain the expected field and types
# Semantic Validation - Does the values make sense for the app.
