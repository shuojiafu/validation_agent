"""
Azure-Powered Contract Validation System
Uses Azure OpenAI for embeddings, LLM analysis, and enhanced validation
"""

import os
import re
import json
from typing import List, Dict, Tuple, Optional, Any
from dataclasses import dataclass, asdict
from pathlib import Path
import logging

# Document processing
from docx import Document

# Azure OpenAI
from openai import AzureOpenAI
import numpy as np
import pandas as pd
from sklearn.metrics.pairwise import cosine_similarity

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


@dataclass
class ValidationFact:
    """Represents a single validation fact to be checked"""
    domain: str
    objective: str
    fact_id: str
    fact_text: str
    requirement: Optional[str] = None


@dataclass
class DocumentChunk:
    """Represents a chunk of document with metadata"""
    content: str
    doc_name: str
    chunk_id: int
    paragraph_num: int


@dataclass
class ValidationResult:
    """Represents the result of validating a single fact"""
    fact: ValidationFact
    found_evidence: List[Dict[str, Any]]
    conflicts: List[Dict[str, Any]]
    meets_requirement: bool
    confidence_score: float
    summary: str
    llm_analysis: Optional[str] = None


class AzureConfig:
    """Configuration for Azure OpenAI"""

    def __init__(self, config_file: str = "azure_config.json"):
        self.config_file = config_file
        self.load_config()

    def load_config(self):
        """Load Azure configuration from file or environment variables"""
        if os.path.exists(self.config_file):
            with open(self.config_file, 'r') as f:
                config = json.load(f)
                self.endpoint = config.get('endpoint')
                self.api_key = config.get('api_key')
                self.api_version = config.get('api_version', '2024-02-01')
                self.embedding_deployment = config.get('embedding_deployment', 'text-embedding-ada-002')
                self.chat_deployment = config.get('chat_deployment', 'gpt-4')
        else:
            # Try environment variables
            self.endpoint = os.getenv('AZURE_OPENAI_ENDPOINT')
            self.api_key = os.getenv('AZURE_OPENAI_API_KEY')
            self.api_version = os.getenv('AZURE_OPENAI_API_VERSION', '2024-02-01')
            self.embedding_deployment = os.getenv('AZURE_EMBEDDING_DEPLOYMENT', 'text-embedding-ada-002')
            self.chat_deployment = os.getenv('AZURE_CHAT_DEPLOYMENT', 'gpt-4')

        if not self.endpoint or not self.api_key:
            logger.warning("Azure OpenAI credentials not found. Please configure azure_config.json or set environment variables.")


class DocumentExtractor:
    """Extracts and processes content from .docx files"""

    def __init__(self, chunk_size: int = 500):
        self.chunk_size = chunk_size

    def extract_text_from_docx(self, file_path: str) -> str:
        """Extract all text from a .docx file"""
        try:
            doc = Document(file_path)
            full_text = []
            for para in doc.paragraphs:
                if para.text.strip():
                    full_text.append(para.text.strip())
            return '\n'.join(full_text)
        except Exception as e:
            logger.error(f"Error extracting text from {file_path}: {e}")
            return ""

    def extract_paragraphs(self, file_path: str) -> List[str]:
        """Extract paragraphs from a .docx file"""
        try:
            doc = Document(file_path)
            paragraphs = [para.text.strip() for para in doc.paragraphs if para.text.strip()]
            return paragraphs
        except Exception as e:
            logger.error(f"Error extracting paragraphs from {file_path}: {e}")
            return []

    def chunk_text(self, text: str, overlap: int = 100) -> List[str]:
        """Split text into overlapping chunks"""
        words = text.split()
        chunks = []

        if len(words) <= self.chunk_size:
            return [text]

        for i in range(0, len(words), self.chunk_size - overlap):
            chunk_words = words[i:i + self.chunk_size]
            chunks.append(' '.join(chunk_words))

            if i + self.chunk_size >= len(words):
                break

        return chunks

    def extract_document_chunks(self, file_path: str) -> List[DocumentChunk]:
        """Extract document as structured chunks with metadata"""
        doc_name = Path(file_path).name
        paragraphs = self.extract_paragraphs(file_path)

        chunks = []
        chunk_id = 0

        for para_num, para in enumerate(paragraphs):
            if len(para.split()) > self.chunk_size:
                sub_chunks = self.chunk_text(para)
                for sub_chunk in sub_chunks:
                    chunks.append(DocumentChunk(
                        content=sub_chunk,
                        doc_name=doc_name,
                        chunk_id=chunk_id,
                        paragraph_num=para_num
                    ))
                    chunk_id += 1
            else:
                chunks.append(DocumentChunk(
                    content=para,
                    doc_name=doc_name,
                    chunk_id=chunk_id,
                    paragraph_num=para_num
                ))
                chunk_id += 1

        return chunks


