"""
Phase 2: Document-Aware Retrieval System
Separates Documents/ (primary evidence) from Reference/ (supporting materials)
"""

import os
import re
from typing import List, Dict, Tuple, Optional
from dataclasses import dataclass, field
import logging
from pathlib import Path

# Azure OpenAI imports
from openai import AzureOpenAI
from docx import Document
import chromadb
from chromadb.config import Settings
import json

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


@dataclass
class DocumentChunk:
    """Represents a chunk of text from a document"""
    content: str
    document_path: str
    document_name: str
    document_type: str  # "Documents" or "Reference"
    chunk_index: int
    metadata: Dict = field(default_factory=dict)


@dataclass
class RetrievalResult:
    """Result from document retrieval"""
    chunks: List[DocumentChunk]
    primary_sources: List[str]  # Documents from Documents/
    reference_sources: List[str]  # Documents from Reference/
    total_chunks: int


class DocumentAwareRetriever:
    """
    Intelligent document retrieval with:
    1. Separate Documents/ and Reference/ indexing
    2. Fuzzy document type matching
    3. Priority-based retrieval (Documents first)
    """

    # Common document type patterns for fuzzy matching
    DOC_TYPE_PATTERNS = {
        'gc_report': ['gc', 'general contractor', 'field report', 'contractor report'],
        'ser_memo': ['ser', 'structural engineer', 'redesign memo', 'design memo'],
        'geotech': ['geotech', 'geotechnical', 'soil report', 'boring log'],
        'utility': ['utility', 'duct bank', 'electrical', 'conflict'],
        'structural': ['structural', 'calculation', 'beam', 'column', 'foundation'],
        'bim': ['bim', 'model', 'revit', 'coordination'],
        'drawing': ['drawing', 'plan', 'sheet', 'detail'],
        'photo': ['photo', 'image', 'picture'],
        'permit': ['permit', 'approval', 'authority'],
        'inspection': ['inspection', 'report', 'jha', 'safety']
    }

    def __init__(self, azure_config_path: str = "azure_config.json"):
        """Initialize with Azure OpenAI configuration"""
        # Load Azure config
        with open(azure_config_path, 'r') as f:
            config = json.load(f)

        self.client = AzureOpenAI(
            azure_endpoint=config['endpoint'],
            api_key=config['api_key'],
            api_version=config['api_version']
        )
        self.embedding_deployment = config['embedding_deployment']

        # Initialize ChromaDB
        self.chroma_client = chromadb.Client(Settings(
            anonymized_telemetry=False,
            allow_reset=True
        ))

        self.documents_collection = None
        self.reference_collection = None

        # Document metadata
        self.document_chunks: Dict[str, List[DocumentChunk]] = {
            'Documents': [],
            'Reference': []
        }

    def index_project_folder(self, project_folder: str, chunk_size: int = 300, overlap: int = 100):
        """
        Index a project folder, separating Documents/ and Reference/

        Args:
            project_folder: Path to project folder (e.g., "1_Structure_Design_Change")
            chunk_size: Words per chunk
            overlap: Overlap words between chunks
        """
        logger.info(f"Indexing project folder: {project_folder}")

        documents_path = os.path.join(project_folder, "Documents")
        reference_path = os.path.join(project_folder, "Reference")

        # Reset ChromaDB collections
        try:
            self.chroma_client.delete_collection("documents_primary")
            self.chroma_client.delete_collection("documents_reference")
        except:
            pass

        self.documents_collection = self.chroma_client.create_collection(
            name="documents_primary",
            metadata={"description": "Primary evidence documents"}
        )

        self.reference_collection = self.chroma_client.create_collection(
            name="documents_reference",
            metadata={"description": "Reference materials"}
        )

        # Index Documents/ folder
        if os.path.exists(documents_path):
            logger.info(f"Indexing Documents/ folder...")
            self._index_folder(documents_path, "Documents", chunk_size, overlap)

        # Index Reference/ folder
        if os.path.exists(reference_path):
            logger.info(f"Indexing Reference/ folder...")
            self._index_folder(reference_path, "Reference", chunk_size, overlap)

        logger.info(f"Indexing complete:")
        logger.info(f"  Primary documents: {len(self.document_chunks['Documents'])} chunks")
        logger.info(f"  Reference materials: {len(self.document_chunks['Reference'])} chunks")

    def _index_folder(self, folder_path: str, folder_type: str, chunk_size: int, overlap: int):
        """Index all .docx files in a folder"""
        collection = self.documents_collection if folder_type == "Documents" else self.reference_collection

        for filename in os.listdir(folder_path):
            if filename.endswith('.docx') and not filename.startswith('~'):
                file_path = os.path.join(folder_path, filename)
                logger.info(f"  Indexing: {filename}")

                # Extract text and chunk it
                chunks = self._extract_and_chunk(file_path, filename, folder_type, chunk_size, overlap)

                # Store chunks
                self.document_chunks[folder_type].extend(chunks)

                # Add to ChromaDB
                for chunk in chunks:
                    embedding = self._get_embedding(chunk.content)

                    collection.add(
                        embeddings=[embedding],
                        documents=[chunk.content],
                        metadatas=[{
                            'document_name': chunk.document_name,
                            'document_path': chunk.document_path,
                            'chunk_index': chunk.chunk_index,
                            'folder_type': folder_type
                        }],
                        ids=[f"{folder_type}_{filename}_{chunk.chunk_index}"]
                    )

    def _extract_and_chunk(self, file_path: str, filename: str, folder_type: str,
                          chunk_size: int, overlap: int) -> List[DocumentChunk]:
        """Extract text from .docx and chunk it"""
        doc = Document(file_path)
        paragraphs = [p.text.strip() for p in doc.paragraphs if p.text.strip()]

        # Filter out title-only paragraphs
        filtered_paragraphs = []
        for content in paragraphs:
            words = content.split()
            is_title = (
                len(words) <= 5 or
                (len(words) <= 8 and not content.endswith('.')) or
                content.isupper() or
                (len(content) < 50 and not any(c in content for c in [',', ';', ':']))
            )
            if not is_title:
                filtered_paragraphs.append(content)

        # Join all text
        full_text = ' '.join(filtered_paragraphs)
        words = full_text.split()

        # Create overlapping chunks
        chunks = []
        chunk_index = 0

        i = 0
        while i < len(words):
            chunk_words = words[i:i + chunk_size]
            chunk_text = ' '.join(chunk_words)

            chunks.append(DocumentChunk(
                content=chunk_text,
                document_path=file_path,
                document_name=filename,
                document_type=folder_type,
                chunk_index=chunk_index,
                metadata={'word_count': len(chunk_words)}
            ))

            chunk_index += 1
            i += chunk_size - overlap

        return chunks

    def _get_embedding(self, text: str) -> List[float]:
        """Get embedding from Azure OpenAI"""
        response = self.client.embeddings.create(
            input=text,
            model=self.embedding_deployment
        )
        return response.data[0].embedding

    def retrieve_for_instruction(self, check_instruction: str,
                                 top_k_primary: int = 5,
                                 top_k_reference: int = 3,
                                 document_type_hints: Optional[List[str]] = None) -> RetrievalResult:
        """
        Retrieve documents for a check instruction with priority-based retrieval

        Args:
            check_instruction: The checking instruction (e.g., "Check GC reports against SER")
            top_k_primary: Number of chunks from Documents/ folder
            top_k_reference: Number of chunks from Reference/ folder
            document_type_hints: Optional hints for document types to prioritize

        Returns:
            RetrievalResult with prioritized chunks
        """
        logger.info(f"Retrieving for instruction: {check_instruction[:80]}...")

        # Get query embedding
        query_embedding = self._get_embedding(check_instruction)

        # Query primary documents first
        primary_results = self.documents_collection.query(
            query_embeddings=[query_embedding],
            n_results=top_k_primary
        )

        # Query reference documents
        reference_results = self.reference_collection.query(
            query_embeddings=[query_embedding],
            n_results=top_k_reference
        )

        # Build result chunks
        all_chunks = []
        primary_sources = set()
        reference_sources = set()

        # Add primary documents first
        for i, doc_id in enumerate(primary_results['ids'][0]):
            metadata = primary_results['metadatas'][0][i]
            content = primary_results['documents'][0][i]

            chunk = DocumentChunk(
                content=content,
                document_path=metadata['document_path'],
                document_name=metadata['document_name'],
                document_type="Documents",
                chunk_index=metadata['chunk_index'],
                metadata={'distance': primary_results['distances'][0][i] if 'distances' in primary_results else None}
            )

            all_chunks.append(chunk)
            primary_sources.add(metadata['document_name'])

        # Add reference documents
        for i, doc_id in enumerate(reference_results['ids'][0]):
            metadata = reference_results['metadatas'][0][i]
            content = reference_results['documents'][0][i]

            chunk = DocumentChunk(
                content=content,
                document_path=metadata['document_path'],
                document_name=metadata['document_name'],
                document_type="Reference",
                chunk_index=metadata['chunk_index'],
                metadata={'distance': reference_results['distances'][0][i] if 'distances' in reference_results else None}
            )

            all_chunks.append(chunk)
            reference_sources.add(metadata['document_name'])

        # Apply document type filtering if hints provided
        if document_type_hints:
            all_chunks = self._filter_by_document_type(all_chunks, document_type_hints)

        result = RetrievalResult(
            chunks=all_chunks,
            primary_sources=sorted(list(primary_sources)),
            reference_sources=sorted(list(reference_sources)),
            total_chunks=len(all_chunks)
        )

        logger.info(f"Retrieved {len(result.chunks)} chunks from {len(result.primary_sources)} primary + {len(result.reference_sources)} reference sources")

        return result

    def _filter_by_document_type(self, chunks: List[DocumentChunk],
                                 document_type_hints: List[str]) -> List[DocumentChunk]:
        """
        Filter chunks using fuzzy document type matching

        Args:
            chunks: List of document chunks
            document_type_hints: Keywords like ['gc', 'ser', 'geotech']

        Returns:
            Filtered chunks matching document types
        """
        # Build pattern matching scores
        scored_chunks = []

        for chunk in chunks:
            doc_name_lower = chunk.document_name.lower()
            score = 0

            # Check against hints
            for hint in document_type_hints:
                hint_lower = hint.lower()

                # Direct match
                if hint_lower in doc_name_lower:
                    score += 10

                # Check against known patterns
                for doc_type, patterns in self.DOC_TYPE_PATTERNS.items():
                    if hint_lower in patterns:
                        for pattern in patterns:
                            if pattern in doc_name_lower:
                                score += 5
                                break

            scored_chunks.append((score, chunk))

        # Sort by score (descending) and return
        scored_chunks.sort(key=lambda x: x[0], reverse=True)

        # Return chunks with score > 0, or all if none matched
        filtered = [chunk for score, chunk in scored_chunks if score > 0]

        if not filtered:
            logger.warning(f"No chunks matched document type hints: {document_type_hints}")
            return chunks

        logger.info(f"Filtered to {len(filtered)}/{len(chunks)} chunks using document type hints")
        return filtered

    def extract_document_hints_from_instruction(self, check_instruction: str) -> List[str]:
        """
        Extract document type hints from check instruction

        Example:
            "Check GC field reports against SER narrative"
            → ['gc', 'ser']
        """
        hints = []
        instruction_lower = check_instruction.lower()

        # Check against all known patterns
        for doc_type, patterns in self.DOC_TYPE_PATTERNS.items():
            for pattern in patterns:
                if pattern in instruction_lower:
                    hints.append(doc_type)
                    break

        return hints


