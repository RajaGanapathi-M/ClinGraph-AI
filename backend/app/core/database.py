import os
from pathlib import Path
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[3]
load_dotenv(ROOT / 'backend/.env')

class Neo4jDatabase:
    def __init__(self):
        from neo4j import GraphDatabase
        self.database = os.getenv('NEO4J_DATABASE', 'neo4j')
        self.driver = GraphDatabase.driver(os.getenv('NEO4J_URI', 'bolt://127.0.0.1:7688'), auth=(os.getenv('NEO4J_USERNAME', 'neo4j'), os.environ['NEO4J_PASSWORD']))
    def query(self, cypher, parameters=None):
        records, _, _ = self.driver.execute_query(cypher, parameters_=parameters or {}, database_=self.database)
        return [r.data() for r in records]
    def __enter__(self):
        self.driver.verify_connectivity()
        return self
    def __exit__(self, *args):
        self.driver.close()
