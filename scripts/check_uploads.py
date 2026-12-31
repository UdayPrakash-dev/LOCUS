"""Upload 20 files (one broken) and check what the worker does with them."""

import time
from uuid import uuid4

import httpx

API = "http://localhost:8000"
run = uuid4().hex[:6]  # makes the words unique, so old uploads can't match
client = httpx.Client(base_url=API, timeout=10)


def upload(name: str, content: str) -> dict:
    response = client.post("/documents", files={"file": (name, content.encode())})
    response.raise_for_status()
    return response.json()


def wait_for(job_id: int) -> dict:
    """Ask for the job's status every half second until it's finished."""
    for _ in range(120):
        job = client.get(f"/jobs/{job_id}").json()
        if job["status"] in ("done", "failed"):
            return job
        time.sleep(0.5)
    raise SystemExit(f"Job {job_id} is still '{job['status']}'. Is the worker running?")


# The broken file goes first, so the 19 good ones must get past it.
broken = upload("broken.pdf", "%PDF-1.4 this is not really a PDF")
uploads = {}
for i in range(19):
    word = f"word{run}{i:02d}"
    uploads[word] = upload(f"note{i}.md", f"# Note {i}\nThis file contains {word}.")

print("Broken file:", wait_for(broken["job_id"]))

for job in uploads.values():
    assert wait_for(job["job_id"])["status"] == "done", job
time.sleep(1.5)  # OpenSearch shows new chunks after about a second

for word, job in uploads.items():
    results = client.post("/search", json={"query": word}).json()
    assert len(results) == 1, (word, results)
    assert results[0]["id"].startswith(f"{job['document_id']}:"), (word, results)

print("OK: 19 good files are searchable")
