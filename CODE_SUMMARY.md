# Code Summary & Implementation Guide

**Complete technical guide to the Azure Contract Validation System**

---

## System Overview

The validation system consists of **4 Python files** that work together in a pipeline:

```
universal_parser.py → document_aware_retriever.py → instruction_executor.py → rubric_assessor.py
```

Each file represents one phase of the validation pipeline.

---

## File 1: universal_parser.py (421 lines)

### Purpose
Parses domain-agnostic validation requirements from Validation_Facts.docx files.

### What It Does
- Extracts domains, validation objectives, facts, check instructions
- Extracts truth standards (acceptance criteria)
- Extracts red flags (warning conditions)
- Extracts domain rubrics (GREEN/YELLOW/RED criteria)

### Key Classes

```python
@dataclass
class StructuredValidationFact:
    fact_id: str                          # e.g., "A1"
    domain: str                            # e.g., "Domain A"
    domain_title: str                      # e.g., "2. Domain A – Problem Trigger"
    validation_objective: str              # What to confirm
    fact_title: str                        # Fact description
    check_instructions: List[str]          # What to check
    truth_standard: Optional[str]          # Acceptance criteria
    red_flags: List[str]                   # Warning conditions

@dataclass
class DomainRubric:
    domain: str                            # e.g., "Domain A"
    domain_title: str
    green_criteria: Optional[str]          # GREEN rating criteria
    yellow_criteria: Optional[str]         # YELLOW rating criteria
    red_criteria: Optional[str]            # RED rating criteria
```

### Key Function

```python
class UniversalFactParser:
    def parse_validation_facts(docx_path: str) -> (List[StructuredValidationFact], Dict[str, DomainRubric]):
        """
        Parses Validation_Facts.docx

        Returns:
            facts: List of 20 StructuredValidationFacts
            rubrics: Dict of 7 DomainRubrics
        """
```

### How It Works
1. Opens Validation_Facts.docx
2. Uses regex patterns to identify:
   - Domain headers: `^\d+\.\s*Domain\s+([A-Z])\s*[–-]\s*(.+)$`
   - Facts: `^FACT\s+([A-Z]\d+)\s*[–:-]\s*(.+)$`
   - Truth standards: `Truth standard:\s*(.+)$`
   - Red flags: `Red flag:\s*(.+)$`
   - Rubrics: `Rubric for (.+):` with Green/Yellow/Red
3. Returns structured data

### Usage Example

```python
from universal_parser import UniversalFactParser

parser = UniversalFactParser()
facts, rubrics = parser.parse_validation_facts('1_Structure_Design_Change/Validation_Facts.docx')

print(f"Parsed {len(facts)} facts")  # 20
print(f"Parsed {len(rubrics)} rubrics")  # 7

# Access fact data
for fact in facts:
    print(f"{fact.fact_id}: {fact.fact_title}")
    print(f"  Instructions: {fact.check_instructions}")
    print(f"  Truth standard: {fact.truth_standard}")
    print(f"  Red flags: {fact.red_flags}")
```

---

## File 2: document_aware_retriever.py (395 lines)

### Purpose
Indexes and retrieves documents with separation between Documents/ (primary evidence) and Reference/ (supporting materials).

### What It Does
- Creates separate ChromaDB collections for Documents/ and Reference/
- Generates embeddings using Azure OpenAI
- Provides fuzzy document type matching
- Priority-based retrieval (Documents first)

### Key Classes

```python
@dataclass
class DocumentChunk:
    content: str                           # Text content
    document_path: str                     # Full file path
    document_name: str                     # File name
    document_type: str                     # "Documents" or "Reference"
    chunk_index: int                       # Sequential index
    metadata: Dict                         # Additional metadata

@dataclass
class RetrievalResult:
    chunks: List[DocumentChunk]            # Retrieved chunks
    primary_sources: List[str]             # Documents from Documents/
    reference_sources: List[str]           # Documents from Reference/
    total_chunks: int                      # Total count
```

### Key Functions

