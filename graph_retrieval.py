import re
from neo4j_connection import get_driver

# Step 1: Remove common words
STOP_WORDS = {
    "what",
    "is",
    "the",
    "for",
    "a",
    "an",
    "of",
    "in",
    "on",
    "to",
    "and",
    "are",
    "how",
    "much",
    "can",
    "i",
    "get",
    "under",
    "this",
    "that",
    "about",
    "tell",
    "me",
    "please",
    "do",
    "does",
    "who",
    "which",
    "scheme",
    "schemes",
    "subsidy",
    "subsidies",
    "benefit",
    "benefits",
    "incentive",
    "amount",
    "eligibility",
    "eligible",
    "contact",
    "officer",
    "available",
    "provide",
}


# Step 2: Extract keywords
def extract_keywords(question):

    words = re.findall(r"[a-z0-9]+", question.lower())

    keywords = [word for word in words if word not in STOP_WORDS and len(word) > 2]

    return list(dict.fromkeys(keywords))


# Step 3: Identify required relationships
def identify_relationships(question):

    question = question.lower()

    relationships = []

    if re.search(r"subsid|benefit|incentive|amount", question):
        relationships.append("PROVIDES")

    if re.search(r"eligible|eligibility|qualify", question):
        relationships.append("HAS_ELIGIBILITY")

    if re.search(r"contact|officer|approach", question):
        relationships.append("CONTACT_PERSON")

    if re.search(r"district|location|area|where", question):
        relationships.append("OPERATES_IN")

    if re.search(r"agency|implement", question):
        relationships.append("IMPLEMENTED_BY")

    if re.search(r"rent|hire|charge", question):
        relationships.append("HAS_HIRE_CHARGE")

    if re.search(r"price|msp", question):
        relationships.append("HAS_PRICE")

    return relationships


# Step 4: Search the knowledge graph
def search_graph(question, limit=5):

    keywords = extract_keywords(question)

    relationships = identify_relationships(question)

    if not keywords:
        return []

    try:
        with get_driver() as driver:

            with driver.session() as session:

                results = session.run(
                    SEARCH_QUERY, keywords=keywords, relationships=relationships, limit=limit
                )

                return [record.data() for record in results]

    except Exception as exc:
        raise RuntimeError("Neo4j search failed. Check Aura and credentials.") from exc


SEARCH_QUERY = """
    MATCH (s:Scheme)-[]->(seed)

    WITH s,
         size([k IN $keywords
               WHERE toLower(s.name) CONTAINS k])
         AS scheme_hits,

         max(size([k IN $keywords
               WHERE toLower(seed.description) CONTAINS k]))
         AS entity_hits

    WHERE scheme_hits + entity_hits > 0

    MATCH (s)-[r]->(n)

    WITH s, r, n,
         scheme_hits,
         entity_hits,

         size([k IN $keywords
               WHERE toLower(n.description) CONTAINS k])
         AS direct_hits,

         CASE
             WHEN type(r) IN $relationships THEN 3
             ELSE 0
         END AS relationship_bonus

    WITH s, r, n,
         (scheme_hits * 4
          + entity_hits
          + direct_hits * 2
          + relationship_bonus) AS score

    RETURN
        r.fact_id AS id,
        s.name AS scheme,
        s.scope AS scope,
        type(r) AS relationship,
        r.category AS category,
        n.description AS content,
        score

    ORDER BY score DESC, id
    LIMIT $limit
    """

# Step 5: Test graph retrieval
if __name__ == "__main__":

    question = "What is the NFSM transplanter subsidy?"

    print("\nUser Question:", question)

    print("\nExtracted Keywords:")
    print(extract_keywords(question))

    print("\nIdentified Relationships:")
    print(identify_relationships(question))

    try:
        results = search_graph(question)
    except RuntimeError as exc:
        raise SystemExit(str(exc))

    print("\nKnowledge Graph Results:\n")

    for index, result in enumerate(results, 1):

        print(f"Result {index}")
        print("ID:", result["id"])
        print("Scheme:", result["scheme"])
        print("Relationship:", result["relationship"])
        print("Content:", result["content"])
        print("Score:", result["score"])

        print("-" * 60)