# Test function
def test_retriever(project_folder: str):
    """Test the document-aware retriever"""
    print("\n" + "="*80)
    print("TESTING DOCUMENT-AWARE RETRIEVER")
    print("="*80)

    retriever = DocumentAwareRetriever()

    # Index the project folder
    print(f"\nIndexing: {project_folder}")
    retriever.index_project_folder(project_folder)

    # Test retrieval with example instruction
    test_instruction = "Check GC field reports, survey logs, and photos against SER's redesign narrative."

    print(f"\nTest instruction: {test_instruction}")

    # Extract document hints
    hints = retriever.extract_document_hints_from_instruction(test_instruction)
    print(f"Extracted document hints: {hints}")

    # Retrieve documents
    result = retriever.retrieve_for_instruction(
        test_instruction,
        top_k_primary=5,
        top_k_reference=2,
        document_type_hints=hints
    )

    print(f"\nRetrieval Results:")
    print(f"  Total chunks: {result.total_chunks}")
    print(f"  Primary sources: {result.primary_sources}")
    print(f"  Reference sources: {result.reference_sources}")

    print(f"\nFirst chunk preview:")
    if result.chunks:
        chunk = result.chunks[0]
        print(f"  Source: {chunk.document_name} ({chunk.document_type})")
        print(f"  Content: {chunk.content[:200]}...")

    return retriever, result


if __name__ == "__main__":
    import sys

    project_folder = "1_Structure_Design_Change"

    if len(sys.argv) > 1:
        project_folder = sys.argv[1]

    print(f"Testing retriever with: {project_folder}")
    retriever, result = test_retriever(project_folder)
