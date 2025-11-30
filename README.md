# Azure Contract Validation System

**AI-powered contract validation that follows structured checking instructions, verifies truth standards, detects red flags, and applies domain rubrics.**

---

## What It Does

This system validates contract documentation by:
1. **Parsing** validation requirements from Validation_Facts.docx (any domain structure)
2. **Retrieving** targeted evidence from Documents/ (primary) and Reference/ (supporting) folders
3. **Following** specific checking instructions using GPT-4 with evidence
4. **Verifying** truth standards and detecting red flags automatically
5. **Applying** domain rubrics to generate GREEN/YELLOW/RED assessments
6. **Producing** comprehensive validation reports with executive summaries

**Example Workflow:**
```
Instruction: "Check GC field reports against SER narrative"
   ↓
System retrieves GC reports + SER documents
   ↓
GPT-4 compares them for consistency
   ↓
Verifies truth standard: "All sources should agree on location, depth, criticality"
   ↓
Detects red flags: "SER mentions conflict not in GC records"
   ↓
Returns: PASS/FAIL with detailed evidence quotations (source document name)
```

---

## Quick Start

### 1. Setup

```bash
# Navigate to folder
cd "/Users/shuojiafu/Desktop/Validation Agent"

# Activate virtual environment
source venv/bin/activate

# Ensure azure_config.json has your credentials
cat azure_config.json
```

### 2. Run Validation

```bash
# Validate complete project folder
python rubric_assessor.py 1_Structure_Design_Change

# Output: validation_report_1_Structure_Design_Change_[timestamp].json
```

**What You Get:**
- ✅ Domain assessments (GREEN/YELLOW/RED ratings for each domain)
- ✅ Fact validations (PASS/FAIL/PARTIAL for each fact)
- ✅ Evidence quotations (full text with source document names)
- ✅ Executive summary (professional synthesis of findings)
- ✅ Overall recommendation (APPROVE/APPROVE_WITH_CONDITIONS/REJECT)
- ✅ Actionable recommendations per domain

### 3. Validate Other Folders

```bash
# Any folder with Validation_Facts.docx + Documents/ + Reference/
python rubric_assessor.py 5_Permit_Amendement
python rubric_assessor.py 6_Critical_Inspection
```

---

## Example Output

### Domain Assessment (GREEN)

```json
{
  "domain": "Domain B – Geotechnical Basis",
  "rubric_rating": "GREEN",
  "rating_rationale": "All critical aspects addressed with high confidence. Deep foundation clearly anchored in competent layer with quantified capacity and settlements.",

  "facts_passed": 3,
  "facts_failed": 0,

  "strengths": [
    "Comprehensive confirmation of weak shallow layer",
    "Adequate characterization of deep bearing stratum"
  ],

  "concerns": [],

  "recommendations": [
    "Continue to document geotechnical parameters for future reference"
  ]
}
```

### Fact Validation (PASS)

```json
{
  "fact_id": "B2",
  "fact_title": "Adequate deep bearing stratum",
  "overall_status": "PASS",

  "instruction_results": [
    {
      "instruction": "Check geotech logs for confirmation of dense sand at proposed tip depth",
      "consistency": "consistent",
      "findings": "Geotechnical addendum confirms dense sand layer at design tip depth with SPT N > 30",

      "evidence_quotations": [
        {
          "quotation": "Borings B-12 through B-18 encountered dense sand (SPT N = 35-42) at depths of 8.5m to 9.2m, providing adequate bearing capacity for the proposed drilled pier foundations...",
          "source_document": "NTX_Geotechnical_Addendum_GTR-21-047A.docx",
          "document_type": "Reference"
        }
      ]
    }
  ],

  "truth_standard_result": {
    "truth_standard": "Bearing layer at design tip depth meets or exceeds SPT N > 30",
    "standard_met": true,
    "confidence": "high"
  },

  "red_flag_result": {
    "flags_detected": [],
    "overall_status": "CLEAR"
  }
}
```

### Executive Summary

```json
{
  "executive_summary": "The validation review reveals significant deficiencies in core areas including problem substantiation, coordination, safety, and documentation traceability. While geotechnical and utility aspects are robustly addressed, unresolved high-severity clashes and critical safety gaps render the current design unbuildable and non-compliant.",

  "overall_recommendation": "REJECT - The project fails to substantiate the necessity of redesign, lacks critical safety documentation, and exhibits major coordination inconsistencies representing unacceptable risks."
}
```

---

## System Architecture

### 4-Phase Pipeline

```
INPUT: Project Folder
  ├── Validation_Facts.docx    (Requirements)
  ├── Documents/                (Primary Evidence)
  └── Reference/                (Supporting Materials)

         ↓

PHASE 1: Universal Parser (universal_parser.py)
  • Parses domain-agnostic requirements
  • Extracts check instructions, truth standards, red flags, rubrics
  → Output: 20 StructuredValidationFacts + 7 DomainRubrics

         ↓

PHASE 2: Document-Aware Retriever (document_aware_retriever.py)
  • Indexes Documents/ (primary) and Reference/ (supporting) separately
  • Fuzzy document type matching (GC reports, SER memos, etc.)
  • Priority-based retrieval (Documents first)
  → Output: Targeted evidence chunks with provenance

         ↓

PHASE 3: Instruction Executor (instruction_executor.py)
  • Executes check instructions using GPT-4
  • Verifies truth standards (acceptance criteria)
  • Detects red flags (warning conditions)
  • Includes full evidence quotations with source documents
  → Output: FactValidationResults (PASS/FAIL/PARTIAL/INSUFFICIENT_EVIDENCE)

         ↓

PHASE 4: Rubric Assessor (rubric_assessor.py)
  • Aggregates facts by domain
  • Applies domain rubrics (GREEN/YELLOW/RED)
  • Generates executive summary
  → Output: ProjectValidationReport

         ↓

OUTPUT: validation_report_[project]_[timestamp].json
```