class ValidationFactsParser:
    """Parses validation facts from Validation_Facts.docx"""

    def __init__(self):
        self.extractor = DocumentExtractor()

    def parse_validation_facts(self, file_path: str, start_bullet: int = 2) -> List[ValidationFact]:
        """Parse validation facts from the validation document"""
        try:
            doc = Document(file_path)
            facts = []

            current_domain = None
            current_objective = None
            fact_counter = 0
            in_facts_section = False
            bullet_count = 0

            for para in doc.paragraphs:
                text = para.text.strip()

                if not text:
                    continue

                if re.match(r'^\d+\.', text):
                    bullet_count += 1
                    if bullet_count < start_bullet:
                        continue

                if bullet_count < start_bullet:
                    continue

                # Match "Domain:" or "Domain A –" or "3. Domain B –" patterns
                domain_match = re.match(r'^\d*\.?\s*Domain\s*([A-Z]?\s*[–:-]?\s*.+?)$', text, re.IGNORECASE)
                if domain_match or text.startswith("Domain:"):
                    if domain_match:
                        current_domain = domain_match.group(1).strip().lstrip('–:- ').strip()
                    else:
                        current_domain = text.replace("Domain:", "").strip()
                    in_facts_section = False
                    current_objective = None
                    logger.info(f"Found domain: {current_domain}")
                    continue

                if "Validation Objective:" in text or text.startswith("Objective:"):
                    current_objective = text.split(":", 1)[1].strip() if ":" in text else text
                    in_facts_section = False
                    logger.info(f"Found objective: {current_objective}")
                    continue

                if text.lower().startswith("facts:") or "facts to check:" in text.lower():
                    in_facts_section = True
                    continue

                # Check for FACT pattern (e.g., "FACT A1 –" or "FACT B2:")
                fact_match = re.match(r'^FACT\s+[A-Z]\d+\s*[–:-]?\s*(.+)', text, re.IGNORECASE)
                if fact_match and current_objective:
                    fact_text = fact_match.group(1).strip()
                    if fact_text:
                        fact_counter += 1
                        facts.append(ValidationFact(
                            domain=current_domain or "General",
                            objective=current_objective,
                            fact_id=f"FACT_{fact_counter:03d}",
                            fact_text=fact_text,
                            requirement=None
                        ))
                    continue

                if in_facts_section and current_domain and current_objective:
                    if re.match(r'^[\-\•\*]|\d+\.', text) or text[0].isupper():
                        fact_text = re.sub(r'^[\-\•\*\d\.]+\s*', '', text).strip()

                        if fact_text:
                            fact_counter += 1
                            facts.append(ValidationFact(
                                domain=current_domain,
                                objective=current_objective,
                                fact_id=f"FACT_{fact_counter:03d}",
                                fact_text=fact_text,
                                requirement=None
                            ))

            logger.info(f"Parsed {len(facts)} validation facts from {file_path}")
            return facts

        except Exception as e:
            logger.error(f"Error parsing validation facts: {e}")
            return []