```python
class DocumentAwareRetriever:
    def __init__(azure_config_path: str):
        """Initialize with Azure OpenAI"""

    def index_project_folder(project_folder: str, chunk_size: int = 300, overlap: int = 100):
        """
        Index all .docx files in Documents/ and Reference/

        Args:
            project_folder: e.g., "1_Structure_Design_Change"
            chunk_size: Words per chunk (default 300)
            overlap: Overlap words (default 100)
        """

    def retrieve_for_instruction(check_instruction: str,
                                 top_k_primary: int = 5,
                                 top_k_reference: int = 3) -> RetrievalResult:
        """
        Retrieve documents for a check instruction

        Args:
            check_instruction: e.g., "Check GC reports against SER narrative"
            top_k_primary: Chunks from Documents/
            top_k_reference: Chunks from Reference/

        Returns:
            RetrievalResult with chunks and source lists
        """
```

### How It Works
1. Indexes Documents/ into `documents_collection` (ChromaDB)
2. Indexes Reference/ into `reference_collection` (ChromaDB)
3. Filters out title-only paragraphs (≤5 words, ALL CAPS, etc.)
4. Creates overlapping chunks (300 words with 100-word overlap)
5. Generates Azure OpenAI embeddings for each chunk
6. On retrieval: queries both collections, returns Documents first

### Usage Example

```python
from document_aware_retriever import DocumentAwareRetriever

retriever = DocumentAwareRetriever(azure_config_path="azure_config.json")

# Index project folder
retriever.index_project_folder("1_Structure_Design_Change")
# → 13 primary chunks, 9 reference chunks

# Retrieve for instruction
result = retriever.retrieve_for_instruction(
    "Check GC field reports against SER narrative",
    top_k_primary=5,
    top_k_reference=3
)

print(f"Retrieved {result.total_chunks} chunks")
print(f"Primary sources: {result.primary_sources}")
print(f"Reference sources: {result.reference_sources}")

for chunk in result.chunks:
    print(f"[{chunk.document_name} ({chunk.document_type})]")
    print(f"  {chunk.content[:100]}...")
```

---

## File 3: instruction_executor.py (586 lines)

### Purpose
Executes check instructions using GPT-4 with retrieved evidence, verifies truth standards, and detects red flags.

### What It Does
- Follows check instructions using GPT-4
- Retrieves targeted evidence from Phase 2
- Verifies if truth standards are met
- Detects red flags with severity levels
- Returns structured validation results

### Key Classes

```python
@dataclass
class InstructionExecutionResult:
    instruction: str                       # Check instruction
    documents_checked: List[str]           # Document names
    primary_sources_count: int
    reference_sources_count: int
    consistency: str                       # "consistent", "inconsistent", "partially_consistent", "insufficient_evidence"
    findings: str                          # GPT-4 findings
    evidence_quotations: List[Dict]        # [{quotation, source_document, document_type}]
    execution_success: bool
    error_message: Optional[str]

@dataclass
class TruthStandardResult:
    truth_standard: str                    # Acceptance criteria
    standard_met: bool                     # Met or not
    confidence: str                        # "high", "medium", "low"
    criteria_analysis: str                 # Detailed analysis
    supporting_evidence: List[str]
    gaps_identified: List[str]

@dataclass
class RedFlagResult:
    red_flag_criteria: List[str]           # Warning conditions to check
    flags_detected: List[str]              # Detected flags
    overall_status: str                    # "CLEAR", "WARNING", "ALERT"
    flag_details: List[Dict]               # Details for each flag

@dataclass
class FactValidationResult:
    fact_id: str
    domain: str
    fact_title: str
    validation_objective: str
    instruction_results: List[InstructionExecutionResult]
    truth_standard_result: Optional[TruthStandardResult]
    red_flag_result: Optional[RedFlagResult]
    overall_status: str                    # "PASS", "FAIL", "PARTIAL", "INSUFFICIENT_EVIDENCE"
    summary: str
```

### Key Functions

