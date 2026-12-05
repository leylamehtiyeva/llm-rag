import argparse
import json
from pathlib import Path

import requests

DATA_PATH = Path("intro/data/documents.json")

DOCS_URL = "https://datatalks.club/faq/json/courses.json"
URL_PREFIX = "https://datatalks.club/faq"


def download_documents() -> list[dict]:
    response = requests.get(DOCS_URL, timeout=30)
    response.raise_for_status()

    courses_raw = response.json()

    documents = []

    for course in courses_raw:
        course_url = f"{URL_PREFIX}{course['path']}"

        course_response = requests.get(course_url, timeout=30)
        course_response.raise_for_status()

        course_data = course_response.json()
        documents.extend(course_data)

    return documents


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Download the DataTalks.Club FAQ into intro/data/documents.json",
    )
    parser.add_argument(
        "--force",
        action="store_true",
        help="Overwrite the existing dataset (embeddings and ground truth are built from it).",
    )
    args = parser.parse_args()

    if DATA_PATH.exists() and not args.force:
        print(f"{DATA_PATH} already exists. Use --force to overwrite it.")
        return

    documents = download_documents()

    DATA_PATH.parent.mkdir(parents=True, exist_ok=True)
    DATA_PATH.write_text(
        json.dumps(documents, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )

    print(f"Saved {len(documents)} documents to {DATA_PATH}")


if __name__ == "__main__":
    main()
