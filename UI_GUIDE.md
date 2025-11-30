# Validation System UI Guide

## Quick Start

### Launch the Application

```bash
# Activate virtual environment
source venv/bin/activate

# Run the UI
streamlit run validation_ui.py
```

The application will open in your browser at `http://localhost:8501`

---

## Overview

The validation system provides a professional interface for validating contract requirements against project documents. The system uses Azure OpenAI for semantic search and AI-powered analysis.

### How It Works

1. **Document Processing**: All `.docx` files from both `Documents/` and `Reference/` folders are combined into a single searchable corpus
2. **Semantic Search**: Azure OpenAI embeddings enable intelligent search across all documents
3. **AI Analysis**: Optional AI reasoning provides detailed explanations and conflict detection
4. **Evidence Ranking**: Results are scored based on semantic similarity and relevance

**Important**: Documents and references are processed together - there's no distinction during validation. Both contribute equally to results.

---

## Interface Overview

### Sidebar - Project Selection

**Purpose**: Load and manage validation projects

**Steps**:
1. Select a folder from the dropdown
2. Review project structure (documents, references, facts count)
3. Click "🔄 Load Project"
4. Status appears when project is active

**System Info** section explains the validation methodology:
- Semantic search via Azure OpenAI embeddings
- AI analysis with Azure language models
- Documents & references combined
- Automated conflict detection

---

## Main Tabs

### 📊 Dashboard

**Purpose**: Project overview and statistics

**When loaded, displays**:
- **Metrics Row**: Validation facts, document chunks, domains, compliance %
- **Facts by Domain**: Table showing fact distribution
- **Project Files**: Summary of documents and references

**When no project loaded**:
- Welcome message
- List of available projects

**Use**: Get quick project status and understand scope

---

### ▶ Validation

**Purpose**: Execute validation runs

**Workflow**:

#### 1. Select Validation Scope

Three options:
- **All Facts**: Validates every fact in the project
- **By Domain**: Choose a domain (e.g., "Structural", "Safety") to validate only those facts
- **Specific Facts**: Multi-select individual facts to validate

#### 2. Analysis Options

**Enable AI Analysis** checkbox:
- ✅ **ON**: Semantic search + AI reasoning + conflict detection (slower, more detailed)
- ⬜ **OFF**: Semantic search only (faster, less detail)

**When to use AI**:
- Important validations requiring explanation
- First-time validation of new documents
- When conflicts need to be identified

**When to skip AI**:
- Quick re-validation after minor changes
- Performance-sensitive scenarios
- When semantic similarity alone is sufficient

#### 3. Execute Validation

Click "▶ Run Validation" to start:
- Progress bar shows real-time status
- Each fact is validated sequentially
- Results are auto-saved to timestamped JSON file
- Summary metrics appear on completion

**Output**: `validation_report_{folder}_{timestamp}.json`

---

### 📈 Results

**Purpose**: Analyze validation outcomes

**Summary Section**:
- Total facts validated
- Compliant count and percentage
- Average confidence score
- Total evidence items found
- Conflict warnings (if any)

**Filtering Options**:
- **All Results**: Show everything
- **Compliant**: Only requirements that are met
- **Non-Compliant**: Only requirements that are not met
- **Low Confidence (<50%)**: Items needing review

**Sorting Options**:
- **Fact ID**: Alphabetical order
- **Confidence Score**: Highest confidence first
- **Evidence Count**: Most evidence first

**Results Table**: Quick overview of all facts with ID, domain, status, confidence, evidence count

**Detailed Analysis**: Expandable sections for each fact showing:
- Domain and full requirement text
- Compliance status (✓ Compliant / ✗ Non-Compliant)
- Confidence badge (HIGH 80%+ / MEDIUM 50-79% / LOW <50%)
- AI Analysis (if enabled during validation)
- Supporting Evidence with relevance scores and excerpts
- Detected Conflicts (if any)

**Typical Workflow**:
1. Check summary metrics
2. Filter "Non-Compliant" to focus on issues
3. Review "Low Confidence" items for ambiguity
4. Expand detailed analysis for evidence
5. Address non-compliant items in documents

