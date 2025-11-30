"""
Phase 3: Instruction Execution System
Executes check instructions, verifies truth standards, detects red flags
"""

import json
import logging
from typing import List, Dict, Optional, Tuple
from dataclasses import dataclass, field, asdict
from openai import AzureOpenAI

# Import Phase 1 and Phase 2 components
from universal_parser import StructuredValidationFact, DomainRubric
from document_aware_retriever import DocumentAwareRetriever, DocumentChunk, RetrievalResult

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


@dataclass
class EvidenceQuotation:
    """Evidence quotation from a source document"""
    quotation: str
    source_document: str
    document_type: str  # "Documents" or "Reference"


@dataclass
class InstructionExecutionResult:
    """Result from executing a single check instruction"""
    instruction: str
    documents_checked: List[str]
    primary_sources_count: int
    reference_sources_count: int

    # LLM analysis
    consistency: str  # "consistent", "inconsistent", "partially_consistent", "insufficient_evidence"
    findings: str
    evidence_quotations: List[Dict] = field(default_factory=list)  # List of {quotation, source_document, document_type}

    # Metadata
    execution_success: bool = True
    error_message: Optional[str] = None


@dataclass
class TruthStandardResult:
    """Result from verifying truth standard"""
    truth_standard: str
    standard_met: bool
    confidence: str  # "high", "medium", "low"

    # Detailed analysis
    criteria_analysis: str
    supporting_evidence: List[str] = field(default_factory=list)
    gaps_identified: List[str] = field(default_factory=list)


@dataclass
class RedFlagResult:
    """Result from red flag detection"""
    red_flag_criteria: List[str]
    flags_detected: List[str] = field(default_factory=list)
    overall_status: str = "CLEAR"  # "CLEAR", "WARNING", "ALERT"

    # Details for each detected flag
    flag_details: List[Dict] = field(default_factory=list)


@dataclass
class FactValidationResult:
    """Complete validation result for one fact"""
    fact_id: str
    domain: str
    fact_title: str
    validation_objective: str

    # Instruction execution results
    instruction_results: List[InstructionExecutionResult] = field(default_factory=list)

    # Truth standard verification
    truth_standard_result: Optional[TruthStandardResult] = None

    # Red flag detection
    red_flag_result: Optional[RedFlagResult] = None

    # Overall assessment
    overall_status: str = "PENDING"  # "PASS", "FAIL", "PARTIAL", "INSUFFICIENT_EVIDENCE"
    summary: str = ""


