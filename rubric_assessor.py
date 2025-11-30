"""
Phase 4: Rubric Assessment & Domain Aggregation
Aggregates fact-level results by domain and applies GREEN/YELLOW/RED rubric criteria
"""

import json
import logging
from typing import List, Dict, Optional
from dataclasses import dataclass, field, asdict
from datetime import datetime
from openai import AzureOpenAI

# Import previous phases
from universal_parser import UniversalFactParser, StructuredValidationFact, DomainRubric
from document_aware_retriever import DocumentAwareRetriever
from instruction_executor import InstructionExecutor, FactValidationResult

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


@dataclass
class DomainAssessment:
    """Assessment for a single domain"""
    domain: str
    domain_title: str

    # Rubric rating
    rubric_rating: str  # "GREEN", "YELLOW", "RED"
    rating_rationale: str

    # Fact-level summary
    total_facts: int
    facts_passed: int
    facts_failed: int
    facts_partial: int
    facts_insufficient: int

    # Detailed analysis
    strengths: List[str] = field(default_factory=list)
    concerns: List[str] = field(default_factory=list)
    recommendations: List[str] = field(default_factory=list)

    # Individual fact results (IDs only for reference)
    fact_ids: List[str] = field(default_factory=list)
    fact_statuses: Dict[str, str] = field(default_factory=dict)


@dataclass
class ProjectValidationReport:
    """Complete validation report for a project folder"""
    project_name: str
    validation_date: str

    # Overall summary
    total_domains: int
    domains_green: int
    domains_yellow: int
    domains_red: int

    total_facts_validated: int
    facts_passed: int
    facts_failed: int
    facts_partial: int
    facts_insufficient: int

    # Domain assessments
    domain_assessments: Dict[str, DomainAssessment] = field(default_factory=dict)

    # Individual fact results
    fact_results: List[FactValidationResult] = field(default_factory=list)

    # Executive summary
    executive_summary: str = ""
    overall_recommendation: str = ""