```python
class InstructionExecutor:
    def __init__(azure_config_path: str):
        """Initialize with Azure OpenAI and retriever"""

    def validate_fact(fact: StructuredValidationFact) -> FactValidationResult:
        """
        Complete validation of a single fact

        Args:
            fact: From Phase 1 parser

        Returns:
            FactValidationResult with all checks completed
        """

    def execute_instruction(check_instruction: str) -> InstructionExecutionResult:
        """
        Execute a single check instruction

        Uses GPT-4 to follow instruction with retrieved evidence
        """

    def verify_truth_standard(truth_standard: str,
                              instruction_results: List[InstructionExecutionResult]) -> TruthStandardResult:
        """
        Verify if truth standard is met

        Uses GPT-4 to check if acceptance criteria are satisfied
        """

    def detect_red_flags(red_flag_criteria: List[str],
                        instruction_results: List[InstructionExecutionResult]) -> RedFlagResult:
        """
        Detect red flags based on findings

        Uses GPT-4 to check for warning conditions
        """
```

### How It Works
1. For each fact, executes all check instructions
2. For each instruction:
   - Retrieves evidence using Phase 2 retriever
   - Calls GPT-4 with instruction + evidence
   - Returns findings + consistency
   - Includes full evidence quotations with source document names
3. Verifies truth standard using GPT-4
4. Detects red flags using GPT-4
5. Determines overall status (PASS/FAIL/PARTIAL/INSUFFICIENT_EVIDENCE)

### Usage Example

```python
from instruction_executor import InstructionExecutor
from universal_parser import UniversalFactParser

# Initialize
parser = UniversalFactParser()
executor = InstructionExecutor(azure_config_path="azure_config.json")

# Parse facts
facts, rubrics = parser.parse_validation_facts('1_Structure_Design_Change/Validation_Facts.docx')

# Index documents
executor.retriever.index_project_folder('1_Structure_Design_Change')

# Validate a fact
fact = facts[0]  # FACT A1
result = executor.validate_fact(fact)

print(f"Status: {result.overall_status}")  # PASS/FAIL/PARTIAL
print(f"Summary: {result.summary}")

# Access instruction results
for instr_result in result.instruction_results:
    print(f"\nInstruction: {instr_result.instruction}")
    print(f"Consistency: {instr_result.consistency}")
    print(f"Findings: {instr_result.findings}")

    # NEW: Access evidence quotations with source documents
    for ev in instr_result.evidence_quotations:
        print(f"  [{ev['source_document']} ({ev['document_type']})]")
        print(f"    {ev['quotation']}")

# Access truth standard result
if result.truth_standard_result:
    print(f"\nTruth Standard Met: {result.truth_standard_result.standard_met}")
    print(f"Confidence: {result.truth_standard_result.confidence}")

# Access red flag result
if result.red_flag_result:
    print(f"\nRed Flag Status: {result.red_flag_result.overall_status}")
    print(f"Flags Detected: {result.red_flag_result.flags_detected}")
```

---

## File 4: rubric_assessor.py (444 lines)

### Purpose
Aggregates fact-level results by domain and applies GREEN/YELLOW/RED rubric criteria to generate comprehensive validation reports.

### What It Does
- Aggregates facts by domain
- Applies domain rubrics using GPT-4
- Generates GREEN/YELLOW/RED ratings
- Creates executive summary with overall recommendation
- Exports complete validation reports

### Key Classes

```python
@dataclass
class DomainAssessment:
    domain: str
    domain_title: str
    rubric_rating: str                     # "GREEN", "YELLOW", "RED"
    rating_rationale: str                  # Why this rating
    total_facts: int
    facts_passed: int
    facts_failed: int
    facts_partial: int
    facts_insufficient: int
    strengths: List[str]                   # What's working well
    concerns: List[str]                    # Issues identified
    recommendations: List[str]             # Actionable next steps
    fact_ids: List[str]                    # Fact IDs in this domain
    fact_statuses: Dict[str, str]          # {fact_id: status}

@dataclass
class ProjectValidationReport:
    project_name: str
    validation_date: str
    total_domains: int
    domains_green: int
    domains_yellow: int
    domains_red: int
    total_facts_validated: int
    facts_passed: int
    facts_failed: int
    facts_partial: int
    facts_insufficient: int
    domain_assessments: Dict[str, DomainAssessment]
    fact_results: List[FactValidationResult]
    executive_summary: str
    overall_recommendation: str            # "APPROVE", "APPROVE_WITH_CONDITIONS", "REJECT"
```

