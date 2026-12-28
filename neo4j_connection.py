
import os
from neo4j import GraphDatabase
from dotenv import load_dotenv

load_dotenv()

URI = os.getenv("NEO4J_URI")
USERNAME = os.getenv("NEO4J_USERNAME")
PASSWORD = os.getenv("NEO4J_PASSWORD")


def get_driver():
    if not all((URI, USERNAME, PASSWORD)):
        raise RuntimeError("Missing Neo4j settings in .env")

    driver = None

    try:
        driver = GraphDatabase.driver(
            connection_timeout=5,
            max_transaction_retry_time=5,
            uri=URI,
            auth=(USERNAME, PASSWORD),
        )

        driver.verify_connectivity()
        return driver

    except Exception as exc:
        if driver is not None:
            try:
                driver.close()
            except Exception:
                pass

        raise RuntimeError(
            "Neo4j connection failed. Check .env, Aura status and network."
        ) from exc


def test_connection():

    try:
        with get_driver() as driver:

            driver.verify_connectivity()

            print("Neo4j connected successfully!")

            # Use the default database
            with driver.session() as session:

                result = session.run(
                    "RETURN 'Hello Neo4j!' AS message"
                )

                print(result.single()["message"])

                summary = result.consume()

                print("Database Name:", summary.database)

    except Exception as e:
        raise SystemExit(
            f"Connection failed ({type(e).__name__}). "
            "Check .env, Aura status and network."
        )


if __name__ == "__main__":
    test_connection()