class AzureEmbeddingRetriever:
    """Semantic search using Azure OpenAI embeddings"""

    def __init__(self, azure_config: AzureConfig):
        """Initialize with Azure OpenAI configuration"""
        logger.info("Initializing Azure OpenAI client for embeddings...")
        self.config = azure_config
        self.client = AzureOpenAI(
            api_key=azure_config.api_key,
            api_version=azure_config.api_version,
            azure_endpoint=azure_config.endpoint
        )
        self.chunk_embeddings = None
        self.chunks = None

    def get_embedding(self, text: str) -> np.ndarray:
        """Get embedding for a single text using Azure OpenAI"""
        try:
            response = self.client.embeddings.create(
                input=text,
                model=self.config.embedding_deployment
            )
            return np.array(response.data[0].embedding)
        except Exception as e:
            logger.error(f"Error getting embedding: {e}")
            return np.zeros(1536)  # Return zero vector on error

    def embed_chunks(self, chunks: List[DocumentChunk]) -> np.ndarray:
        """Create embeddings for all document chunks using Azure OpenAI"""
        logger.info(f"Creating Azure OpenAI embeddings for {len(chunks)} chunks...")

        embeddings = []
        for i, chunk in enumerate(chunks):
            if i % 10 == 0:
                logger.info(f"Processing chunk {i+1}/{len(chunks)}")

            embedding = self.get_embedding(chunk.content)
            embeddings.append(embedding)

        self.chunks = chunks
        self.chunk_embeddings = np.array(embeddings)
        logger.info("Embeddings created successfully")
        return self.chunk_embeddings

    def search(self, query: str, top_k: int = 10) -> List[Tuple[DocumentChunk, float]]:
        """Perform semantic search using Azure embeddings"""
        if self.chunk_embeddings is None or self.chunks is None:
            raise ValueError("Must call embed_chunks first")

        query_embedding = self.get_embedding(query).reshape(1, -1)
        similarities = cosine_similarity(query_embedding, self.chunk_embeddings)[0]

        top_indices = np.argsort(similarities)[::-1][:top_k]
        results = [(self.chunks[idx], float(similarities[idx])) for idx in top_indices]
        return results