### Key Functions

```python
class RubricAssessor:
    def __init__(azure_config_path: str):
        """Initialize with all phases integrated"""

    def validate_project_folder(project_folder: str) -> ProjectValidationReport:
        """
        Complete validation of a project folder

        Args:
            project_folder: e.g., "1_Structure_Design_Change"

        Returns:
            ProjectValidationReport with complete results
        """

    def assess_domain(domain: str,
                     facts: List[StructuredValidationFact],
                     fact_results: List[FactValidationResult],
                     rubric: Optional[DomainRubric]) -> DomainAssessment:
        """
        Assess a domain using rubric criteria

        Uses GPT-4 to apply GREEN/YELLOW/RED criteria
        """

    def export_report(report: ProjectValidationReport, output_file: str):
        """Export report to JSON file"""
```

### How It Works
1. **Parses** validation facts (Phase 1)
2. **Indexes** documents (Phase 2)
3. **Validates** all facts (Phase 3)
4. **Aggregates** by domain
5. **Applies** domain rubrics using GPT-4
6. **Generates** executive summary using GPT-4
7. **Exports** complete report to JSON

### Usage Example

```python
from rubric_assessor import RubricAssessor

# Initialize (integrates all 4 phases)
assessor = RubricAssessor(azure_config_path="azure_config.json")

# Validate complete project folder
report = assessor.validate_project_folder("1_Structure_Design_Change")

# Access summary
print(f"Project: {report.project_name}")
print(f"Domains: {report.domains_green} GREEN, {report.domains_yellow} YELLOW, {report.domains_red} RED")
print(f"Facts: {report.facts_passed}/{report.total_facts_validated} passed")

# Access domain assessments
for domain, assessment in report.domain_assessments.items():
    print(f"\n{assessment.domain_title}")
    print(f"  Rating: {assessment.rubric_rating}")
    print(f"  Rationale: {assessment.rating_rationale}")
    print(f"  Strengths: {assessment.strengths}")
    print(f"  Concerns: {assessment.concerns}")
    print(f"  Recommendations: {assessment.recommendations}")

# Access individual fact results (with evidence quotations!)
for fact_result in report.fact_results:
    print(f"\n{fact_result.fact_id}: {fact_result.overall_status}")
    for instr_result in fact_result.instruction_results:
        for ev in instr_result.evidence_quotations:
            print(f"  Evidence from {ev['source_document']}: {ev['quotation'][:100]}...")

# Access executive summary
print(f"\nExecutive Summary: {report.executive_summary}")
print(f"Recommendation: {report.overall_recommendation}")

# Export
assessor.export_report(report, "validation_report.json")
```

---

## Complete Implementation Steps

### Step 1: Prepare Environment

```bash
# Navigate to folder
cd "/Users/shuojiafu/Desktop/Validation Agent"

# Activate virtual environment
source venv/bin/activate

# Install dependencies
pip install -r requirements.txt
```

### Step 2: Configure Azure

Edit `azure_config.json`:

```json
{
  "endpoint": "https://your-instance.openai.azure.com/",
  "api_key": "your-api-key",
  "api_version": "2024-02-15-preview",
  "embedding_deployment": "text-embedding-ada-002",
  "chat_deployment": "gpt-4.1"
}
```

### Step 3: Prepare Project Folder

Ensure your project folder has:
```
project_folder/
├── Validation_Facts.docx
├── Documents/
│   └── *.docx files
└── Reference/
    └── *.docx files
```

### Step 4: Run Validation

```bash
# Complete validation
python rubric_assessor.py project_folder

# Output: validation_report_project_folder_[timestamp].json
```

### Step 5: Review Results

```bash
# View report (use jq if available, or Python)
python3 -c "
import json
data = json.load(open('validation_report_*.json'))
print(f\"Domains: {data['domains_green']} GREEN, {data['domains_yellow']} YELLOW, {data['domains_red']} RED\")
print(f\"Recommendation: {data['overall_recommendation']}\")
"
```