class InstructionExecutor:
    """
    Executes validation instructions using GPT-4 with retrieved evidence
    """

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
        self.chat_deployment = config['chat_deployment']

        # Initialize retriever
        self.retriever = DocumentAwareRetriever(azure_config_path)

    def validate_fact(self, fact: StructuredValidationFact) -> FactValidationResult:
        """
        Complete validation of a single fact

        Args:
            fact: Structured validation fact from Phase 1 parser

        Returns:
            FactValidationResult with all checks completed
        """
        logger.info(f"Validating {fact.fact_id}: {fact.fact_title}")

        result = FactValidationResult(
            fact_id=fact.fact_id,
            domain=fact.domain,
            fact_title=fact.fact_title,
            validation_objective=fact.validation_objective
        )

        # Execute all check instructions
        for instruction in fact.check_instructions:
            exec_result = self.execute_instruction(instruction)
            result.instruction_results.append(exec_result)

        # Verify truth standard if provided
        if fact.truth_standard:
            truth_result = self.verify_truth_standard(
                truth_standard=fact.truth_standard,
                instruction_results=result.instruction_results
            )
            result.truth_standard_result = truth_result

        # Detect red flags if provided
        if fact.red_flags:
            red_flag_result = self.detect_red_flags(
                red_flag_criteria=fact.red_flags,
                instruction_results=result.instruction_results
            )
            result.red_flag_result = red_flag_result

        # Determine overall status
        result.overall_status = self._determine_overall_status(result)
        result.summary = self._generate_summary(result)

        logger.info(f"{fact.fact_id} validation complete: {result.overall_status}")

        return result

    def execute_instruction(self, check_instruction: str) -> InstructionExecutionResult:
        """
        Execute a single check instruction

        Args:
            check_instruction: Instruction like "Check GC reports against SER narrative"

        Returns:
            InstructionExecutionResult with findings
        """
        logger.info(f"Executing instruction: {check_instruction[:60]}...")

        try:
            # Extract document hints
            hints = self.retriever.extract_document_hints_from_instruction(check_instruction)

            # Retrieve relevant documents
            retrieval_result = self.retriever.retrieve_for_instruction(
                check_instruction=check_instruction,
                top_k_primary=5,
                top_k_reference=3,
                document_type_hints=hints
            )

            # Use GPT-4 to follow the instruction
            findings, consistency = self._execute_with_llm(
                instruction=check_instruction,
                retrieval_result=retrieval_result
            )

            # Extract evidence quotations with source documents
            evidence_quotations = [
                {
                    "quotation": chunk.content,
                    "source_document": chunk.document_name,
                    "document_type": chunk.document_type
                }
                for chunk in retrieval_result.chunks
            ]

            return InstructionExecutionResult(
                instruction=check_instruction,
                documents_checked=retrieval_result.primary_sources + retrieval_result.reference_sources,
                primary_sources_count=len(retrieval_result.primary_sources),
                reference_sources_count=len(retrieval_result.reference_sources),
                consistency=consistency,
                findings=findings,
                evidence_quotations=evidence_quotations,
                execution_success=True
            )

        except Exception as e:
            logger.error(f"Error executing instruction: {e}")
            return InstructionExecutionResult(
                instruction=check_instruction,
                documents_checked=[],
                primary_sources_count=0,
                reference_sources_count=0,
                consistency="insufficient_evidence",
                findings="",
                execution_success=False,
                error_message=str(e)
            )

    def _execute_with_llm(self, instruction: str,
                          retrieval_result: RetrievalResult) -> Tuple[str, str]:
        """
        Use GPT-4 to execute the instruction with retrieved evidence

        Returns:
            findings: What was found
            consistency: "consistent", "inconsistent", "partially_consistent", "insufficient_evidence"
        """
        # Build context from retrieved chunks
        context = self._build_context(retrieval_result)

        # Create prompt for GPT-4
        prompt = f"""You are a contract validation expert. Follow the checking instruction below using the provided evidence.

INSTRUCTION TO FOLLOW:
{instruction}

EVIDENCE FROM DOCUMENTS:
{context}

Please analyze the evidence and respond in this JSON format:
{{
    "findings": "Detailed description of what you found when following the instruction",
    "consistency": "consistent|inconsistent|partially_consistent|insufficient_evidence",
    "key_points": [
        "Key point 1",
        "Key point 2"
    ]
}}

Be specific and reference the documents by name when possible."""

        # Call GPT-4
        response = self.client.chat.completions.create(
            model=self.chat_deployment,
            messages=[
                {"role": "system", "content": "You are a thorough contract validation expert who follows instructions precisely and provides evidence-based analysis."},
                {"role": "user", "content": prompt}
            ],
            temperature=0.2,
            response_format={"type": "json_object"}
        )

        # Parse response
        result = json.loads(response.choices[0].message.content)

        findings = result.get('findings', '')
        consistency = result.get('consistency', 'insufficient_evidence')

        return findings, consistency

    def verify_truth_standard(self, truth_standard: str,
                              instruction_results: List[InstructionExecutionResult]) -> TruthStandardResult:
        """
        Verify if truth standard is met based on instruction execution results

        Args:
            truth_standard: The acceptance criteria (e.g., "All sources should agree on location, depth, criticality")
            instruction_results: Results from check instructions

        Returns:
            TruthStandardResult with verification outcome
        """
        logger.info(f"Verifying truth standard: {truth_standard[:60]}...")

        # Aggregate findings from all instructions
        all_findings = "\n\n".join([
            f"Instruction: {r.instruction}\nFindings: {r.findings}\nConsistency: {r.consistency}"
            for r in instruction_results if r.execution_success
        ])

        # Create prompt for GPT-4
        prompt = f"""You are a contract validation expert. Verify if the truth standard is met based on the findings.

TRUTH STANDARD (acceptance criteria):
{truth_standard}

FINDINGS FROM CHECKING INSTRUCTIONS:
{all_findings}

Analyze if the truth standard is met and respond in this JSON format:
{{
    "standard_met": true|false,
    "confidence": "high|medium|low",
    "criteria_analysis": "Detailed analysis of how well the evidence meets the truth standard",
    "supporting_evidence": [
        "Evidence point 1 that supports meeting the standard",
        "Evidence point 2"
    ],
    "gaps_identified": [
        "Gap or inconsistency 1 (if any)",
        "Gap or inconsistency 2 (if any)"
    ]
}}

Be rigorous in your assessment."""

        # Call GPT-4
        response = self.client.chat.completions.create(
            model=self.chat_deployment,
            messages=[
                {"role": "system", "content": "You are a rigorous contract validator who applies truth standards objectively."},
                {"role": "user", "content": prompt}
            ],
            temperature=0.2,
            response_format={"type": "json_object"}
        )

        # Parse response
        result = json.loads(response.choices[0].message.content)

        return TruthStandardResult(
            truth_standard=truth_standard,
            standard_met=result.get('standard_met', False),
            confidence=result.get('confidence', 'low'),
            criteria_analysis=result.get('criteria_analysis', ''),
            supporting_evidence=result.get('supporting_evidence', []),
            gaps_identified=result.get('gaps_identified', [])
        )

    def detect_red_flags(self, red_flag_criteria: List[str],
                        instruction_results: List[InstructionExecutionResult]) -> RedFlagResult:
        """
        Detect red flags based on instruction execution results

        Args:
            red_flag_criteria: List of red flag conditions to check
            instruction_results: Results from check instructions

        Returns:
            RedFlagResult with any detected flags
        """
        logger.info(f"Checking for {len(red_flag_criteria)} red flags...")

        # Aggregate findings
        all_findings = "\n\n".join([
            f"Instruction: {r.instruction}\nFindings: {r.findings}"
            for r in instruction_results if r.execution_success
        ])

        # Create prompt for GPT-4
        prompt = f"""You are a contract validation expert. Check if any red flags are present in the findings.

RED FLAG CRITERIA (warning conditions to detect):
{chr(10).join([f"- {flag}" for flag in red_flag_criteria])}

FINDINGS FROM DOCUMENT CHECKS:
{all_findings}

Analyze if any red flags are detected and respond in this JSON format:
{{
    "flags_detected": [
        "Red flag 1 that was detected (if any)",
        "Red flag 2 that was detected (if any)"
    ],
    "overall_status": "CLEAR|WARNING|ALERT",
    "flag_details": [
        {{
            "flag": "Description of the red flag",
            "evidence": "Evidence that triggered this flag",
            "severity": "low|medium|high"
        }}
    ]
}}

Be thorough but only flag genuine concerns."""

        # Call GPT-4
        response = self.client.chat.completions.create(
            model=self.chat_deployment,
            messages=[
                {"role": "system", "content": "You are a vigilant contract validator who detects potential issues objectively."},
                {"role": "user", "content": prompt}
            ],
            temperature=0.2,
            response_format={"type": "json_object"}
        )

        # Parse response
        result = json.loads(response.choices[0].message.content)

        return RedFlagResult(
            red_flag_criteria=red_flag_criteria,
            flags_detected=result.get('flags_detected', []),
            overall_status=result.get('overall_status', 'CLEAR'),
            flag_details=result.get('flag_details', [])
        )

    def _build_context(self, retrieval_result: RetrievalResult) -> str:
        """Build context string from retrieved chunks"""
        context_parts = []

        # Add primary sources first
        primary_chunks = [c for c in retrieval_result.chunks if c.document_type == "Documents"]
        if primary_chunks:
            context_parts.append("=== PRIMARY EVIDENCE (Documents/) ===\n")
            for chunk in primary_chunks:
                context_parts.append(f"[{chunk.document_name}]\n{chunk.content}\n")

        # Add reference sources
        reference_chunks = [c for c in retrieval_result.chunks if c.document_type == "Reference"]
        if reference_chunks:
            context_parts.append("\n=== REFERENCE MATERIALS (Reference/) ===\n")
            for chunk in reference_chunks:
                context_parts.append(f"[{chunk.document_name}]\n{chunk.content}\n")

        return "\n".join(context_parts)

    def _determine_overall_status(self, result: FactValidationResult) -> str:
        """Determine overall validation status"""
        # Check if any instructions failed
        if any(not r.execution_success for r in result.instruction_results):
            return "INSUFFICIENT_EVIDENCE"

        # Check red flags first
        if result.red_flag_result and result.red_flag_result.overall_status == "ALERT":
            return "FAIL"

        # Check truth standard
        if result.truth_standard_result:
            if not result.truth_standard_result.standard_met:
                return "FAIL"
            if result.truth_standard_result.confidence == "low":
                return "PARTIAL"

        # Check instruction consistency
        inconsistent_count = sum(
            1 for r in result.instruction_results
            if r.consistency == "inconsistent"
        )

        if inconsistent_count > 0:
            return "FAIL"

        partial_count = sum(
            1 for r in result.instruction_results
            if r.consistency == "partially_consistent"
        )

        if partial_count > 0:
            return "PARTIAL"

        # Check for warnings
        if result.red_flag_result and result.red_flag_result.overall_status == "WARNING":
            return "PARTIAL"

        return "PASS"

    def _generate_summary(self, result: FactValidationResult) -> str:
        """Generate human-readable summary"""
        parts = []

        # Instruction results
        consistent = sum(1 for r in result.instruction_results if r.consistency == "consistent")
        total = len(result.instruction_results)
        parts.append(f"{consistent}/{total} checks passed")

        # Truth standard
        if result.truth_standard_result:
            if result.truth_standard_result.standard_met:
                parts.append(f"truth standard met ({result.truth_standard_result.confidence} confidence)")
            else:
                parts.append("truth standard NOT met")

        # Red flags
        if result.red_flag_result:
            flag_count = len(result.red_flag_result.flags_detected)
            if flag_count > 0:
                parts.append(f"{flag_count} red flag(s) detected")
            else:
                parts.append("no red flags")

        return "; ".join(parts)


