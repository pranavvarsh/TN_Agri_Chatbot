import re
from pathlib import Path
from neo4j_connection import get_driver


# Step 1: Define database name
DATABASE = "c0ca9882"

BASE_DIR = Path(__file__).resolve().parent


# Step 2: Define nodes and relationships
RELATIONSHIPS = {
    "Benefit": ("Benefit", "PROVIDES"),
    "Eligibility": ("Eligibility", "HAS_ELIGIBILITY"),
    "Contact": ("Officer", "CONTACT_PERSON"),
    "Area": ("Area", "OPERATES_IN"),
    "Agency": ("Agency", "IMPLEMENTED_BY"),
    "Funding": ("Funding", "HAS_FUNDING"),
    "Works": ("Work", "HAS_WORK"),
    "Price": ("Price", "HAS_PRICE"),
    "Hire": ("HireCharge", "HAS_HIRE_CHARGE"),
    "Priority": ("Priority", "HAS_PRIORITY"),
    "Details": ("Detail", "HAS_DETAIL")
}


# Step 3: Read Markdown file
def read_markdown():

    markdown = (BASE_DIR / "schemes.md").read_text(
        encoding="utf-8"
    )

    sections = markdown.split("\n## ")[1:]

    return sections


# Step 4: Extract schemes and facts
def extract_data():

    sections = read_markdown()

    records = []

    for section in sections:

        title, body = section.split("\n", 1)

        scope, scheme_name = title.split(" | ", 1)

        facts = re.findall(
            r"^- \*\*(\w+)\*\* (.+)$",
            body,
            re.MULTILINE
        )

        for category, content in facts:

            records.append({
                "id": f"S{len(records) + 1}",
                "scheme": scheme_name,
                "scope": scope,
                "category": category,
                "content": content
            })

    return records


# Step 5: Create nodes and relationships
def create_graph(tx, records):

    for category, mapping in RELATIONSHIPS.items():

        node_label, relationship = mapping

        rows = [
            record for record in records
            if record["category"] == category
        ]

        if not rows:
            continue

        query = f"""
        UNWIND $rows AS row

        MERGE (s:Scheme {{
            name: row.scheme,
            scope: row.scope
        }})

        MERGE (n:{node_label} {{
            description: row.content
        }})

        MERGE (s)-[r:{relationship} {{
            fact_id: row.id
        }}]->(n)

        SET r.category = row.category
        """

        tx.run(query, rows=rows).consume()

        print(f"{category}: {len(rows)} facts processed")


# Step 6: Build knowledge graph
def build_knowledge_graph():

    records = extract_data()

    print("Total facts extracted:", len(records))

    unknown = {
        row["category"] for row in records
    } - set(RELATIONSHIPS)

    if unknown:
        raise ValueError(f"Unknown categories: {unknown}")

    with get_driver() as driver:

        driver.verify_connectivity()

        print("Connected to Neo4j!")

        with driver.session(database=DATABASE) as session:

            session.execute_write(
                create_graph,
                records
            )

            print("\nKnowledge Graph created successfully!")

            # Count scheme nodes
            result = session.run("""
                MATCH (s:Scheme)
                RETURN count(s) AS total
            """)

            print("Total Schemes:", result.single()["total"])

            # Count all nodes
            result = session.run("""
                MATCH (n)
                RETURN count(n) AS total
            """)

            print("Total Nodes:", result.single()["total"])

            # Count scheme relationships
            result = session.run("""
                MATCH (:Scheme)-[r]->()
                WHERE r.fact_id IS NOT NULL
                RETURN count(r) AS total
            """)

            print(
                "Total Relationships:",
                result.single()["total"]
            )


# Step 7: Run the program
if __name__ == "__main__":
    build_knowledge_graph()