class RubricAssessor:
    """
    Aggregates fact-level validation results and applies domain rubrics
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

        # Initialize components
        self.parser = UniversalFactParser()
        self.executor = InstructionExecutor(azure_config_path)

    def validate_project_folder(self, project_folder: str) -> ProjectValidationReport:
        """
        Complete validation of a project folder

        Args:
            project_folder: Path to project folder (e.g., "1_Structure_Design_Change")

        Returns:
            ProjectValidationReport with complete validation results
        """
        logger.info(f"Starting validation of project: {project_folder}")

        # Parse validation facts
        facts_path = f"{project_folder}/Validation_Facts.docx"
        logger.info(f"Parsing validation facts from: {facts_path}")
        facts, rubrics = self.parser.parse_validation_facts(facts_path)

        logger.info(f"Parsed {len(facts)} facts across {len(rubrics)} domains")

        # Index documents
        logger.info(f"Indexing documents from: {project_folder}")
        self.executor.retriever.index_project_folder(project_folder)

        # Validate all facts
        logger.info(f"Validating {len(facts)} facts...")
        fact_results = []

        for i, fact in enumerate(facts, 1):
            logger.info(f"Validating fact {i}/{len(facts)}: {fact.fact_id}")
            result = self.executor.validate_fact(fact)
            fact_results.append(result)

        logger.info(f"Fact validation complete. Aggregating by domain...")

        # Group facts by domain
        domain_facts = self._group_facts_by_domain(facts, fact_results)

        # Assess each domain
        domain_assessments = {}
        for domain, (domain_facts_list, domain_results) in domain_facts.items():
            logger.info(f"Assessing domain: {domain}")

            # Get rubric for this domain
            rubric = rubrics.get(domain)

            # Assess domain
            assessment = self.assess_domain(
                domain=domain,
                facts=domain_facts_list,
                fact_results=domain_results,
                rubric=rubric
            )

            domain_assessments[domain] = assessment

        # Generate project report
        report = self._generate_project_report(
            project_folder=project_folder,
            domain_assessments=domain_assessments,
            fact_results=fact_results
        )

        logger.info(f"Validation complete: {report.domains_green} GREEN, {report.domains_yellow} YELLOW, {report.domains_red} RED")

        return report

    def assess_domain(self, domain: str,
                     facts: List[StructuredValidationFact],
                     fact_results: List[FactValidationResult],
                     rubric: Optional[DomainRubric]) -> DomainAssessment:
        """
        Assess a domain using rubric criteria

        Args:
            domain: Domain name
            facts: List of facts in this domain
            fact_results: Validation results for these facts
            rubric: Domain rubric with GREEN/YELLOW/RED criteria

        Returns:
            DomainAssessment with rubric rating
        """
        logger.info(f"Assessing domain: {domain} ({len(facts)} facts)")

        # Count fact statuses
        status_counts = {
            'PASS': 0,
            'FAIL': 0,
            'PARTIAL': 0,
            'INSUFFICIENT_EVIDENCE': 0
        }

        fact_statuses = {}
        for result in fact_results:
            status_counts[result.overall_status] = status_counts.get(result.overall_status, 0) + 1
            fact_statuses[result.fact_id] = result.overall_status

        # Get domain title
        domain_title = facts[0].domain_title if facts else domain

        # Apply rubric using GPT-4
        if rubric:
            rating, rationale, strengths, concerns, recommendations = self._apply_rubric_with_llm(
                domain=domain,
                domain_title=domain_title,
                facts=facts,
                fact_results=fact_results,
                rubric=rubric
            )
        else:
            # No rubric - use simple logic
            rating, rationale, strengths, concerns, recommendations = self._apply_default_rubric(
                domain=domain,
                status_counts=status_counts
            )

        return DomainAssessment(
            domain=domain,
            domain_title=domain_title,
            rubric_rating=rating,
            rating_rationale=rationale,
            total_facts=len(facts),
            facts_passed=status_counts['PASS'],
            facts_failed=status_counts['FAIL'],
            facts_partial=status_counts['PARTIAL'],
            facts_insufficient=status_counts['INSUFFICIENT_EVIDENCE'],
            strengths=strengths,
            concerns=concerns,
            recommendations=recommendations,
            fact_ids=[f.fact_id for f in facts],
            fact_statuses=fact_statuses
        )

    def _apply_rubric_with_llm(self, domain: str, domain_title: str,
                               facts: List[StructuredValidationFact],
                               fact_results: List[FactValidationResult],
                               rubric: DomainRubric) -> tuple:
        """
        Apply rubric criteria using GPT-4

        Returns:
            (rating, rationale, strengths, concerns, recommendations)
        """
        # Build context from fact results
        fact_summaries = []
        for fact, result in zip(facts, fact_results):
            fact_summaries.append(f"""
{fact.fact_id}: {fact.fact_title}
  Status: {result.overall_status}
  Summary: {result.summary}
""")

        context = "\n".join(fact_summaries)

        # Create prompt for GPT-4
        prompt = f"""You are a contract validation expert assessing domain-level compliance.

DOMAIN: {domain_title}

RUBRIC CRITERIA:
• GREEN: {rubric.green_criteria}
• YELLOW: {rubric.yellow_criteria}
• RED: {rubric.red_criteria}

FACT VALIDATION RESULTS:
{context}

Based on the rubric criteria and fact validation results, assess this domain and respond in JSON format:
{{
    "rating": "GREEN|YELLOW|RED",
    "rationale": "Detailed explanation of why this rating was chosen based on rubric criteria",
    "strengths": [
        "Key strength 1",
        "Key strength 2"
    ],
    "concerns": [
        "Concern 1 (if any)",
        "Concern 2 (if any)"
    ],
    "recommendations": [
        "Recommendation 1",
        "Recommendation 2"
    ]
}}

