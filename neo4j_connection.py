import os
from neo4j import GraphDatabase
from dotenv import load_dotenv

load_dotenv()

URI = os.getenv("NEO4J_URI")
USERNAME = os.getenv("NEO4J_USERNAME")
PASSWORD = os.getenv("NEO4J_PASSWORD")


def get_driver():
    if not all((URI, USERNAME, PASSWORD)):
        raise ValueError("Missing Neo4j settings in .env")
    return GraphDatabase.driver(
        connection_timeout=5,
        max_transaction_retry_time=5,
        uri=URI,
        auth=(USERNAME, PASSWORD),
    )


def test_connection():

    try:
        with get_driver() as driver:

            driver.verify_connectivity()

            print("Neo4j connected successfully!")

            # Use the default database
            with driver.session() as session:

                result = session.run("RETURN 'Hello Neo4j!' AS message")

                print(result.single()["message"])

                summary = result.consume()

                print("Database Name:", summary.database)

    except Exception as e:
        raise SystemExit(
            f"Connection failed ({type(e).__name__}). Check .env, Aura status and network."
        )


if __name__ == "__main__":
    test_connection()
