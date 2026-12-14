import os
import certifi

from neo4j import GraphDatabase
from getpass import getpass

os.environ["SSL_CERT_FILE"] = certifi.where()

uri = "neo4j+s://19c8e44a.databases.neo4j.io"

username = input("Enter AuraDB username: ").strip()
password = getpass("Enter AuraDB password: ")

database = "19c8e44a"

try:
    with GraphDatabase.driver(
        uri,
        auth=(username, password),
        connection_timeout=15
    ) as driver:

        driver.verify_connectivity()
        print("Authentication: PASS")

        with driver.session(database=database) as session:

            result = session.run(
                "MATCH (n) RETURN count(n) AS total"
            ).single()

            print("Cloud connection: PASS")
            print("Total nodes:", result["total"])

except Exception as error:
    print("Connection: FAILED")
    print("Error type:", type(error).__name__)
    print("Error message:", str(error))