Apply the rubric criteria objectively and rigorously."""

        # Call GPT-4
        response = self.client.chat.completions.create(
            model=self.chat_deployment,
            messages=[
                {"role": "system", "content": "You are an objective contract validator who applies rubric criteria rigorously."},
                {"role": "user", "content": prompt}
            ],
            temperature=0.2,
            response_format={"type": "json_object"}
        )

        # Parse response
        result = json.loads(response.choices[0].message.content)

        return (
            result.get('rating', 'YELLOW'),
            result.get('rationale', ''),
            result.get('strengths', []),
            result.get('concerns', []),
            result.get('recommendations', [])
        )

    def _apply_default_rubric(self, domain: str, status_counts: Dict[str, int]) -> tuple:
        """
        Apply default rubric when no rubric is provided

        Returns:
            (rating, rationale, strengths, concerns, recommendations)
        """
        total = sum(status_counts.values())
        pass_rate = status_counts['PASS'] / total if total > 0 else 0
        fail_count = status_counts['FAIL']

        if pass_rate >= 0.9 and fail_count == 0:
            rating = "GREEN"
            rationale = f"All facts passed validation ({status_counts['PASS']}/{total})"
        elif fail_count > 0 or pass_rate < 0.5:
            rating = "RED"
            rationale = f"{fail_count} facts failed, {status_counts['PASS']} passed"
        else:
            rating = "YELLOW"
            rationale = f"Partial validation: {status_counts['PASS']} passed, {fail_count} failed, {status_counts['PARTIAL']} partial"

        return rating, rationale, [], [], []

    def _group_facts_by_domain(self, facts: List[StructuredValidationFact],
                               fact_results: List[FactValidationResult]) -> Dict:
        """
        Group facts and their results by domain

        Returns:
            {domain: ([facts], [results])}
        """
        domain_groups = {}

        for fact, result in zip(facts, fact_results):
            domain = fact.domain
            if domain not in domain_groups:
                domain_groups[domain] = ([], [])
            domain_groups[domain][0].append(fact)
            domain_groups[domain][1].append(result)

        return domain_groups

    def _generate_project_report(self, project_folder: str,
                                domain_assessments: Dict[str, DomainAssessment],
                                fact_results: List[FactValidationResult]) -> ProjectValidationReport:
        """
        Generate complete project validation report
        """
        # Count domain ratings
        rating_counts = {'GREEN': 0, 'YELLOW': 0, 'RED': 0}
        for assessment in domain_assessments.values():
            rating_counts[assessment.rubric_rating] = rating_counts.get(assessment.rubric_rating, 0) + 1

        # Count fact statuses
        status_counts = {'PASS': 0, 'FAIL': 0, 'PARTIAL': 0, 'INSUFFICIENT_EVIDENCE': 0}
        for result in fact_results:
            status_counts[result.overall_status] = status_counts.get(result.overall_status, 0) + 1

        # Generate executive summary using GPT-4
        executive_summary, overall_recommendation = self._generate_executive_summary(
            project_folder=project_folder,
            domain_assessments=domain_assessments,
            rating_counts=rating_counts,
            status_counts=status_counts
        )

        return ProjectValidationReport(
            project_name=project_folder,
            validation_date=datetime.now().isoformat(),
            total_domains=len(domain_assessments),
            domains_green=rating_counts['GREEN'],
            domains_yellow=rating_counts['YELLOW'],
            domains_red=rating_counts['RED'],
            total_facts_validated=len(fact_results),
            facts_passed=status_counts['PASS'],
            facts_failed=status_counts['FAIL'],
            facts_partial=status_counts['PARTIAL'],
            facts_insufficient=status_counts['INSUFFICIENT_EVIDENCE'],
            domain_assessments=domain_assessments,
            fact_results=fact_results,
            executive_summary=executive_summary,
            overall_recommendation=overall_recommendation
        )

    def _generate_executive_summary(self, project_folder: str,
                                    domain_assessments: Dict[str, DomainAssessment],
                                    rating_counts: Dict[str, int],
                                    status_counts: Dict[str, int]) -> tuple:
        """
        Generate executive summary using GPT-4

        Returns:
            (executive_summary, overall_recommendation)
        """
        # Build context
        domain_summaries = []
        for domain, assessment in domain_assessments.items():
            domain_summaries.append(f"""
{assessment.domain_title}: {assessment.rubric_rating}
  Facts: {assessment.facts_passed} passed, {assessment.facts_failed} failed, {assessment.facts_partial} partial
  Rationale: {assessment.rating_rationale}
""")

        context = "\n".join(domain_summaries)

        prompt = f"""You are a senior contract validator preparing an executive summary.

PROJECT: {project_folder}

DOMAIN ASSESSMENTS:
{context}

