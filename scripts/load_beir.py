import argparse
import hashlib
import os
import zipfile

# import json
# import sys
from collections.abc import Iterator
from pathlib import Path

import httpx
from opensearchpy import OpenSearch, helpers
from pydantic import BaseModel, Field, ValidationError

# Constants
CHUNK_SIZE = 1024 * 1024  # 1 MiB
BASE_URL = "https://public.ukp.informatik.tu-darmstadt.de/thakur/BEIR/datasets"
PROJECT_ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = PROJECT_ROOT / "data"
DATASET_CHECKSUMS = {
    "nfcorpus": "a89dba18a62ef92f7d323ec890a0d38d",
    "fiqa": "17918ed23cd04fb15047f73e6c3bd9d9",
}
MAX_ATTEMPTS = 2
OPENSEARCH_URL = os.environ.get("OPENSEARCH_URL") or "http://localhost:9200"
BATCH_SIZE = 500


class BeirDocument(BaseModel):
    id: str = Field(alias="_id", min_length=1)
    title: str = Field(default="")
    text: str


# validation from file should be invoked manually
# className.model_validate(data)


### Funtion for streaming validated Beir Docs from JSONL file
def read_corpus(path: Path) -> Iterator[BeirDocument]:
    """Read and validate BEIR documents one line at a time"""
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
    parser.add_argument(
        "dataset", choices=DATASET_CHECKSUMS.keys(), help="Dataset to load"
    )

    return parser.parse_args()


def download_dataset(dataset: str, data_dir: Path) -> Path:
    """Reuse a verified archive or download it with bounded recovery."""
    data_dir.mkdir(parents=True, exist_ok=True)
    url = f"{BASE_URL}/{dataset}.zip"

    partial_path = data_dir / f"{dataset}.zip.part"
    final_path = data_dir / f"{dataset}.zip"
    expected = DATASET_CHECKSUMS[dataset]

    if final_path.exists():
        try:
            verify_checksum(final_path, expected)
            print(f"{dataset} already exists at {final_path}")
            return final_path
        except ValueError:
            print("Checksum mismatch, Downloading Again")

    for attempt in range(1, MAX_ATTEMPTS + 1):
        # Only the first attempt can reuse bytes from a previous download.
        offset = 0  # set offset zero, in case
        if attempt == 1 and partial_path.exists():
            # if first attempt, and there exists a partial file, then use the offset, else offset remains zero
            offset = partial_path.stat().st_size

        headers = {"Accept-Encoding": "identity"}
        # if offset is non-zero only then the header for Range is set
        if offset:
            headers["Range"] = f"bytes={offset}-"

        with httpx.stream(
            "GET", url, headers=headers, timeout=30.0, follow_redirects=True
        ) as response:
            # A 416 on resume can mean the entire ZIP is already on disk.
            if response.status_code == 416 and offset:
                mode = None
            elif response.status_code == 200:
                mode = "wb"
            elif response.status_code == 206:
                content_range = response.headers.get("Content-Range", "")
                if not offset or not content_range.startswith(f"bytes {offset}-"):
                    raise ValueError(f"Unexpected Content-Range: {content_range!r}")
                mode = "ab"
            else:
                response.raise_for_status()
                raise ValueError(f"Unexpected response code: {response.status_code}")

            if mode is not None:
                with partial_path.open(mode) as file:
                    for chunk in response.iter_bytes(chunk_size=CHUNK_SIZE):
                        file.write(chunk)

        try:
            verify_checksum(partial_path, expected)
        except ValueError:
            if attempt == MAX_ATTEMPTS:
                raise
            print(f"Checksum mismatch for {dataset}. Retrying from byte zero.")
            continue
        break

    partial_path.replace(final_path)

    return final_path


def verify_checksum(path: Path, expected: str) -> None:
    with path.open("rb") as file:
        checksum = hashlib.file_digest(file, "md5").hexdigest()

    if checksum != expected:
        raise ValueError(
            f"Checksum mismatch for {path}. Expected {expected}, got {checksum}"
        )


