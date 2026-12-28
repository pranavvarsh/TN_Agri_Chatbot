import os
import re
import hashlib
from pathlib import Path

os.environ["ANONYMIZED_TELEMETRY"] = "False"


from sklearn.feature_extraction.text import TfidfVectorizer

# Step 1: Read the Markdown file
BASE_DIR = Path(__file__).resolve().parent

markdown = (BASE_DIR / "schemes.md").read_text(encoding="utf-8")

print("Markdown file loaded successfully!")


# Step 2: Split the content into individual facts
documents = []
metadata = []
ids = []

sections = markdown.split("\n## ")[1:]

for section in sections:

    title, body = section.split("\n", 1)

    scope, scheme_name = title.split(" | ", 1)

    facts = re.findall(r"^- \*\*(\w+)\*\* (.+)$", body, re.MULTILINE)

    for category, content in facts:

        document = f"{scheme_name}. " f"{category}: {content}"

        documents.append(document)

        metadata.append(
            {
                "scheme": scheme_name,
                "scope": scope,
                "category": category,
                "content": content,
            }
        )

        ids.append(f"S{len(documents)}")


if not documents:
    raise ValueError("Empty dataset. Run python scrape.py")
print("Total schemes:", len(sections))
print("Total chunks:", len(documents))


collection = None
index_error = None
try:
    import chromadb

    # Step 3: Convert documents into vectors
    vectorizer = TfidfVectorizer(ngram_range=(1, 2), sublinear_tf=True)

    vectors = vectorizer.fit_transform(documents)

    embeddings = vectors.toarray().astype("float32").tolist()

    print("Vectorization completed!")
    print("Vector shape:", vectors.shape)

    # Step 4: Create persistent ChromaDB
    client = chromadb.PersistentClient(
        path=os.getenv("CHROMA_PATH") or str(BASE_DIR / "chroma_db")
    )

    snapshot = hashlib.sha256(markdown.encode("utf-8")).hexdigest()[:12]

    collection = client.get_or_create_collection(
        name=f"tn_agri_schemes_{snapshot}",
        embedding_function=None,
        metadata={"hnsw:space": "cosine"},
    )

    # Step 5: Store vectors in ChromaDB
    collection.upsert(
        ids=ids, documents=documents, embeddings=embeddings, metadatas=metadata
    )

    print("ChromaDB created successfully!")
    print("Total stored documents:", collection.count())


except Exception as exc:
    collection = None
    index_error = type(exc).__name__
    print("ChromaDB unavailable:", index_error)


def ready():
    try:
        return collection is not None and collection.count() == len(ids)
    except Exception:
        return False


# Step 6: Retrieve relevant documents
def search_schemes(question, top_k=3):

    if not ready():
        raise RuntimeError("Rebuild ChromaDB")
    query_vector = vectorizer.transform([question])

    if query_vector.nnz == 0:
        return []

    results = collection.query(
        query_embeddings=query_vector.toarray().tolist(),
        n_results=min(top_k, collection.count()),
        include=["documents", "metadatas", "distances"],
    )

    matches = []

    for i, document in enumerate(results["documents"][0]):

        similarity = 1 - results["distances"][0][i]

        if similarity > 0:
            matches.append(
                {
                    "id": results["ids"][0][i],
                    "document": document,
                    "metadata": results["metadatas"][0][i],
                    "similarity": similarity,
                }
            )

    return matches


# Step 7: Test the vector database
if __name__ == "__main__":

    if not ready():
        raise SystemExit(
            "ChromaDB unavailable. Check installation and folder permissions."
        )
    question = "NFSM transplanter subsidy"

    print("\nUser Question:", question)
    print("\nRetrieved Results:\n")

    results = search_schemes(question)

    for index, result in enumerate(results, 1):

        print(f"Result {index}")
        print("Scheme:", result["metadata"]["scheme"])
        print("Content:", result["document"])
        print("Similarity:", round(result["similarity"], 4))
        print("-" * 60)