OVERALL STATISTICS:
• Domains: {rating_counts['GREEN']} GREEN, {rating_counts['YELLOW']} YELLOW, {rating_counts['RED']} RED
• Facts: {status_counts['PASS']} passed, {status_counts['FAIL']} failed, {status_counts['PARTIAL']} partial

Provide an executive summary and overall recommendation in JSON format:
{{
    "executive_summary": "Concise 2-3 sentence summary of validation findings and overall project status",
    "overall_recommendation": "APPROVE|APPROVE_WITH_CONDITIONS|REJECT - with brief justification"
}}

Be professional and objective."""

        response = self.client.chat.completions.create(
            model=self.chat_deployment,
            messages=[
                {"role": "system", "content": "You are a senior contract validator providing executive summaries."},
                {"role": "user", "content": prompt}
            ],
            temperature=0.3,
            response_format={"type": "json_object"}
        )

        result = json.loads(response.choices[0].message.content)

        return (
            result.get('executive_summary', ''),
            result.get('overall_recommendation', '')
        )

    def export_report(self, report: ProjectValidationReport, output_file: str):
        """
        Export report to JSON file

        Args:
            report: ProjectValidationReport to export
            output_file: Output file path
        """
        logger.info(f"Exporting report to: {output_file}")

        # Convert to dict for JSON serialization
        report_dict = asdict(report)

        with open(output_file, 'w') as f:
            json.dump(report_dict, f, indent=2)

        logger.info(f"Report exported successfully")


# Test function
def test_rubric_assessor(project_folder: str):
    """Test the complete validation pipeline"""
    print("\n" + "="*80)
    print("TESTING COMPLETE VALIDATION PIPELINE")
    print("="*80)

    # Initialize assessor
    assessor = RubricAssessor()

    # Validate project folder
    print(f"\nValidating project: {project_folder}")
    report = assessor.validate_project_folder(project_folder)

    # Display summary
    print("\n" + "="*80)
    print("VALIDATION REPORT SUMMARY")
    print("="*80)

    print(f"\nProject: {report.project_name}")
    print(f"Validation Date: {report.validation_date}")

    print(f"\nDomain Summary:")
    print(f"  Total Domains: {report.total_domains}")
    print(f"  GREEN: {report.domains_green}")
    print(f"  YELLOW: {report.domains_yellow}")
    print(f"  RED: {report.domains_red}")

    print(f"\nFact Summary:")
    print(f"  Total Facts: {report.total_facts_validated}")
    print(f"  PASSED: {report.facts_passed}")
    print(f"  FAILED: {report.facts_failed}")
    print(f"  PARTIAL: {report.facts_partial}")
    print(f"  INSUFFICIENT: {report.facts_insufficient}")

    print(f"\nExecutive Summary:")
    print(f"  {report.executive_summary}")

    print(f"\nOverall Recommendation:")
    print(f"  {report.overall_recommendation}")

    print("\n" + "-"*80)
    print("DOMAIN ASSESSMENTS")
    print("-"*80)

    for domain, assessment in report.domain_assessments.items():
        print(f"\n{assessment.domain_title}")
        print(f"  Rating: {assessment.rubric_rating}")
        print(f"  Facts: {assessment.facts_passed}/{assessment.total_facts} passed")
        print(f"  Rationale: {assessment.rating_rationale[:150]}...")

        if assessment.strengths:
            print(f"  Strengths:")
            for strength in assessment.strengths[:2]:
                print(f"    • {strength}")

        if assessment.concerns:
            print(f"  Concerns:")
            for concern in assessment.concerns[:2]:
                print(f"    • {concern}")

    # Export report
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    output_file = f"validation_report_{project_folder.replace('/', '_')}_{timestamp}.json"
    assessor.export_report(report, output_file)

    print(f"\n" + "="*80)
    print(f"Full report exported to: {output_file}")
    print("="*80)

    return assessor, report


if __name__ == "__main__":
    import sys

    project_folder = "1_Structure_Design_Change"

    if len(sys.argv) > 1:
        project_folder = sys.argv[1]

    print(f"Testing complete validation pipeline with: {project_folder}")
    assessor, report = test_rubric_assessor(project_folder)