def extract_dataset(archive_path: Path, data_dir: Path, dataset: str) -> Path:

    with zipfile.ZipFile(archive_path, "r") as archive:
        archive.extractall(data_dir)

    corpus_path = data_dir / dataset / "corpus.jsonl"

    # post validation, checking if the file actually exists
    if not corpus_path.is_file():
        raise FileNotFoundError(f"Corpus missing after extraction: {corpus_path}")
    return corpus_path


def generate_actions(
    documents: Iterator[BeirDocument],
    index_name: str,
) -> Iterator[dict]:
    """convert BEIR docs into OpenSearch indexing actions"""

    for document in documents:
        yield {
            "_op_type": "index",
            "_index": index_name,
            "_id": document.id,
            "_source": {"title": document.title, "body": document.text},
        }


def create_index(client: OpenSearch, index_name: str) -> None:
    """Create the dataset index if it doesn't already exist."""

    if client.indices.exists(index=index_name):
        print(f"Index '{index_name}' already exists")
        return

    client.indices.create(
        index=index_name,
        body={
            "settings": {
                "number_of_shards": 1,
                "number_of_replicas": 0,
            },
            "mappings": {
                "properties": {
                    "title": {"type": "text", "analyzer": "english"},
                    "body": {"type": "text", "analyzer": "english"},
                }
            },
        },
    )

    print(f"Created index '{index_name}'")


def bulk_index(
    client: OpenSearch,
    actions: Iterator[dict],
    index_name: str,
) -> int:
    """Bulk-index documents and report individual failures."""

    success_count = 0
    failure_count = 0

    for success, item in helpers.streaming_bulk(
        client,
        actions,
        chunk_size=BATCH_SIZE,
        raise_on_error=False,
        max_retries=3,
    ):
        if success:
            success_count += 1
        else:
            failure_count += 1

            details = item["index"]

            print(
                f"Failed document: {details.get('_id')} | "
                f"Status: {details.get('status')} | "
                f"Error: {details.get('error')}"
            )

    print(f"Successfully indexed: {success_count}")
    print(f"Failed documents: {failure_count}")

    if failure_count > 0:
        raise RuntimeError(
            f"Failed to index {failure_count} documents into {index_name}"
        )

    if success_count == 0:
        raise RuntimeError("No documents were indexed")

    client.indices.refresh(index=index_name)

    return success_count


def main() -> None:
    args = parse_args()
    path = DATA_DIR / args.dataset / "corpus.jsonl"
    print(f"The selected dataset is {args.dataset} in path: {path}")
    archive_path = download_dataset(args.dataset, DATA_DIR)
    print(f"Downloaded dataset to {archive_path}")

    corpus_path = extract_dataset(archive_path, DATA_DIR, args.dataset)

    # documents = read_corpus(corpus_path)
    # actions = generate_actions(documents, args.dataset)
    # print(next(actions))
    client = OpenSearch(hosts=[OPENSEARCH_URL], timeout=30)

    try:
        create_index(client, args.dataset)

        documents = read_corpus(corpus_path)

        actions = generate_actions(documents, args.dataset)

        indexed_count = bulk_index(client, actions, args.dataset)

        actual_count = client.count(index=args.dataset)["count"]

        if actual_count != indexed_count:
            raise RuntimeError(
                f"Document Error MismatchExpected {indexed_count}, got {actual_count}"
            )
        print(f"Successfully loaded {args.dataset} with {actual_count} documents")

    finally:
        client.close()


if __name__ == "__main__":
    main()
    # path = Path("data") / "fiqa" / "corpus.jsonl"
    # documents = read_corpus(path)
    # print(next(documents))
    # print(next(documents))


# Types of JSON validation:
# Syntax validation - checks if it is a valid JSON
# Schema validation - Does the JSON contain the expected field and types
# Semantic Validation - Does the values make sense for the app.
