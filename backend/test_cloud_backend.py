import os
import certifi
from getpass import getpass

os.environ["SSL_CERT_FILE"] = certifi.where()

os.environ["NEO4J_URI"] = "neo4j+s://19c8e44a.databases.neo4j.io"
os.environ["NEO4J_USERNAME"] = "19c8e44a"
os.environ["NEO4J_DATABASE"] = "19c8e44a"

os.environ["NEO4J_PASSWORD"] = getpass("AuraDB Password: ")

os.environ["ENABLE_VECTOR"] = "0"
os.environ["ENABLE_RERANKER"] = "0"
os.environ["ENABLE_LLM"] = "0"

from app.core.database import Neo4jDatabase
from app.graph.stats import stats
from app.retrieval.search import retrieve

with Neo4jDatabase() as db:

    print("\nCloud graph statistics:")
    print(stats(db))

    result = retrieve(
        db,
        "Which ICMR guideline covers hypertension?",
        limit=3
    )

    print("\nRetrieval status:", result["status"])

    for item in result.get("results", []):
        print("Guideline:", item.get("title"))
        print("Page:", item.get("page"))

    if result["status"] == "success" and result.get("results"):
        print("\nCloud backend test: PASS")
    else:
        print("\nCloud backend test: FAILED")