---

### 🔍 Query

**Purpose**: Interactive document exploration

**Two Modes**:

#### Document Query

Ask natural language questions about your documents:
- **Input**: Any question about project documents
- **Process**: AI searches corpus and generates answer
- **Output**: Natural language response based on document evidence
- **History**: Last 5 queries are saved for reference

**Example Questions**:
- "What are the structural requirements for foundation modifications?"
- "Who needs to approve design changes?"
- "What is the inspection timeline?"
- "Are there any requirements for emergency egress?"

**Use Cases**:
- Quick information lookup
- Understanding document content
- Verifying interpretations
- Exploring requirements

#### Custom Validation

Test arbitrary requirements against documents:
- **Input**: Any requirement statement you want to test
- **Process**: Full validation workflow (same as regular validation)
- **Output**: Compliance status, confidence, evidence, AI analysis
- **Toggle**: Enable/disable AI analysis

**Example Custom Facts**:
- "All contractors must be licensed in the state"
- "Inspections are required every 30 days"
- "Emergency exits must be clearly marked"
- "Structural engineer approval is mandatory"

**Use Cases**:
- Testing "what-if" scenarios
- Validating new requirements before adding to fact sheet
- Ad-hoc compliance checks
- Exploring edge cases

---

### 📁 Files

**Purpose**: Browse project contents

**Layout**:

**Documents Section** (left):
- Lists all files in `Documents/` folder
- These are primary contract documents
- Used in validation

**References Section** (right):
- Lists all files in `Reference/` folder
- Supporting materials (codes, standards, etc.)
- Also used in validation (no distinction)

**Validation Facts Section** (bottom):
- All facts organized by domain
- Expandable domain sections
- Shows Fact ID and full text

**Use Cases**:
- Understand project file structure
- Verify which documents are loaded
- Reference fact IDs and text
- Check what's included in validation

---

## Folder Structure

Each project folder must have this structure:

```
Project_Folder/
├── Documents/              # Primary documents
│   ├── contract.docx
│   ├── specifications.docx
│   └── drawings.docx
├── Reference/             # Reference materials
│   ├── building_code.docx
│   ├── standards.docx
│   └── precedents.docx
└── Validation_Facts.docx  # Requirements to validate
```

**Notes**:
- Only `.docx` files are supported
- Folder names are case-sensitive
- `Validation_Facts.docx` is required
- Documents and References are optional but recommended

---

## Common Workflows

### Complete Project Validation

1. **Load Project** (Sidebar)
   - Select folder
   - Click Load Project
   - Verify facts and chunks loaded

2. **Review Scope** (Dashboard)
   - Check fact count
   - Review domains
   - Verify file counts

3. **Run Validation** (Validation Tab)
   - Select "All Facts"
   - Enable AI Analysis
   - Click Run Validation
   - Wait for completion

4. **Analyze Results** (Results Tab)
   - Review summary metrics
   - Filter non-compliant items
   - Check low confidence facts
   - Review detailed evidence

5. **Address Issues**
   - Update documents as needed
   - Re-run validation
   - Verify compliance

### Domain-Specific Review

1. Load project
2. Validation tab → "By Domain"
3. Select domain (e.g., "Safety")
4. Enable AI Analysis
5. Run validation
6. Review domain-specific results

### Quick Question

1. Load project
2. Query tab → "Document Query"
3. Enter question
4. Review answer
5. Check query history if needed

### Test New Requirement

1. Load project
2. Query tab → "Custom Validation"
3. Enter requirement text
4. Enable AI Analysis
5. Click Validate
6. Review evidence and confidence

---

## Understanding Results

### Confidence Scores

Based on semantic similarity between fact and evidence:

- **HIGH (80-100%)**: Strong textual support, clear evidence
- **MEDIUM (50-79%)**: Moderate support, may need interpretation
- **LOW (0-49%)**: Weak or no support, likely non-compliant

**Note**: High confidence doesn't guarantee correctness - always review evidence.

### Compliance Status

- **✓ Compliant**: Evidence found with sufficient confidence (>50% similarity)
- **✗ Non-Compliant**: No strong evidence or low confidence

