import os
import sys

from opensearchpy import OpenSearch, helpers

INDEX = "test_docs"
URL = os.environ.get("OPENSEARCH_URL") or "http://localhost:9200"

DOCS = [
    {
        "id": "doc-01",
        "title": "Compressing neural networks",
        "body": "Knowledge distillation trains a small student model to copy the outputs of a large teacher model.",
    },
    {
        "id": "doc-02",
        "title": "Making filter coffee",
        "body": "Grind the beans fine, add hot water slowly and let the decoction drip overnight.",
    },
    {
        "id": "doc-03",
        "title": "Indian railway timetables",
        "body": "Express trains between Chennai and Bengaluru run several times a day with reserved seating.",
    },
    {
        "id": "doc-04",
        "title": "Football tactics",
        "body": "A high press forces the opposing defenders to rush their passes and lose possession.",
    },
    {
        "id": "doc-05",
        "title": "Growing tomatoes",
        "body": "Tomato plants need full sunlight, regular watering and support stakes as they grow taller.",
    },
    {
        "id": "doc-06",
        "title": "Learning the guitar",
        "body": "Beginners should practise basic chords slowly before trying fast strumming patterns.",
    },
    {
        "id": "doc-07",
        "title": "Monsoon weather",
        "body": "The southwest monsoon brings heavy rain to the western coast between June and September.",
    },
    {
        "id": "doc-08",
        "title": "Saving money",
        "body": "Tracking daily expenses in a simple budget makes it easier to spot unnecessary spending.",
    },
    {
        "id": "doc-09",
        "title": "Chess openings",
        "body": "The Sicilian Defence is a popular reply to the first move e4 among aggressive players.",
    },
    {
        "id": "doc-10",
        "title": "Database indexing",
        "body": "A B-tree index lets the database find rows quickly without scanning the whole table.",
    },
]


def fail(msg: str) -> None:
    print(f"FAIL: {msg}")
    sys.exit(1)


def main() -> None:
    client = OpenSearch(hosts=[URL], timeout=5)

    # delete index if it exists
    # DELETE /test_docs
    if client.indices.exists(index=INDEX):
        client.indices.delete(index=INDEX)

    # create INDEX with settings + mappings
    # #this is similar to PUT/test_docs
    client.indices.create(
        index=INDEX,
        body={
            "settings": {"number_of_replicas": 0},
            "mappings": {
                "properties": {"title": {"type": "text"}, "body": {"type": "text"}}
            },
        },
    )

    # build actions from docs and call helper.bulk
    actions = [
        {
            "_index": INDEX,
            "_id": d["id"],
            "_source": {"title": d["title"], "body": d["body"]},
        }
        for d in DOCS
    ]
    helpers.bulk(client, actions)

    # refresh index
    # POST /test_docs/_refresh
    client.indices.refresh(index=INDEX)

    # doing count check
    # GET /test_docs/_count
    if client.count(index=INDEX)["count"] != 10:
        fail("No of Docs is not 10")

    # search for a particular doc
    # GET /test_docs/_search
    response = client.search(
        index=INDEX, body={"query": {"match": {"body": "distillation"}}}
    )

    for hit in response["hits"]["hits"]:
        if hit["_id"] != "doc-01":
            fail("relevant doc-id not recieved")

    if response["hits"]["total"]["value"] != 1:
        fail("No of relevant docs dont match")

    print("OK: 10 docs indexed, 'distillation' → doc-01 only")


if __name__ == "__main__":
    main()