---

## Key Features

✅ **Domain-Agnostic** - Works with any domain structure (Domain A, B, C... or custom names)

✅ **Instruction-Following** - Executes specific instructions like "Check GC reports against SER narrative"

✅ **Evidence-Based** - Every finding backed by document quotations with source names

✅ **Rigorous Verification** - Truth standard verification and red flag detection

✅ **Executive Reporting** - Professional summaries with GREEN/YELLOW/RED ratings

✅ **Independent Validation** - Each folder validated independently (no cross-folder dependencies)

✅ **Production-Ready** - Tested with real data, ~5 minutes per project validation

---

## Test Results

Successfully validated `1_Structure_Design_Change/`:

**Statistics:**
- 20 facts validated across 7 domains
- Processing time: ~5 minutes
- API calls: ~70 GPT-4 requests, ~25 embedding requests

**Results:**
```
Domain Summary:
  GREEN: 2 (Geotechnical Basis, Utility Protection)
  YELLOW: 1 (Structural Redesign Logic)
  RED: 4 (Problem Trigger, Coordination, Safety, Documentation)

Fact Summary:
  PASSED: 12
  FAILED: 7
  PARTIAL: 1
  INSUFFICIENT: 0

Overall Recommendation:
  REJECT - Critical deficiencies in problem substantiation,
  coordination, safety documentation, and traceability.
```

---

## Configuration

### Azure OpenAI Setup

Edit `azure_config.json`:

```json
{
  "endpoint": "https://your-instance.openai.azure.com/",
  "api_key": "your-api-key-here",
  "api_version": "2024-02-15-preview",
  "embedding_deployment": "text-embedding-ada-002",
  "chat_deployment": "gpt-4.1"
}
```

---

## Project Folder Structure

Each project folder must contain:

```
project_folder/
├── Validation_Facts.docx    # Validation requirements
│   ├── Domains with validation objectives
│   ├── Facts with check instructions
│   ├── Truth standards (acceptance criteria)
│   ├── Red flags (warning conditions)
│   └── Rubrics (GREEN/YELLOW/RED criteria)
│
├── Documents/               # Primary evidence
│   ├── Owner_Approval_Letter.docx
│   ├── GC_Field_Report.docx
│   ├── SER_Technical_Memo.docx
│   └── ...
│
└── Reference/               # Supporting materials
    ├── Geotechnical_Report.docx
    ├── Utility_Conflict_Report.docx
    └── ...
```

---

## Troubleshooting

**Module not found errors:**
```bash
source venv/bin/activate
pip install -r requirements.txt
```

**Azure API errors:**
- Check `azure_config.json` credentials
- Verify endpoint URL and API key
- Ensure deployments match (text-embedding-ada-002, gpt-4.1)

**0 facts parsed:**
- Check `Validation_Facts.docx` format
- Facts should follow pattern: `FACT A1 – Title:`

**No documents indexed:**
- Ensure Documents/ and/or Reference/ folders exist
- Check for .docx files (not ~temp files)

---

## Advanced Usage

### Programmatic API

```python
from rubric_assessor import RubricAssessor

# Initialize
assessor = RubricAssessor(azure_config_path="azure_config.json")

# Validate project
report = assessor.validate_project_folder("1_Structure_Design_Change")

# Access results
print(f"Domains: {report.domains_green} GREEN, {report.domains_yellow} YELLOW, {report.domains_red} RED")
print(f"Recommendation: {report.overall_recommendation}")

# Access domain assessments
for domain, assessment in report.domain_assessments.items():
    print(f"\n{assessment.domain_title}: {assessment.rubric_rating}")
    print(f"  Rationale: {assessment.rating_rationale}")
    print(f"  Facts: {assessment.facts_passed}/{assessment.total_facts} passed")

# Access individual fact results
for fact_result in report.fact_results:
    print(f"\n{fact_result.fact_id}: {fact_result.overall_status}")
    for instr_result in fact_result.instruction_results:
        print(f"  Evidence quotations: {len(instr_result.evidence_quotations)}")
        for ev in instr_result.evidence_quotations:
            print(f"    [{ev['source_document']}]: {ev['quotation'][:100]}...")

# Export
assessor.export_report(report, "custom_report.json")
```

---

## Performance

**Per Project Validation:**
- Parsing: ~2 seconds
- Indexing: ~30 seconds (embeddings)
- Fact validation: ~4 minutes (GPT-4)
- Domain assessment: ~30 seconds (GPT-4)
- **Total: ~5 minutes**

**API Usage:**
- ~25 embedding requests (text-embedding-ada-002)
- ~70 GPT-4 requests (gpt-4.1)
- **Estimated cost: $2-3 per project**

---

## Support

For implementation details, see `CODE_SUMMARY.md`

For technical questions:
- Check error messages in terminal output
- Verify azure_config.json credentials
- Ensure proper folder structure

---

**Status:** ✅ FULLY OPERATIONAL - All 4 Phases Complete

**Version:** 2.0
**Last Updated:** November 28, 2024
**Powered by:** Azure OpenAI (GPT-4 + Embeddings)