# Test function
def test_executor(project_folder: str):
    """Test the instruction executor"""
    from universal_parser import UniversalFactParser

    print("\n" + "="*80)
    print("TESTING INSTRUCTION EXECUTOR")
    print("="*80)

    # Initialize components
    parser = UniversalFactParser()
    executor = InstructionExecutor()

    # Parse validation facts
    facts_path = f"{project_folder}/Validation_Facts.docx"
    print(f"\nParsing facts from: {facts_path}")
    facts, rubrics = parser.parse_validation_facts(facts_path)

    # Index documents
    print(f"\nIndexing documents from: {project_folder}")
    executor.retriever.index_project_folder(project_folder)

    # Test with first fact
    if facts:
        fact = facts[0]
        print(f"\n" + "-"*80)
        print(f"VALIDATING: {fact.fact_id} - {fact.fact_title}")
        print("-"*80)

        # Execute validation
        result = executor.validate_fact(fact)

        # Display results
        print(f"\nOverall Status: {result.overall_status}")
        print(f"Summary: {result.summary}")

        print(f"\nInstruction Results ({len(result.instruction_results)}):")
        for i, instr_result in enumerate(result.instruction_results, 1):
            print(f"\n  {i}. {instr_result.instruction}")
            print(f"     Consistency: {instr_result.consistency}")
            print(f"     Documents: {instr_result.primary_sources_count} primary, {instr_result.reference_sources_count} reference")
            print(f"     Findings: {instr_result.findings[:150]}...")
            print(f"     Evidence Quotations: {len(instr_result.evidence_quotations)}")
            for j, ev in enumerate(instr_result.evidence_quotations[:2], 1):
                print(f"       {j}. [{ev['source_document']} ({ev['document_type']})]")
                print(f"          \"{ev['quotation'][:100]}...\"")


        if result.truth_standard_result:
            print(f"\nTruth Standard:")
            print(f"  Met: {result.truth_standard_result.standard_met}")
            print(f"  Confidence: {result.truth_standard_result.confidence}")
            print(f"  Analysis: {result.truth_standard_result.criteria_analysis[:200]}...")

        if result.red_flag_result:
            print(f"\nRed Flags:")
            print(f"  Status: {result.red_flag_result.overall_status}")
            print(f"  Detected: {len(result.red_flag_result.flags_detected)}")
            for flag in result.red_flag_result.flags_detected:
                print(f"    - {flag}")

        # Save result to JSON
        output_file = f"phase3_test_result_{fact.fact_id}.json"
        with open(output_file, 'w') as f:
            json.dump(asdict(result), f, indent=2)
        print(f"\nFull result saved to: {output_file}")

        return executor, result
    else:
        print("No facts found!")
        return executor, None


if __name__ == "__main__":
    import sys

    project_folder = "1_Structure_Design_Change"

    if len(sys.argv) > 1:
        project_folder = sys.argv[1]

    print(f"Testing instruction executor with: {project_folder}")
    executor, result = test_executor(project_folder)
