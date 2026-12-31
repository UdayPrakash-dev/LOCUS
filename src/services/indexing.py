from opensearchpy import OpenSearch, helpers

from src.database.models import Chunk


def create_chunk_index(client: OpenSearch, index_name: str) -> None:
    """Create the chunk index if it doesn't exist."""
    if client.indices.exists(index=index_name):
        return

    client.indices.create(
        index=index_name,
        body={
            "settings": {"number_of_shards": 1, "number_of_replicas": 0},
            "mappings": {
                "properties": {
                    "title": {"type": "text", "analyzer": "english"},
                    "body": {"type": "text", "analyzer": "english"},
                    "doc_id": {"type": "integer"},
                    "doc_version": {"type": "integer"},
                }
            },
        },
    )


def index_chunks(
    client: OpenSearch, index_name: str, doc_title: str, chunks: list[Chunk]
) -> None:
    """Add a document's chunks to OpenSearch. Raises if any chunk fails."""
    actions = []
    for chunk in chunks:
        # The section goes in the title so that section names are searchable.
        if chunk.section:
            title = f"{doc_title} - {chunk.section}"
        else:
            title = doc_title
        actions.append(
            {
                "_index": index_name,
                "_id": chunk.id,  # same ID as in Postgres, so repeats replace
                "_source": {
                    "title": title,
                    "body": chunk.text,
                    "doc_id": chunk.doc_id,
                    "doc_version": chunk.doc_version,
                },
            }
        )
    helpers.bulk(client, actions)


def delete_chunks(
    client: OpenSearch, index_name: str, doc_id: int, keep_version: int | None = None
) -> None:
    """Remove a document's chunks from OpenSearch, except keep_version if given."""
    query = {"bool": {"filter": {"term": {"doc_id": doc_id}}}}
    if keep_version is not None:
        query["bool"]["must_not"] = {"term": {"doc_version": keep_version}}

    # Chunks added in the last second are only visible after a refresh.
    client.indices.refresh(index=index_name)
    client.delete_by_query(
        index=index_name, body={"query": query}, params={"refresh": "true"}
    )


def switch_index(client: OpenSearch, name: str, new_index: str) -> None:
    """Make `name` point to new_index, and remove the index it used before."""
    if client.indices.exists_alias(name=name):
        old_indexes = list(client.indices.get_alias(name=name))
    elif client.indices.exists(index=name):
        old_indexes = [name]  # a normal index, from before the first rebuild
    else:
        old_indexes = []

    # One request, so there is no moment when `name` points to nothing.
    actions = [{"remove_index": {"index": index}} for index in old_indexes]
    actions.append({"add": {"index": new_index, "alias": name}})
    client.indices.update_aliases(body={"actions": actions})
