"""
Phase 1 — Ingest and index.

Loads the BVRITH knowledge-base .docx, splits it into chunks that respect
the document's own section headings, embeds each chunk via OpenRouter, and
persists everything to a local ChromaDB collection.

Run directly to (re)build the index:
    python ingest.py
"""
import sys
import docx
import chromadb
from langchain_text_splitters import RecursiveCharacterTextSplitter
from openai import OpenAI

from config import (
    OPENROUTER_API_KEY, OPENROUTER_BASE_URL, EMBED_MODEL,
    CHUNK_SIZE, CHUNK_OVERLAP, KB_DOCX_PATH, CHROMA_DIR, CHROMA_COLLECTION,
)

_client = OpenAI(api_key=OPENROUTER_API_KEY, base_url=OPENROUTER_BASE_URL)


def load_sections(docx_path: str) -> list[dict]:
    """
    Read the .docx paragraph-by-paragraph, grouping text under each
    Heading 1 as one "section". Heading 2 lines and bullets are kept as
    plain text within the section body so their content still gets
    embedded and retrieved, just not treated as a further split point.

    Returns a list of {"section": str, "text": str} — one entry per H1.
    """
    document = docx.Document(docx_path)
    sections = []
    current_title = "Document Info"
    current_body: list[str] = []

    for para in document.paragraphs:
        text = para.text.strip()
        if not text:
            continue
        style_name = para.style.name if para.style is not None else ""
        style = (style_name or "").lower()

        if style == "heading 1":
            if current_body:
                sections.append({"section": current_title, "text": "\n".join(current_body)})
            current_title = text
            current_body = []
        elif style == "heading 2":
            current_body.append(f"\n{text}\n")
        elif style == "title":
            continue  # skip the document title itself
        else:
            current_body.append(text)

    if current_body:
        sections.append({"section": current_title, "text": "\n".join(current_body)})

    # Also pull any tables (e.g. the fee table) as their own section-tagged text,
    # since python-docx's .paragraphs skips table content entirely.
    for table in document.tables:
        rows_text = []
        for row in table.rows:
            cells = [c.text.strip() for c in row.cells]
            rows_text.append(" | ".join(cells))
        if rows_text:
            sections.append({
                "section": "4. Fee Structure",  # the only table in this doc
                "text": "Fee table:\n" + "\n".join(rows_text),
            })

    return sections


def chunk_sections(sections: list[dict]) -> list[dict]:
    """Split each section's text into overlapping chunks, tagging each with metadata."""
    splitter = RecursiveCharacterTextSplitter(
        chunk_size=CHUNK_SIZE,
        chunk_overlap=CHUNK_OVERLAP,
        separators=["\n\n", "\n", ". ", " ", ""],
    )
    chunks = []
    for sec in sections:
        pieces = splitter.split_text(sec["text"])
        for i, piece in enumerate(pieces):
            chunks.append({
                "text": piece,
                "section": sec["section"],
                "chunk_index": i,
            })
    return chunks


def embed_texts(texts: list[str]) -> list[list[float]]:
    """Embed a batch of texts via OpenRouter (OpenAI-compatible embeddings endpoint)."""
    response = _client.embeddings.create(model=EMBED_MODEL, input=texts)
    return [item.embedding for item in response.data]


def build_index(docx_path: str = KB_DOCX_PATH, persist_dir: str = CHROMA_DIR) -> int:
    """Full ingestion pipeline. Returns the total chunk count indexed."""
    sections = load_sections(docx_path)
    chunks = chunk_sections(sections)
    if not chunks:
        raise RuntimeError(f"No content extracted from {docx_path} — check the file.")

    print(f"Loaded {len(sections)} sections -> split into {len(chunks)} chunks.")

    texts = [c["text"] for c in chunks]

    # Embed in batches to stay well under per-request token limits
    BATCH = 64
    all_embeddings: list[list[float]] = []
    for start in range(0, len(texts), BATCH):
        batch = texts[start:start + BATCH]
        print(f"  embedding chunks {start}-{start + len(batch) - 1} …", flush=True)
        all_embeddings.extend(embed_texts(batch))

    client = chromadb.PersistentClient(path=persist_dir)
    # Fresh collection each run so re-ingesting doesn't duplicate/stack old chunks
    try:
        client.delete_collection(CHROMA_COLLECTION)
    except Exception:
        pass
    collection = client.create_collection(CHROMA_COLLECTION)

    collection.add(
        ids=[f"chunk-{i}" for i in range(len(chunks))],
        embeddings=all_embeddings,
        documents=texts,
        metadatas=[
            {"source": docx_path, "section": c["section"], "chunk_index": c["chunk_index"]}
            for c in chunks
        ],
    )

    print(f"Indexed {collection.count()} chunks into ChromaDB at '{persist_dir}/'.")
    return collection.count()


def verify_persistence(persist_dir: str = CHROMA_DIR) -> int:
    """Reload the store fresh and report the chunk count, to confirm persistence works."""
    client = chromadb.PersistentClient(path=persist_dir)
    collection = client.get_collection(CHROMA_COLLECTION)
    count = collection.count()
    print(f"Reloaded index from disk: {count} chunks present.")
    return count


if __name__ == "__main__":
    n = build_index()
    verify_persistence()
    if n == 0:
        sys.exit(1)