class AzureLLMAnalyzer:
    """Uses Azure OpenAI GPT models for enhanced analysis"""

    def __init__(self, azure_config: AzureConfig):
        self.config = azure_config
        self.client = AzureOpenAI(
            api_key=azure_config.api_key,
            api_version=azure_config.api_version,
            azure_endpoint=azure_config.endpoint
        )

    def analyze_evidence(self, fact: ValidationFact, evidence: List[Dict[str, Any]]) -> str:
        """Use Azure GPT to analyze evidence for a fact"""
        if not evidence:
            return "No evidence found to analyze."

        evidence_text = "\n\n".join([
            f"[Evidence {i+1}] From {ev['doc_name']}:\n{ev['content']}"
            for i, ev in enumerate(evidence[:5])
        ])

        prompt = f"""You are analyzing contract documents for infrastructure projects.

Validation Fact: {fact.fact_text}
Domain: {fact.domain}
Objective: {fact.objective}

Evidence found in documents:
{evidence_text}

Based on the evidence above, provide a clear analysis:
1. Does the evidence support the validation fact?
2. What specific information from the documents is relevant?
3. Are there any gaps or concerns?
4. What is your confidence level (High/Medium/Low) and why?

Provide a concise, professional analysis."""

        try:
            response = self.client.chat.completions.create(
                model=self.config.chat_deployment,
                messages=[
                    {"role": "system", "content": "You are an expert contract analyst for infrastructure projects. Provide accurate, fact-based analysis grounded in the provided evidence."},
                    {"role": "user", "content": prompt}
                ],
                temperature=0.3,
                max_tokens=800
            )

            return response.choices[0].message.content

        except Exception as e:
            logger.error(f"Error in LLM analysis: {e}")
            return f"Error performing LLM analysis: {str(e)}"

    def detect_conflicts_llm(self, evidence_list: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """Use Azure GPT to detect conflicts in evidence"""
        if len(evidence_list) < 2:
            return []

        evidence_text = "\n\n".join([
            f"[Passage {i+1}] From {ev['doc_name']}:\n{ev['content']}"
            for i, ev in enumerate(evidence_list[:10])
        ])

        prompt = f"""Analyze the following passages from contract documents and identify any contradictions or conflicts:

{evidence_text}

List any conflicts, contradictions, or inconsistencies you find. If there are no conflicts, state "No conflicts detected."

Format your response as:
- Conflict: [Brief description]
  Between: [Passage numbers]
  Reason: [Explanation]"""

        try:
            response = self.client.chat.completions.create(
                model=self.config.chat_deployment,
                messages=[
                    {"role": "system", "content": "You are analyzing contract documents for contradictions and inconsistencies."},
                    {"role": "user", "content": prompt}
                ],
                temperature=0.2,
                max_tokens=500
            )

            result = response.choices[0].message.content

            if "no conflicts" in result.lower():
                return []

            # Parse conflicts (simple parsing, can be enhanced)
            conflicts = []
            if "conflict:" in result.lower():
                conflicts.append({
                    'type': 'llm_detected',
                    'description': result,
                    'evidence_count': len(evidence_list)
                })

            return conflicts

        except Exception as e:
            logger.error(f"Error in conflict detection: {e}")
            return []

    def chat_with_documents(self, question: str, relevant_chunks: List[Tuple[DocumentChunk, float]]) -> str:
        """Interactive chat with document context"""
        context = "\n\n".join([
            f"[From {chunk.doc_name}]\n{chunk.content}"
            for chunk, score in relevant_chunks[:5]
        ])

        prompt = f"""Based on the following contract documents, answer the question.

Documents:
{context}

Question: {question}

Provide a clear, accurate answer based only on the information in the documents. If the documents don't contain enough information, say so."""

        try:
            response = self.client.chat.completions.create(
                model=self.config.chat_deployment,
                messages=[
                    {"role": "system", "content": "You are a helpful assistant analyzing infrastructure contract documents. Answer questions accurately based on the provided context."},
                    {"role": "user", "content": prompt}
                ],
                temperature=0.3,
                max_tokens=1000
            )

            return response.choices[0].message.content

        except Exception as e:
            logger.error(f"Error in chat: {e}")
            return f"Error: {str(e)}"


class AzureContractValidator:
    """Azure-powered contract validation system"""

    def __init__(self, base_folder: str, azure_config: Optional[AzureConfig] = None):
        self.base_folder = Path(base_folder)
        self.documents_folder = self.base_folder / "Documents"
        self.reference_folder = self.base_folder / "Reference"
        self.validation_facts_file = self.base_folder / "Validation_Facts.docx"

        # Azure configuration
        self.azure_config = azure_config or AzureConfig()

        # Initialize components
        self.extractor = DocumentExtractor(chunk_size=300)
        self.parser = ValidationFactsParser()
        self.retriever = AzureEmbeddingRetriever(self.azure_config)
        self.llm_analyzer = AzureLLMAnalyzer(self.azure_config)

        # Storage
        self.all_chunks: List[DocumentChunk] = []
        self.validation_facts: List[ValidationFact] = []
        self.validation_results: List[ValidationResult] = []

    def initialize(self):
        """Initialize the validation system"""
        logger.info("Initializing Azure Contract Validation System...")

        logger.info("Loading validation facts...")
        self.validation_facts = self.parser.parse_validation_facts(
            str(self.validation_facts_file),
            start_bullet=2
        )
        logger.info(f"Loaded {len(self.validation_facts)} validation facts")

        logger.info("Extracting document chunks...")
        self._extract_all_documents()
        logger.info(f"Extracted {len(self.all_chunks)} chunks from documents")

        logger.info("Creating Azure OpenAI embeddings...")
        self.retriever.embed_chunks(self.all_chunks)
        logger.info("Embeddings created successfully")

    def _extract_all_documents(self):
        """Extract chunks from all documents"""
        doc_files = list(self.documents_folder.glob("*.docx"))
        ref_files = list(self.reference_folder.glob("*.docx"))

        all_files = doc_files + ref_files
        logger.info(f"Found {len(doc_files)} documents and {len(ref_files)} reference files")

        for file_path in all_files:
            if file_path.name.startswith('~$'):
                continue

            logger.info(f"Processing: {file_path.name}")
            chunks = self.extractor.extract_document_chunks(str(file_path))
            self.all_chunks.extend(chunks)

    def validate_fact(self, fact: ValidationFact, use_llm: bool = True, top_k: int = 15) -> ValidationResult:
        """Validate a single fact with optional LLM analysis"""
        logger.info(f"Validating fact: {fact.fact_id} - {fact.fact_text[:50]}...")

        # Retrieve evidence
        search_results = self.retriever.search(fact.fact_text, top_k=top_k)

        evidence = []
        for chunk, score in search_results:
            if score > 0.3:
                evidence.append({
                    'content': chunk.content,
                    'doc_name': chunk.doc_name,
                    'chunk_id': chunk.chunk_id,
                    'similarity_score': float(score)
                })

        # Detect conflicts using LLM
        conflicts = []
        if use_llm and len(evidence) > 1:
            conflicts = self.llm_analyzer.detect_conflicts_llm(evidence)

        # LLM analysis
        llm_analysis = None
        if use_llm and evidence:
            llm_analysis = self.llm_analyzer.analyze_evidence(fact, evidence)

        # Determine if requirements met
        has_evidence = len(evidence) > 0 and any(ev['similarity_score'] > 0.5 for ev in evidence)
        high_confidence = max([ev['similarity_score'] for ev in evidence]) > 0.5 if evidence else 0

        meets_requirement = has_evidence and high_confidence
        confidence_score = max([ev['similarity_score'] for ev in evidence]) if evidence else 0.0

        # Generate summary
        summary = self._generate_summary(fact, evidence, conflicts, meets_requirement, llm_analysis)

        result = ValidationResult(
            fact=fact,
            found_evidence=evidence,
            conflicts=conflicts,
            meets_requirement=meets_requirement,
            confidence_score=confidence_score,
            summary=summary,
            llm_analysis=llm_analysis
        )

        return result

    def _generate_summary(self, fact: ValidationFact, evidence: List[Dict],
                         conflicts: List[Dict], meets_requirement: bool,
                         llm_analysis: Optional[str]) -> str:
        """Generate summary of validation result"""
        summary_parts = []

        summary_parts.append(f"Domain: {fact.domain}")
        summary_parts.append(f"Objective: {fact.objective}")
        summary_parts.append(f"Fact: {fact.fact_text}")
        summary_parts.append("")

        if meets_requirement:
            summary_parts.append("✓ Requirement MET")
        else:
            summary_parts.append("✗ Requirement NOT MET")

        summary_parts.append(f"Evidence found: {len(evidence)} relevant passages")

        if evidence:
            summary_parts.append("\nTop evidence sources:")
            for i, ev in enumerate(evidence[:3], 1):
                summary_parts.append(f"  {i}. {ev['doc_name']} (similarity: {ev['similarity_score']:.2f})")

        if conflicts:
            summary_parts.append(f"\n⚠ {len(conflicts)} potential conflict(s) detected")

        if llm_analysis:
            summary_parts.append("\n--- Azure GPT Analysis ---")
            summary_parts.append(llm_analysis)

        return "\n".join(summary_parts)

    def validate_all_facts(self, use_llm: bool = True, fact_filter: Optional[str] = None) -> List[ValidationResult]:
        """
        Validate facts with optional filtering

        Args:
            use_llm: Whether to use LLM analysis
            fact_filter: Optional filter string. Can be:
                - Fact ID (e.g., "FACT_001")
                - Fact ID pattern (e.g., "FACT_00*" or "FACT_001,FACT_002,FACT_003")
                - Domain filter (e.g., "domain:Structural")
                - None to validate all facts
        """
        # Filter facts if needed
        if fact_filter:
            facts_to_validate = self._filter_facts(fact_filter)
        else:
            facts_to_validate = self.validation_facts

        logger.info(f"Starting validation of {len(facts_to_validate)} facts...")

        self.validation_results = []

        for i, fact in enumerate(facts_to_validate, 1):
            logger.info(f"Processing fact {i}/{len(facts_to_validate)}: {fact.fact_id}")
            result = self.validate_fact(fact, use_llm=use_llm)
            self.validation_results.append(result)

        logger.info("Validation complete!")
        return self.validation_results

    def _filter_facts(self, fact_filter: str) -> List[ValidationFact]:
        """Filter facts based on pattern"""
        # Check if it's a domain filter
        if fact_filter.startswith("domain:"):
            domain = fact_filter.split(":", 1)[1].strip()
            return [f for f in self.validation_facts if domain.lower() in f.domain.lower()]

        # Check if it's a comma-separated list
        if "," in fact_filter:
            fact_ids = [fid.strip() for fid in fact_filter.split(",")]
            return [f for f in self.validation_facts if f.fact_id in fact_ids]

        # Check if it's a wildcard pattern
        if "*" in fact_filter:
            import fnmatch
            pattern = fact_filter
            return [f for f in self.validation_facts if fnmatch.fnmatch(f.fact_id, pattern)]

        # Single fact ID
        return [f for f in self.validation_facts if f.fact_id == fact_filter]

    def chat(self, question: str) -> str:
        """Chat with the documents"""
        logger.info(f"Processing chat question: {question}")

        # Search for relevant chunks
        relevant_chunks = self.retriever.search(question, top_k=5)

        # Get LLM response
        response = self.llm_analyzer.chat_with_documents(question, relevant_chunks)

        return response

    def generate_summary_report(self) -> str:
        """Generate summary report"""
        if not self.validation_results:
            return "No validation results available."

        total = len(self.validation_results)
        met = sum(1 for r in self.validation_results if r.meets_requirement)
        not_met = total - met
        avg_confidence = np.mean([r.confidence_score for r in self.validation_results])
        total_conflicts = sum(len(r.conflicts) for r in self.validation_results)

        report = [
            "=" * 80,
            "AZURE-POWERED CONTRACT VALIDATION SUMMARY",
            "=" * 80,
            "",
            f"Total facts validated: {total}",
            f"Requirements met: {met} ({met/total*100:.1f}%)",
            f"Requirements not met: {not_met} ({not_met/total*100:.1f}%)",
            f"Average confidence score: {avg_confidence:.2f}",
            f"Total conflicts detected: {total_conflicts}",
            "",
            "=" * 80,
            "RESULTS BY DOMAIN",
            "=" * 80,
            ""
        ]

        by_domain = {}
        for result in self.validation_results:
            domain = result.fact.domain
            if domain not in by_domain:
                by_domain[domain] = []
            by_domain[domain].append(result)

        for domain, results in by_domain.items():
            domain_met = sum(1 for r in results if r.meets_requirement)
            domain_total = len(results)

            report.append(f"\n{domain}")
            report.append("-" * 80)
            report.append(f"  Facts: {domain_total}")
            report.append(f"  Met: {domain_met}/{domain_total}")
            report.append(f"  Success rate: {domain_met/domain_total*100:.1f}%")

            failed = [r for r in results if not r.meets_requirement]
            if failed:
                report.append(f"\n  Failed validations:")
                for r in failed:
                    report.append(f"    - {r.fact.fact_id}: {r.fact.fact_text[:60]}...")

        report.append("\n" + "=" * 80)
        return "\n".join(report)

    def export_results(self, output_path: str):
        """Export results to JSON with enhanced structure"""
        results_dict = {
            'metadata': {
                'base_folder': str(self.base_folder),
                'total_facts': len(self.validation_facts),
                'total_documents': len(set(chunk.doc_name for chunk in self.all_chunks)),
                'total_chunks': len(self.all_chunks),
                'azure_powered': True
            },
            'results': []
        }

        for result in self.validation_results:
            # Group evidence by source document, filtering out title-only content
            evidence_by_source = {}
            for ev in result.found_evidence:
                content = ev['content'].strip()

                # Skip if it's just a title/heading (short, ends with specific patterns, or all caps)
                words = content.split()
                is_title = (
                    len(words) <= 5 or  # Very short (likely a heading)
                    (len(words) <= 8 and not content.endswith('.')) or  # Short without period
                    content.isupper() or  # ALL CAPS heading
                    (len(content) < 50 and not any(c in content for c in [',', ';', ':']))  # Short without punctuation
                )

                if is_title:
                    continue  # Skip title-only content

                doc_name = ev['doc_name']
                if doc_name not in evidence_by_source:
                    evidence_by_source[doc_name] = []
                evidence_by_source[doc_name].append({
                    'quotation': ev['content'],
                    'similarity_score': round(ev['similarity_score'], 4),
                    'supports_fact': ev['similarity_score'] > 0.5  # Threshold for support
                })

            fact_result = {
                'fact_id': result.fact.fact_id,
                'domain': result.fact.domain,
                'validation_objective': result.fact.objective,
                'validation_fact': result.fact.fact_text,
                'requirement': result.fact.requirement or "See validation objective",
                'validation_result': {
                    'meets_requirement': result.meets_requirement,
                    'confidence_score': round(result.confidence_score, 4),
                    'total_evidence_count': len(result.found_evidence)
                },
                'evidence_by_source': {
                    doc_name: {
                        'document_title': doc_name,
                        'evidence_count': len(evidence_list),
                        'evidence_items': evidence_list
                    }
                    for doc_name, evidence_list in evidence_by_source.items()
                },
                'conflicts': result.conflicts,
                'llm_analysis': result.llm_analysis
            }

            results_dict['results'].append(fact_result)

        with open(output_path, 'w', encoding='utf-8') as f:
            json.dump(results_dict, f, indent=2, ensure_ascii=False)

        logger.info(f"Results exported to {output_path}")


def main():
    """Main entry point"""
    import argparse

    parser = argparse.ArgumentParser(
        description='Azure-Powered Contract Validation System',
        epilog="""
Examples:
  # List all available facts
  python contract_validator_azure.py 1_Structure_Design_Change --list-facts

  # Interactive fact selection mode
  python contract_validator_azure.py 1_Structure_Design_Change --interactive

  # Validate all facts
  python contract_validator_azure.py 1_Structure_Design_Change

  # Validate specific fact by ID
  python contract_validator_azure.py 1_Structure_Design_Change --facts FACT_001

  # Validate multiple facts
  python contract_validator_azure.py 1_Structure_Design_Change --facts "FACT_001,FACT_002,FACT_003"

  # Validate facts by pattern
  python contract_validator_azure.py 1_Structure_Design_Change --facts "FACT_00*"

  # Validate by domain
  python contract_validator_azure.py 1_Structure_Design_Change --facts "domain:Structural"

  # Custom fact validation
  python contract_validator_azure.py 1_Structure_Design_Change --custom-fact "Engineer must approve changes"

  # Chat with documents
  python contract_validator_azure.py 1_Structure_Design_Change --chat "What are the foundation requirements?"
        """,
        formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument('folder', type=str, help='Path to validation folder')
    parser.add_argument('--facts', type=str, help='Filter facts: single ID, comma-separated, wildcard (*), or domain:Name')
    parser.add_argument('--list-facts', action='store_true', help='List all available facts and exit')
    parser.add_argument('--interactive', action='store_true', help='Interactive mode to select specific facts')
    parser.add_argument('--custom-fact', type=str, help='Validate a custom fact')
    parser.add_argument('--chat', type=str, help='Chat with documents')
    parser.add_argument('--no-llm', action='store_true', help='Disable LLM analysis')
    parser.add_argument('--output', type=str, help='Output JSON file path (default: auto-generated based on validation scope)')

    args = parser.parse_args()

    # Initialize validator
    validator = AzureContractValidator(args.folder)
    validator.initialize()

    if args.list_facts:
        # List all facts
        print("\n" + "="*80)
        print("AVAILABLE VALIDATION FACTS")
        print("="*80)

        # Group by domain for better readability
        facts_by_domain = {}
        for fact in validator.validation_facts:
            if fact.domain not in facts_by_domain:
                facts_by_domain[fact.domain] = []
            facts_by_domain[fact.domain].append(fact)

        for domain, facts in facts_by_domain.items():
            print(f"\n{'='*80}")
            print(f"DOMAIN: {domain}")
            print(f"{'='*80}")
            for fact in facts:
                print(f"\n  {fact.fact_id}")
                print(f"    Objective: {fact.objective}")
                print(f"    Fact: {fact.fact_text}")
        print()
        return

    if args.interactive:
        # Interactive mode
        print("\n" + "="*80)
        print("INTERACTIVE FACT SELECTION")
        print("="*80)

        # Show available facts grouped by domain
        facts_by_domain = {}
        for fact in validator.validation_facts:
            if fact.domain not in facts_by_domain:
                facts_by_domain[fact.domain] = []
            facts_by_domain[fact.domain].append(fact)

        print("\nAvailable domains:")
        domains = list(facts_by_domain.keys())
        for i, domain in enumerate(domains, 1):
            fact_count = len(facts_by_domain[domain])
            print(f"  {i}. {domain} ({fact_count} facts)")

        print("\nSelection options:")
        print("  - Enter domain number to view facts in that domain")
        print("  - Enter 'all' to validate all facts")
        print("  - Enter fact IDs separated by commas (e.g., FACT_001,FACT_002)")
        print("  - Enter fact ID pattern with wildcard (e.g., FACT_00*)")
        print("  - Enter 'domain:Name' to validate all facts in a domain")

        selection = input("\nYour selection: ").strip()

        if selection.lower() == 'all':
            fact_filter = None
            print("\nValidating ALL facts...")
        elif selection.isdigit() and 1 <= int(selection) <= len(domains):
            # Show facts in selected domain
            selected_domain = domains[int(selection) - 1]
            print(f"\n{'='*80}")
            print(f"Facts in domain: {selected_domain}")
            print(f"{'='*80}")
            for fact in facts_by_domain[selected_domain]:
                print(f"\n  {fact.fact_id}")
                print(f"    {fact.fact_text}")

            # Ask for specific fact selection or all in domain
            sub_selection = input("\nEnter fact IDs (comma-separated) or 'all' for all facts in this domain: ").strip()
            if sub_selection.lower() == 'all':
                fact_filter = f"domain:{selected_domain}"
            else:
                fact_filter = sub_selection
        else:
            fact_filter = selection

        # Validate selected facts
        print(f"\nValidating with filter: {fact_filter or 'ALL FACTS'}")
        use_llm = input("Use GPT-4 analysis? (y/n, default=y): ").strip().lower() != 'n'

        validator.validate_all_facts(use_llm=use_llm, fact_filter=fact_filter)
        print(validator.generate_summary_report())

        # Auto-generate output filename
        import datetime
        timestamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")

        if fact_filter:
            filter_clean = fact_filter.replace(':', '-').replace('*', 'all').replace(',', '_')
            if len(filter_clean) > 30:
                filter_clean = filter_clean[:30]
            output_file = f"validation_results_{filter_clean}_{timestamp}.json"
        else:
            output_file = f"validation_results_all_facts_{timestamp}.json"

        validator.export_results(output_file)
        print(f"\nResults exported to: {output_file}")
        return

    if args.chat:
        # Chat mode
        response = validator.chat(args.chat)
        print("\n" + "="*80)
        print("CHAT RESPONSE")
        print("="*80)
        print(response)
        print()
    elif args.custom_fact:
        # Custom fact validation
        custom_fact = ValidationFact(
            domain="Custom",
            objective="User query",
            fact_id="CUSTOM_001",
            fact_text=args.custom_fact
        )
        result = validator.validate_fact(custom_fact, use_llm=not args.no_llm)
        print(result.summary)
    else:
        # Validate facts (all or filtered)
        validator.validate_all_facts(use_llm=not args.no_llm, fact_filter=args.facts)
        print(validator.generate_summary_report())

        # Auto-generate output filename if not specified
        if args.output:
            output_file = args.output
        else:
            # Generate descriptive filename based on validation scope
            import datetime
            timestamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")

            if args.facts:
                # Clean up the filter string for filename
                filter_clean = args.facts.replace(':', '-').replace('*', 'all').replace(',', '_')
                if len(filter_clean) > 30:
                    filter_clean = filter_clean[:30]
                output_file = f"validation_results_{filter_clean}_{timestamp}.json"
            else:
                # All facts
                output_file = f"validation_results_all_facts_{timestamp}.json"

        validator.export_results(output_file)
        print(f"\nResults exported to: {output_file}")


if __name__ == "__main__":
    main()
