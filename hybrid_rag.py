from vector_db import search_schemes
from graph_retrieval import search_graph


# Step 1: Hybrid retrieval function
def hybrid_search(
    question,
    use_vector=True,
    use_graph=True,
    top_k=5
):

    if not use_vector and not use_graph:
        return []

    combined_results = {}

    # Reciprocal Rank Fusion constant
    rrf_k = 60

    # Step 2: ChromaDB retrieval
    if use_vector:

        vector_results = search_schemes(
            question,
            top_k=top_k * 2
        )

        for rank, result in enumerate(
            vector_results,
            start=1
        ):

            fact_id = result["id"]

            combined_results[fact_id] = {
                "id": fact_id,
                "scheme": result["metadata"]["scheme"],
                "scope": result["metadata"]["scope"],
                "category": result["metadata"]["category"],
                "content": result["metadata"]["content"],
                "vector_score": result["similarity"],
                "graph_score": None,
                "rrf_score": 1 / (rrf_k + rank),
                "sources": ["ChromaDB"]
            }

    # Step 3: Neo4j retrieval
    if use_graph:

        graph_results = search_graph(
            question,
            limit=top_k * 2
        )

        for rank, result in enumerate(
            graph_results,
            start=1
        ):

            fact_id = result["id"]

            if fact_id in combined_results:

                combined_results[fact_id]["rrf_score"] += (
                    1 / (rrf_k + rank)
                )

                combined_results[fact_id]["graph_score"] = (
                    result["score"]
                )

                combined_results[fact_id]["sources"].append(
                    "Neo4j"
                )

            else:

                combined_results[fact_id] = {
                    "id": fact_id,
                    "scheme": result["scheme"],
                    "scope": result["scope"],
                    "category": result["category"],
                    "content": result["content"],
                    "vector_score": None,
                    "graph_score": result["score"],
                    "rrf_score": 1 / (rrf_k + rank),
                    "sources": ["Neo4j"]
                }

    # Step 4: Sort the combined results
    ranked_results = sorted(
        combined_results.values(),
        key=lambda item: item["rrf_score"],
        reverse=True
    )

    return ranked_results[:top_k]


# Step 5: Create context for the LLM
def build_context(results):

    if not results:
        return ""

    context_parts = []

    for result in results:

        context_parts.append(
            f"Source ID: [{result['id']}]\n"
            f"Scheme: {result['scheme']}\n"
            f"Scope: {result['scope']}\n"
            f"Category: {result['category']}\n"
            f"Information: {result['content']}\n"
        )

    return "\n".join(context_parts)


# Step 6: Test the hybrid retrieval
if __name__ == "__main__":

    question = "What is the NFSM transplanter subsidy?"

    print("\nUSER QUESTION")
    print(question)

    results = hybrid_search(
        question,
        use_vector=True,
        use_graph=True,
        top_k=5
    )

    print("\nHYBRID RAG RESULTS\n")

    for index, result in enumerate(results, 1):

        print(f"Result {index}")

        print("ID:", result["id"])

        print("Scheme:", result["scheme"])

        print("Category:", result["category"])

        print("Content:", result["content"])

        print("Sources:", ", ".join(result["sources"]))

        print("Vector Score:", result["vector_score"])

        print("Graph Score:", result["graph_score"])

        print(
            "RRF Score:",
            round(result["rrf_score"], 6)
        )

        print("-" * 60)

    print("\nCONTEXT FOR HUGGING FACE LLM\n")

    context = build_context(results)

    print(context)