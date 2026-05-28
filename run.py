#!/usr/bin/env python3
"""
RAG Pipeline - Retrieval-Augmented Generation for Knowledge Base Q&A

Pipeline stages:
INIT -> DOCUMENTS_LOADED -> CHUNKS_CREATED -> INDEX_BUILT -> QUESTIONS_LOADED
-> RETRIEVAL_COMPLETE -> ANSWERS_GENERATED -> CITATIONS_VALIDATED -> RESULTS_EXPORTED
-> VALIDATION_COMPLETE
"""

import os
import json
import hashlib
import re
import time
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import faiss
from google import genai
from google.genai import errors as genai_errors
from dotenv import load_dotenv


# Configuration
CHUNK_SIZE = 500  # characters
CHUNK_OVERLAP = 50  # characters
TOP_K = 3  # number of chunks to retrieve
EMBEDDING_MODEL = "gemini-embedding-001"
GENERATION_MODEL = "gemini-2.5-flash-lite"

# Paths
DOCS_DIR = Path("docs")
QUESTIONS_FILE = Path("questions.json")
ARTIFACTS_DIR = Path("artifacts")


class RAGPipeline:
    """Main RAG pipeline class implementing all stages."""

    def __init__(self):
        self.client = None
        self.documents = []
        self.chunks = []
        self.chunk_embeddings = None
        self.faiss_index = None
        self.chunk_id_to_idx = {}
        self.questions = []
        self.retrieval_results = []
        self.answers = []
        self.validation_results = []
        self.llm_calls = []

    def run(self):
        """Execute the full pipeline."""
        print("=" * 60)
        print("RAG Pipeline - Starting")
        print("=" * 60)

        # Stage 1: INIT
        self._init()

        # Stage 2: DOCUMENTS_LOADED
        self._load_documents()

        # Stage 3: CHUNKS_CREATED
        self._create_chunks()

        # Stage 4: INDEX_BUILT
        self._build_index()

        # Stage 5: QUESTIONS_LOADED
        self._load_questions()

        # Stage 6: RETRIEVAL_COMPLETE
        self._retrieve_chunks()

        # Stage 7: ANSWERS_GENERATED
        self._generate_answers()

        # Stage 8: CITATIONS_VALIDATED
        self._validate_citations()

        # Stage 9: RESULTS_EXPORTED
        self._export_results()

        # Stage 10: VALIDATION_COMPLETE
        self._print_summary()

        print("\n" + "=" * 60)
        print("RAG Pipeline - Complete")
        print("=" * 60)

    def _init(self):
        """Initialize the pipeline: load env vars, configure API, create directories."""
        print("\n[INIT] Initializing pipeline...")

        # Load environment variables
        load_dotenv()
        api_key = os.getenv("GOOGLE_API_KEY")
        if not api_key:
            raise ValueError("GOOGLE_API_KEY not found in environment variables")

        # Initialize Google GenAI client
        self.client = genai.Client(api_key=api_key)

        # Create artifacts directory
        ARTIFACTS_DIR.mkdir(exist_ok=True)

        print(f"  - API configured")
        print(f"  - Artifacts directory: {ARTIFACTS_DIR}")

    def _load_documents(self):
        """Load all documents from the docs/ directory."""
        print("\n[DOCUMENTS_LOADED] Loading documents...")

        if not DOCS_DIR.exists():
            raise FileNotFoundError(f"Documents directory '{DOCS_DIR}' not found")

        doc_files = list(DOCS_DIR.glob("*.md")) + list(DOCS_DIR.glob("*.txt"))

        if not doc_files:
            raise ValueError(f"No .md or .txt files found in '{DOCS_DIR}'")

        for idx, file_path in enumerate(sorted(doc_files)):
            doc_id = f"doc_{idx:03d}"
            text = file_path.read_text(encoding="utf-8")

            self.documents.append({
                "doc_id": doc_id,
                "path": str(file_path),
                "text": text
            })
            print(f"  - Loaded: {file_path.name} ({len(text)} chars)")

        # Save to artifacts
        self._save_json(ARTIFACTS_DIR / "documents.json", self.documents)
        print(f"  - Saved {len(self.documents)} documents to artifacts/documents.json")

    def _create_chunks(self):
        """Split documents into overlapping chunks."""
        print("\n[CHUNKS_CREATED] Creating chunks...")
        print(f"  - Chunk size: {CHUNK_SIZE} chars")
        print(f"  - Overlap: {CHUNK_OVERLAP} chars")

        for doc in self.documents:
            doc_id = doc["doc_id"]
            text = doc["text"]

            # Create chunks with overlap
            start = 0
            chunk_idx = 0

            while start < len(text):
                end = min(start + CHUNK_SIZE, len(text))
                chunk_text = text[start:end]

                # Try to break at sentence boundary if not at end
                if end < len(text):
                    # Look for sentence end in last 100 chars
                    last_period = chunk_text.rfind('. ', max(0, len(chunk_text) - 100))
                    if last_period > CHUNK_SIZE // 2:
                        end = start + last_period + 1
                        chunk_text = text[start:end]

                chunk_id = f"{doc_id}_chunk_{chunk_idx:03d}"

                self.chunks.append({
                    "chunk_id": chunk_id,
                    "doc_id": doc_id,
                    "text": chunk_text.strip(),
                    "start_char": start,
                    "end_char": end
                })

                chunk_idx += 1
                start = end - CHUNK_OVERLAP if end < len(text) else end

        # Build chunk_id to index mapping
        for idx, chunk in enumerate(self.chunks):
            self.chunk_id_to_idx[chunk["chunk_id"]] = idx

        # Save to artifacts
        self._save_json(ARTIFACTS_DIR / "chunks.json", self.chunks)
        print(f"  - Created {len(self.chunks)} chunks")
        print(f"  - Saved to artifacts/chunks.json")

    def _build_index(self):
        """Generate embeddings and build FAISS index."""
        print("\n[INDEX_BUILT] Building FAISS index...")
        print(f"  - Embedding model: {EMBEDDING_MODEL}")

        faiss_path = ARTIFACTS_DIR / "faiss_index.bin"
        mapping_path = ARTIFACTS_DIR / "chunk_mapping.json"
        embeddings_path = ARTIFACTS_DIR / "embeddings.npy"

        # Check if index already exists and chunk count matches
        if faiss_path.exists() and mapping_path.exists():
            with open(mapping_path, "r") as f:
                mapping = json.load(f)
            if len(mapping["chunk_ids"]) == len(self.chunks):
                print("  - Loading cached FAISS index...")
                self.faiss_index = faiss.read_index(str(faiss_path))
                if embeddings_path.exists():
                    self.chunk_embeddings = np.load(str(embeddings_path))
                print(f"  - Loaded index with {self.faiss_index.ntotal} vectors")
                return

        # Generate embeddings for all chunks
        chunk_texts = [chunk["text"] for chunk in self.chunks]

        print(f"  - Generating embeddings for {len(chunk_texts)} chunks...")
        embeddings = []

        # Process in batches to avoid API limits
        batch_size = 100
        for i in range(0, len(chunk_texts), batch_size):
            batch = chunk_texts[i:i + batch_size]
            max_retries = 3
            for attempt in range(max_retries):
                try:
                    result = self.client.models.embed_content(
                        model=EMBEDDING_MODEL,
                        contents=batch
                    )
                    for embedding in result.embeddings:
                        embeddings.append(embedding.values)
                    break
                except (genai_errors.ClientError, genai_errors.ServerError) as e:
                    if attempt < max_retries - 1:
                        wait_time = 10 * (attempt + 1)
                        print(f"    API error, retrying in {wait_time}s...")
                        time.sleep(wait_time)
                    else:
                        raise

        self.chunk_embeddings = np.array(embeddings, dtype=np.float32)

        # Build FAISS index (L2 distance)
        dimension = self.chunk_embeddings.shape[1]
        self.faiss_index = faiss.IndexFlatL2(dimension)
        self.faiss_index.add(self.chunk_embeddings)

        # Save index
        faiss.write_index(self.faiss_index, str(faiss_path))

        # Save embeddings for caching
        np.save(str(embeddings_path), self.chunk_embeddings)

        # Save chunk mapping
        self._save_json(mapping_path, {
            "chunk_ids": [c["chunk_id"] for c in self.chunks],
            "dimension": dimension
        })

        print(f"  - Index built with {self.faiss_index.ntotal} vectors (dim={dimension})")
        print(f"  - Saved to artifacts/faiss_index.bin")

    def _load_questions(self):
        """Load questions from questions.json."""
        print("\n[QUESTIONS_LOADED] Loading questions...")

        if not QUESTIONS_FILE.exists():
            raise FileNotFoundError(f"Questions file '{QUESTIONS_FILE}' not found")

        with open(QUESTIONS_FILE, "r", encoding="utf-8") as f:
            self.questions = json.load(f)

        # Validate schema
        for q in self.questions:
            if "id" not in q or "question" not in q:
                raise ValueError(f"Invalid question format: {q}")

        print(f"  - Loaded {len(self.questions)} questions")

    def _retrieve_chunks(self):
        """Retrieve top-k relevant chunks for each question."""
        print("\n[RETRIEVAL_COMPLETE] Retrieving chunks...")
        print(f"  - Top-k: {TOP_K}")

        for question in self.questions:
            q_id = question["id"]
            q_text = question["question"]

            # Generate embedding for the question with retry
            max_retries = 3
            for attempt in range(max_retries):
                try:
                    result = self.client.models.embed_content(
                        model=EMBEDDING_MODEL,
                        contents=q_text
                    )
                    q_embedding = np.array([result.embeddings[0].values], dtype=np.float32)
                    break
                except (genai_errors.ClientError, genai_errors.ServerError) as e:
                    if attempt < max_retries - 1:
                        wait_time = 10 * (attempt + 1)
                        print(f"    API error, retrying in {wait_time}s...")
                        time.sleep(wait_time)
                    else:
                        raise

            # Search FAISS index
            distances, indices = self.faiss_index.search(q_embedding, TOP_K)

            # Build retrieval result
            retrieved_chunks = []
            for dist, idx in zip(distances[0], indices[0]):
                if idx < len(self.chunks):
                    chunk = self.chunks[idx]
                    # Convert L2 distance to similarity score (inverse, normalized)
                    score = 1.0 / (1.0 + float(dist))
                    retrieved_chunks.append({
                        "chunk_id": chunk["chunk_id"],
                        "doc_id": chunk["doc_id"],
                        "score": round(score, 4),
                        "text": chunk["text"]
                    })

            self.retrieval_results.append({
                "id": q_id,
                "question": q_text,
                "retrieved_chunks": retrieved_chunks
            })

            print(f"  - Q{q_id}: Retrieved {len(retrieved_chunks)} chunks")

        # Save to artifacts
        self._save_json(ARTIFACTS_DIR / "retrieval_results.json", self.retrieval_results)
        print(f"  - Saved to artifacts/retrieval_results.json")

    def _generate_answers(self):
        """Generate answers using the LLM with retrieved context."""
        print("\n[ANSWERS_GENERATED] Generating answers...")
        print(f"  - Model: {GENERATION_MODEL}")

        for retrieval in self.retrieval_results:
            q_id = retrieval["id"]
            q_text = retrieval["question"]
            chunks = retrieval["retrieved_chunks"]

            # Build context from retrieved chunks
            context_parts = []
            for chunk in chunks:
                context_parts.append(f"[{chunk['chunk_id']}]\n{chunk['text']}")
            context = "\n\n".join(context_parts)

            # Build prompt
            prompt = f"""You are an AI assistant answering questions based ONLY on the provided context.

CONTEXT:
{context}

QUESTION: {q_text}

INSTRUCTIONS:
1. Answer ONLY based on the information in the CONTEXT above
2. If the answer is NOT supported by the context, respond with: "The knowledge base does not provide enough information to answer this."
3. Include citations using the chunk IDs in square brackets (e.g., [doc_001_chunk_002])
4. Do NOT make up information not present in the context
5. Be concise and accurate

Respond in this exact JSON format:
{{
  "answer": "Your answer here with [chunk_id] citations",
  "supported": true or false,
  "citations": ["chunk_id_1", "chunk_id_2"]
}}

If unsupported, use:
{{
  "answer": "The knowledge base does not provide enough information to answer this.",
  "supported": false,
  "citations": []
}}

JSON Response:"""

            # Generate answer with retry logic for rate limits
            max_retries = 3
            for attempt in range(max_retries):
                try:
                    response = self.client.models.generate_content(
                        model=GENERATION_MODEL,
                        contents=prompt
                    )
                    response_text = response.text.strip()
                    break
                except genai_errors.ClientError as e:
                    if "429" in str(e) and attempt < max_retries - 1:
                        wait_time = 15 * (attempt + 1)
                        print(f"    Rate limited, waiting {wait_time}s...")
                        time.sleep(wait_time)
                    else:
                        raise

            # Small delay between requests to avoid rate limits
            time.sleep(2)

            # Log LLM call
            self._log_llm_call(
                stage="answer_generation",
                question_id=q_id,
                prompt=prompt,
                response=response_text
            )

            # Parse response
            answer_data = self._parse_answer_response(response_text, q_id)

            self.answers.append({
                "id": q_id,
                "question": q_text,
                "answer": answer_data["answer"],
                "supported": answer_data["supported"],
                "citations": answer_data["citations"]
            })

            status = "supported" if answer_data["supported"] else "unsupported"
            print(f"  - Q{q_id}: {status}, {len(answer_data['citations'])} citations")

        # Save to artifacts
        self._save_json(ARTIFACTS_DIR / "answers.json", self.answers)
        print(f"  - Saved to artifacts/answers.json")

    def _parse_answer_response(self, response_text: str, q_id: int) -> dict:
        """Parse the LLM response into structured answer data."""
        # Try to extract JSON from response
        try:
            # Find JSON in response
            json_match = re.search(r'\{[\s\S]*\}', response_text)
            if json_match:
                data = json.loads(json_match.group())
                return {
                    "answer": data.get("answer", "Error parsing response"),
                    "supported": data.get("supported", False),
                    "citations": data.get("citations", [])
                }
        except json.JSONDecodeError:
            pass

        # Fallback: treat as unsupported
        return {
            "answer": "Error parsing LLM response. Please try again.",
            "supported": False,
            "citations": []
        }

    def _validate_citations(self):
        """Validate citations for each answer."""
        print("\n[CITATIONS_VALIDATED] Validating citations...")

        for answer in self.answers:
            q_id = answer["id"]
            issues = []

            # Get retrieved chunk IDs for this question
            retrieval = next(r for r in self.retrieval_results if r["id"] == q_id)
            retrieved_chunk_ids = {c["chunk_id"] for c in retrieval["retrieved_chunks"]}

            # Validation 1: Check if cited chunk IDs exist in retrieved chunks
            for citation in answer["citations"]:
                if citation not in retrieved_chunk_ids:
                    issues.append(f"Citation '{citation}' not in retrieved chunks")

            # Validation 2: If supported=true, must have citations
            if answer["supported"] and len(answer["citations"]) == 0:
                issues.append("Supported answer must have at least one citation")

            # Validation 3: If supported=false, citations must be empty
            if not answer["supported"] and len(answer["citations"]) > 0:
                issues.append("Unsupported answer should not have citations")

            # Validation 4: Grounding check - verify key terms appear in cited chunks
            if answer["supported"] and answer["citations"]:
                grounding_issues = self._check_grounding(answer, retrieval)
                issues.extend(grounding_issues)

            passed = len(issues) == 0
            self.validation_results.append({
                "id": q_id,
                "passed": passed,
                "issues": issues
            })

            status = "PASS" if passed else f"FAIL ({len(issues)} issues)"
            print(f"  - Q{q_id}: {status}")

        # Save to artifacts
        self._save_json(ARTIFACTS_DIR / "citation_validation.json", self.validation_results)
        print(f"  - Saved to artifacts/citation_validation.json")

    def _check_grounding(self, answer: dict, retrieval: dict) -> list:
        """Check if answer is grounded in cited chunks."""
        issues = []

        # Get cited chunk texts
        cited_texts = []
        for chunk in retrieval["retrieved_chunks"]:
            if chunk["chunk_id"] in answer["citations"]:
                cited_texts.append(chunk["text"].lower())

        if not cited_texts:
            return issues

        combined_cited_text = " ".join(cited_texts)
        answer_text = answer["answer"].lower()

        # Extract numbers from answer
        answer_numbers = re.findall(r'\b\d+(?:\.\d+)?(?:\s*%|\s*days?|\s*hours?|\s*minutes?|\s*mb|\s*gb)?\b', answer_text)

        # Check if numbers in answer appear in cited text
        for num in answer_numbers:
            num_clean = num.strip()
            if num_clean and num_clean not in combined_cited_text:
                # Only flag significant numbers (not like "1" or "2" which are common)
                if len(num_clean) > 1 or any(c.isdigit() and int(c) > 2 for c in num_clean if c.isdigit()):
                    issues.append(f"Numeric claim '{num_clean}' not found in cited chunks")

        return issues

    def _export_results(self):
        """Export final combined results."""
        print("\n[RESULTS_EXPORTED] Exporting final results...")

        final_results = []

        for answer in self.answers:
            q_id = answer["id"]

            # Get retrieval data
            retrieval = next(r for r in self.retrieval_results if r["id"] == q_id)
            retrieved_chunk_ids = [c["chunk_id"] for c in retrieval["retrieved_chunks"]]

            # Get validation data
            validation = next(v for v in self.validation_results if v["id"] == q_id)

            final_results.append({
                "id": q_id,
                "question": answer["question"],
                "answer": answer["answer"],
                "supported": answer["supported"],
                "citations": answer["citations"],
                "retrieved_chunk_ids": retrieved_chunk_ids,
                "validation": {
                    "passed": validation["passed"],
                    "issues": validation["issues"]
                }
            })

        # Save to artifacts
        self._save_json(ARTIFACTS_DIR / "final_answers.json", final_results)
        print(f"  - Saved to artifacts/final_answers.json")

        # Save LLM calls log
        if self.llm_calls:
            with open(ARTIFACTS_DIR / "llm_calls.jsonl", "w", encoding="utf-8") as f:
                for call in self.llm_calls:
                    f.write(json.dumps(call) + "\n")
            print(f"  - Saved {len(self.llm_calls)} LLM calls to artifacts/llm_calls.jsonl")

    def _print_summary(self):
        """Print pipeline summary."""
        print("\n[VALIDATION_COMPLETE] Pipeline Summary")
        print("-" * 40)

        num_documents = len(self.documents)
        num_chunks = len(self.chunks)
        num_questions = len(self.questions)
        num_supported = sum(1 for a in self.answers if a["supported"])
        num_validation_failures = sum(1 for v in self.validation_results if not v["passed"])

        print(f"  Documents loaded:      {num_documents}")
        print(f"  Chunks created:        {num_chunks}")
        print(f"  Questions processed:   {num_questions}")
        print(f"  Supported answers:     {num_supported}")
        print(f"  Unsupported answers:   {num_questions - num_supported}")
        print(f"  Validation failures:   {num_validation_failures}")
        print("-" * 40)

    def _save_json(self, path: Path, data):
        """Save data as JSON file."""
        with open(path, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2, ensure_ascii=False)

    def _log_llm_call(self, stage: str, question_id: int, prompt: str, response: str):
        """Log an LLM API call."""
        prompt_hash = hashlib.md5(prompt.encode()).hexdigest()[:8]

        self.llm_calls.append({
            "stage": stage,
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "provider": "google",
            "model": GENERATION_MODEL,
            "question_id": question_id,
            "prompt_hash": prompt_hash,
            "input_artifacts": ["artifacts/retrieval_results.json"],
            "output_artifact": "artifacts/answers.json"
        })


def main():
    """Main entry point."""
    pipeline = RAGPipeline()
    pipeline.run()


if __name__ == "__main__":
    main()
