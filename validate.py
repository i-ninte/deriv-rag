#!/usr/bin/env python3
"""
Validation Script for RAG Pipeline Artifacts

Checks:
- Required artifact files exist
- JSON is valid
- Every question has exactly one answer
- Each question has at most 3 retrieved chunks
- Cited chunk IDs are valid
- Unsupported answers have no citations
- Supported answers have citations
"""

import json
import sys
from pathlib import Path


ARTIFACTS_DIR = Path("artifacts")
QUESTIONS_FILE = Path("questions.json")

REQUIRED_ARTIFACTS = [
    "documents.json",
    "chunks.json",
    "retrieval_results.json",
    "answers.json",
    "citation_validation.json",
    "final_answers.json"
]


def load_json(path: Path) -> dict | list:
    """Load and parse a JSON file."""
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def validate():
    """Run all validation checks."""
    print("=" * 60)
    print("RAG Pipeline Validation")
    print("=" * 60)

    errors = []
    warnings = []

    # Check 1: Required files exist
    print("\n[1] Checking required files...")
    if not QUESTIONS_FILE.exists():
        errors.append(f"Missing: {QUESTIONS_FILE}")
    else:
        print(f"  OK: {QUESTIONS_FILE}")

    if not ARTIFACTS_DIR.exists():
        errors.append(f"Missing: {ARTIFACTS_DIR}/")
    else:
        for artifact in REQUIRED_ARTIFACTS:
            artifact_path = ARTIFACTS_DIR / artifact
            if not artifact_path.exists():
                errors.append(f"Missing: {artifact_path}")
            else:
                print(f"  OK: {artifact_path}")

    if errors:
        print("\nValidation FAILED - Missing required files")
        for e in errors:
            print(f"  ERROR: {e}")
        return False

    # Check 2: JSON is valid
    print("\n[2] Checking JSON validity...")
    try:
        questions = load_json(QUESTIONS_FILE)
        documents = load_json(ARTIFACTS_DIR / "documents.json")
        chunks = load_json(ARTIFACTS_DIR / "chunks.json")
        retrieval_results = load_json(ARTIFACTS_DIR / "retrieval_results.json")
        answers = load_json(ARTIFACTS_DIR / "answers.json")
        citation_validation = load_json(ARTIFACTS_DIR / "citation_validation.json")
        final_answers = load_json(ARTIFACTS_DIR / "final_answers.json")
        print("  OK: All JSON files are valid")
    except json.JSONDecodeError as e:
        errors.append(f"Invalid JSON: {e}")
        print(f"\nValidation FAILED - Invalid JSON: {e}")
        return False

    # Check 3: Every question has exactly one answer
    print("\n[3] Checking question-answer mapping...")
    question_ids = {q["id"] for q in questions}
    answer_ids = {a["id"] for a in answers}

    missing_answers = question_ids - answer_ids
    extra_answers = answer_ids - question_ids

    if missing_answers:
        errors.append(f"Questions without answers: {missing_answers}")
    if extra_answers:
        errors.append(f"Answers without questions: {extra_answers}")

    # Check for duplicates
    answer_id_list = [a["id"] for a in answers]
    if len(answer_id_list) != len(set(answer_id_list)):
        errors.append("Duplicate answer IDs found")

    if not missing_answers and not extra_answers:
        print(f"  OK: All {len(questions)} questions have exactly one answer")
    else:
        for e in errors:
            print(f"  ERROR: {e}")

    # Check 4: Each question has at most 3 retrieved chunks
    print("\n[4] Checking retrieval results...")
    chunk_id_set = {c["chunk_id"] for c in chunks}

    for result in retrieval_results:
        num_chunks = len(result.get("retrieved_chunks", []))
        if num_chunks > 3:
            errors.append(f"Question {result['id']} has {num_chunks} retrieved chunks (max 3)")
        for rc in result.get("retrieved_chunks", []):
            if rc["chunk_id"] not in chunk_id_set:
                errors.append(f"Question {result['id']}: Retrieved chunk '{rc['chunk_id']}' not in chunks.json")

    if not any("retrieved chunks" in e for e in errors):
        print(f"  OK: All retrieval results have at most 3 chunks")

    # Check 5: Cited chunk IDs are valid
    print("\n[5] Checking citation validity...")
    for answer in answers:
        q_id = answer["id"]
        citations = answer.get("citations", [])

        # Get retrieved chunk IDs for this question
        retrieval = next((r for r in retrieval_results if r["id"] == q_id), None)
        if retrieval:
            retrieved_ids = {c["chunk_id"] for c in retrieval.get("retrieved_chunks", [])}
            for citation in citations:
                if citation not in retrieved_ids:
                    errors.append(f"Question {q_id}: Citation '{citation}' not in retrieved chunks")

    if not any("Citation" in e for e in errors):
        print("  OK: All citations reference valid retrieved chunks")

    # Check 6: Unsupported answers have no citations
    print("\n[6] Checking unsupported answer citations...")
    for answer in answers:
        if not answer.get("supported", True) and answer.get("citations", []):
            errors.append(f"Question {answer['id']}: Unsupported answer has citations")

    if not any("Unsupported answer has citations" in e for e in errors):
        print("  OK: All unsupported answers have empty citations")

    # Check 7: Supported answers have citations
    print("\n[7] Checking supported answer citations...")
    for answer in answers:
        if answer.get("supported", False) and not answer.get("citations", []):
            warnings.append(f"Question {answer['id']}: Supported answer has no citations")

    if not any("Supported answer has no citations" in w for w in warnings):
        print("  OK: All supported answers have citations")
    else:
        for w in warnings:
            if "Supported answer has no citations" in w:
                print(f"  WARN: {w}")

    # Check 8: Final answers have all required fields
    print("\n[8] Checking final answers structure...")
    required_fields = ["id", "question", "answer", "supported", "citations", "retrieved_chunk_ids", "validation"]
    for fa in final_answers:
        for field in required_fields:
            if field not in fa:
                errors.append(f"Final answer {fa.get('id', '?')}: Missing field '{field}'")

    if not any("Missing field" in e for e in errors):
        print("  OK: All final answers have required fields")

    # Summary
    print("\n" + "=" * 60)
    if errors:
        print("Validation FAILED")
        print("-" * 60)
        for e in errors:
            print(f"  ERROR: {e}")
        if warnings:
            print("-" * 60)
            for w in warnings:
                print(f"  WARN: {w}")
        return False
    else:
        print("Validation PASSED")
        if warnings:
            print("-" * 60)
            for w in warnings:
                print(f"  WARN: {w}")
        print("=" * 60)
        return True


def main():
    """Main entry point."""
    success = validate()
    sys.exit(0 if success else 1)


if __name__ == "__main__":
    main()
