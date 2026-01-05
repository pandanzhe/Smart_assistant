# backend/neo4j_store.py
from neo4j import GraphDatabase

class Neo4jGraphStore:
    def __init__(self, config):
        self.driver = GraphDatabase.driver(
            config["url"],
            auth=(config["username"], config["password"])
        )
        print("✅ 自定义 Neo4jGraphStore 已初始化")

    def add_relation(self, entity1, relation, entity2):
        with self.driver.session() as session:
            session.run(
                "MERGE (a:Entity {name:$e1}) "
                "MERGE (b:Entity {name:$e2}) "
                f"MERGE (a)-[r:{relation}]->(b)",
                {"e1": entity1, "e2": entity2}
            )

    def query(self, cypher):
        with self.driver.session() as session:
            result = session.run(cypher)
            return [record for record in result]