### Evidence Items

Each evidence item shows:
- **Document name**: Source file
- **Relevance score**: Semantic similarity percentage
- **Content excerpt**: Relevant passage (up to 300 chars shown)

**Best practice**: Review top 3-5 evidence items to verify relevance.

### Conflicts

When AI Analysis is enabled, conflicts are detected when:
- Different documents make contradictory statements
- Same document has inconsistent requirements
- Evidence contradicts the fact being validated

**Action**: Review conflicting passages and resolve in source documents.

---

## Validation Reports

### File Format

Reports are saved as: `validation_report_{folder}_{timestamp}.json`

Example: `validation_report_1_Structure_Design_Change_20251128_212541.json`

### Report Contents

```json
{
  "folder": "Project_Name",
  "timestamp": "20251128_212541",
  "total_facts": 15,
  "facts_met": 12,
  "average_confidence": 0.85,
  "results": [
    {
      "fact_id": "FACT_001",
      "domain": "Structural",
      "fact_text": "...",
      "meets_requirement": true,
      "confidence_score": 0.87,
      "evidence_count": 8,
      "conflicts_count": 0,
      "summary": "...",
      "llm_analysis": "..."
    }
  ]
}
```

### Using Reports

- **Documentation**: Attach to project records
- **Tracking**: Compare reports over time
- **Analysis**: Parse programmatically for metrics
- **Audit**: Evidence trail for compliance

---

## Tips & Best Practices

### Performance

- **AI Analysis**: 2-5 seconds per fact
- **Semantic only**: 0.5-1 second per fact
- **Recommendation**: Use AI for initial validation, skip for re-runs

### Evidence Review

- Always review top evidence items
- Check similarity scores (look for >50%)
- Verify context matches intent
- Watch for partial matches

### Conflict Handling

- Conflicts indicate document issues
- Review and resolve in source
- May need domain expert input
- Re-validate after fixes

### File Management

- Use clear, descriptive filenames
- Keep documents organized by type
- Update both docs and references
- Reload project after file changes

### Validation Strategy

1. **Initial**: Full validation with AI
2. **Updates**: Domain or specific facts only
3. **Final**: Full validation with AI for deliverable
4. **Maintenance**: Periodic re-validation

---

## Troubleshooting

### UI Won't Start

```bash
# Check streamlit is installed
pip list | grep streamlit

# Reinstall if needed
pip install -r requirements.txt

# Run again
streamlit run validation_ui.py
```

### No Projects Found

- Ensure folders contain `Validation_Facts.docx`
- Check folder names (case-sensitive)
- Verify folder is in working directory

### Validation Fails

- Check Azure credentials in `azure_config.json`
- Verify internet connection (Azure API required)
- Ensure documents are .docx format
- Check document file permissions

### No Evidence Found

- Verify documents are in correct folders
- Check document content (may be empty/corrupted)
- Review fact wording (may be too specific)
- Try related questions in Query tab

### Slow Performance

- Disable AI Analysis for faster processing
- Validate specific facts instead of all
- Check network connection
- Consider smaller document chunks

---

## Advanced Features

### Multi-Project Comparison

1. Run validation on multiple projects
2. Save each report with timestamp
3. Compare JSON files programmatically
4. Identify patterns across projects

### Custom Fact Development

1. Use Query → Custom Validation to test
2. Refine wording based on results
3. Add successful facts to Validation_Facts.docx
4. Reload project

### Evidence Analysis

1. Export report JSON
2. Parse evidence programmatically
3. Analyze patterns in document coverage
4. Identify gaps in documentation

---

## System Requirements

- Python 3.8 or higher
- Internet connection (Azure OpenAI API)
- Modern web browser (Chrome, Firefox, Safari, Edge)
- Azure OpenAI credentials configured

---

## Support & Documentation

- **This Guide**: Complete UI reference
- **README.md**: Project overview and setup
- **CODE_SUMMARY.md**: Technical implementation details

For issues:
1. Check troubleshooting section above
2. Review Azure configuration
3. Verify file formats and structure
4. Check console output for errors