---

## Data Flow Diagram

```
┌────────────────────────────────────────────────────────────────┐
│ INPUT: Project Folder                                          │
│   - Validation_Facts.docx                                      │
│   - Documents/*.docx                                           │
│   - Reference/*.docx                                           │
└────────────────────────────────────────────────────────────────┘
                            ↓
┌────────────────────────────────────────────────────────────────┐
│ PHASE 1: universal_parser.py                                   │
│   parse_validation_facts(docx_path)                            │
│   → facts: List[StructuredValidationFact] (20)                 │
│   → rubrics: Dict[str, DomainRubric] (7)                       │
└────────────────────────────────────────────────────────────────┘
                            ↓
┌────────────────────────────────────────────────────────────────┐
│ PHASE 2: document_aware_retriever.py                           │
│   index_project_folder(project_folder)                         │
│   → documents_collection (13 chunks)                           │
│   → reference_collection (9 chunks)                            │
└────────────────────────────────────────────────────────────────┘
                            ↓
┌────────────────────────────────────────────────────────────────┐
│ PHASE 3: instruction_executor.py                               │
│   For each fact:                                               │
│     validate_fact(fact)                                        │
│     → execute_instruction() (GPT-4)                            │
│     → verify_truth_standard() (GPT-4)                          │
│     → detect_red_flags() (GPT-4)                               │
│     → evidence_quotations with source documents (NEW!)         │
│   → fact_results: List[FactValidationResult] (20)              │
└────────────────────────────────────────────────────────────────┘
                            ↓
┌────────────────────────────────────────────────────────────────┐
│ PHASE 4: rubric_assessor.py                                    │
│   validate_project_folder(project_folder)                      │
│   → Group facts by domain                                      │
│   → assess_domain() for each (GPT-4)                           │
│   → Generate executive summary (GPT-4)                         │
│   → ProjectValidationReport                                    │
└────────────────────────────────────────────────────────────────┘
                            ↓
┌────────────────────────────────────────────────────────────────┐
│ OUTPUT: validation_report_[project]_[timestamp].json           │
│   - 7 domain assessments (GREEN/YELLOW/RED)                    │
│   - 20 fact results (PASS/FAIL/PARTIAL)                        │
│   - Evidence quotations with source documents                  │
│   - Executive summary                                          │
│   - Overall recommendation                                     │
└────────────────────────────────────────────────────────────────┘
```

---

## Dependencies

From `requirements.txt`:

```
openai>=1.0.0              # Azure OpenAI client
python-docx                # .docx file reading
chromadb                   # Vector database
dataclasses (Python 3.7+)  # Data structures
```

---

## Key Modifications Made (Latest Update)

### Added Evidence Quotations with Source Documents

**Before:**
```json
{
  "evidence_snippets": [
    "This Statement defines required special inspections..."
  ]
}
```

**After:**
```json
{
  "evidence_quotations": [
    {
      "quotation": "This Statement defines required special inspections for the redesigned deep foundation system at gridlines C–H / 12–18...",
      "source_document": "NTX_Statement_of_Special_Inspections_SSI-NTX-006.docx",
      "document_type": "Reference"
    }
  ]
}
```

This provides full evidence text with clear attribution to source documents.

---

## File Organization

```
Validation Agent/
├── universal_parser.py              # Phase 1: Parse requirements
├── document_aware_retriever.py      # Phase 2: Index & retrieve documents
├── instruction_executor.py          # Phase 3: Execute instructions with GPT-4
├── rubric_assessor.py               # Phase 4: Apply rubrics & generate reports
├── azure_config.json                # Azure OpenAI configuration
├── requirements.txt                 # Python dependencies
├── README.md                        # User guide
└── CODE_SUMMARY.md                  # This file

Project Folders:
├── 1_Structure_Design_Change/
│   ├── Validation_Facts.docx
│   ├── Documents/
│   └── Reference/
├── 5_Permit_Amendement/
└── 6_Critical_Inspection/
```

---

**Status:** ✅ Complete & Operational
**Last Updated:** November 28, 2024
