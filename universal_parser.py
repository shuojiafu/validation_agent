"""
Universal Parser for Structured Validation Facts
Parses any domain structure from Validation_Facts.docx
"""

import re
from typing import List, Dict, Tuple, Optional
from dataclasses import dataclass, field
from docx import Document
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


@dataclass
class StructuredValidationFact:
    """Structured validation fact with all checking requirements"""
    fact_id: str
    domain: str
    domain_title: str
    validation_objective: str
    fact_title: str

    # Structured instructions
    check_instructions: List[str] = field(default_factory=list)
    truth_standard: Optional[str] = None
    red_flags: List[str] = field(default_factory=list)

    # Original text for reference
    raw_text: Optional[str] = None


@dataclass
class DomainRubric:
    """Domain-level assessment rubric"""
    domain: str
    domain_title: str
    green_criteria: Optional[str] = None
    yellow_criteria: Optional[str] = None
    red_criteria: Optional[str] = None


class UniversalFactParser:
    """
    Domain-agnostic parser for Validation_Facts.docx
    Recognizes patterns, not hard-coded domain names
    """

    # Regex patterns for recognition
    DOMAIN_PATTERN = re.compile(
        r'^\d+\.\s*Domain\s+([A-Z])?\s*[–-]\s*(.+)$',
        re.IGNORECASE
    )

    OBJECTIVE_PATTERN = re.compile(
        r'^Validation Objective:\s*(.+)$',
        re.IGNORECASE
    )

    FACT_PATTERN = re.compile(
        r'^FACT\s+([A-Z]\d+|[\d]+)\s*[–:-]\s*(.+)$',
        re.IGNORECASE
    )

    BULLET_PATTERN = re.compile(r'^\s*[•\-\*]\s*(.+)$')

    TRUTH_STANDARD_PATTERN = re.compile(
        r'^\s*[•\-\*]?\s*Truth standard:\s*(.+)$',
        re.IGNORECASE
    )

    RED_FLAG_PATTERN = re.compile(
        r'^\s*[•\-\*]?\s*Red flag:\s*(.+)$',
        re.IGNORECASE
    )

    RUBRIC_HEADER_PATTERN = re.compile(
        r'^Rubric for (.+):$',
        re.IGNORECASE
    )

    GREEN_PATTERN = re.compile(
        r'^\s*[•\-\*]?\s*Green:\s*(.+)$',
        re.IGNORECASE
    )

    YELLOW_PATTERN = re.compile(
        r'^\s*[•\-\*]?\s*Yellow:\s*(.+)$',
        re.IGNORECASE
    )

    RED_PATTERN = re.compile(
        r'^\s*[•\-\*]?\s*Red:\s*(.+)$',
        re.IGNORECASE
    )

    CHECK_KEYWORDS = [
        'check', 'verify', 'compare', 'cross-check', 'review',
        'examine', 'confirm', 'validate', 'ensure', 'assess'
    ]

    def __init__(self):
        self.current_domain = None
        self.current_domain_title = None
        self.current_objective = None
        self.facts = []
        self.rubrics = {}

    def parse_validation_facts(self, docx_path: str) -> Tuple[List[StructuredValidationFact], Dict[str, DomainRubric]]:
        """
        Parse validation facts from docx file

        Returns:
            facts: List of structured validation facts
            rubrics: Dictionary of domain rubrics {domain_name: DomainRubric}
        """
        logger.info(f"Parsing validation facts from: {docx_path}")

        doc = Document(docx_path)
        # Don't strip yet - keep newlines for fact extraction
        paragraphs = [p.text for p in doc.paragraphs if p.text.strip()]

        i = 0
        while i < len(paragraphs):
            text = paragraphs[i]
            text_stripped = text.strip()

            # Get first line for pattern matching
            first_line = text_stripped.split('\n')[0] if '\n' in text_stripped else text_stripped

            # Check for domain header
            domain_match = self.DOMAIN_PATTERN.match(first_line)
            if domain_match:
                domain_letter = domain_match.group(1) or ""
                domain_description = domain_match.group(2).strip()
                self.current_domain = f"Domain {domain_letter}".strip() if domain_letter else "Domain"
                self.current_domain_title = first_line
                self.current_objective = None
                logger.info(f"Found domain: {self.current_domain_title}")
                i += 1
                continue

            # Check for validation objective
            obj_match = self.OBJECTIVE_PATTERN.match(first_line)
            if obj_match:
                self.current_objective = obj_match.group(1).strip()
                logger.info(f"Found objective: {self.current_objective[:60]}...")
                i += 1
                continue

            # Check for fact header
            fact_match = self.FACT_PATTERN.match(first_line)
            if fact_match:
                fact_id = fact_match.group(1).strip()

                # The fact might have bullets in the same paragraph
                # Split by newlines to get individual lines
                fact_lines = text.split('\n')
                fact_title = fact_match.group(2).strip()

                # Extract bullets from same paragraph
                same_para_bullets = []
                if len(fact_lines) > 1:
                    for line in fact_lines[1:]:
                        line = line.strip()
                        if line:
                            # Remove bullet markers
                            bullet_match = self.BULLET_PATTERN.match(line)
                            if bullet_match:
                                same_para_bullets.append(bullet_match.group(1).strip())
                            else:
                                same_para_bullets.append(line)

                # Don't collect from following paragraphs - each fact is self-contained
                # next_para_bullets, next_i = self._collect_bullets(paragraphs, i + 1)

                # Use only bullets from the same paragraph
                all_bullets = same_para_bullets
                next_i = i + 1

                # Build structured fact
                fact = self._build_structured_fact(
                    fact_id=fact_id,
                    fact_title=fact_title,
                    bullets=all_bullets
                )

                self.facts.append(fact)
                logger.info(f"Parsed {fact.fact_id}: {fact.fact_title[:50]}...")

                i = next_i
                continue

            # Check for rubric header
            rubric_match = self.RUBRIC_HEADER_PATTERN.match(first_line)
            if rubric_match:
                domain_name = rubric_match.group(1).strip()

                # Collect rubric criteria
                rubric, next_i = self._parse_rubric(paragraphs, i + 1, domain_name)
                self.rubrics[self.current_domain] = rubric
                logger.info(f"Parsed rubric for: {domain_name}")

                i = next_i
                continue

            i += 1

        logger.info(f"Parsing complete: {len(self.facts)} facts, {len(self.rubrics)} rubrics")
        return self.facts, self.rubrics

    def _collect_bullets(self, paragraphs: List[str], start_idx: int) -> Tuple[List[str], int]:
        """
        Collect bullet points under a fact until we hit the next fact or section

        Returns:
            bullets: List of bullet point texts
            next_idx: Index to continue parsing from
        """
        bullets = []
        i = start_idx

        while i < len(paragraphs):
            text = paragraphs[i]

            # Stop if we hit another fact, domain, objective, or rubric
            if (self.FACT_PATTERN.match(text) or
                self.DOMAIN_PATTERN.match(text) or
                self.OBJECTIVE_PATTERN.match(text) or
                self.RUBRIC_HEADER_PATTERN.match(text)):
                break

            # Check if it's a bullet point
            bullet_match = self.BULLET_PATTERN.match(text)
            if bullet_match:
                bullets.append(bullet_match.group(1).strip())
            elif text and not text.startswith(' ' * 4):  # Not indented continuation
                # Could be a non-bulleted instruction
                bullets.append(text)

            i += 1

        return bullets, i

    def _build_structured_fact(self, fact_id: str, fact_title: str, bullets: List[str]) -> StructuredValidationFact:
        """
        Build a StructuredValidationFact from collected information
        """
        check_instructions = []
        truth_standard = None
        red_flags = []

        for bullet in bullets:
            # Check for truth standard
            truth_match = self.TRUTH_STANDARD_PATTERN.match(bullet)
            if truth_match:
                truth_standard = truth_match.group(1).strip()
                continue

            # Check for red flag
            red_match = self.RED_FLAG_PATTERN.match(bullet)
            if red_match:
                red_flags.append(red_match.group(1).strip())
                continue

            # Check if it's a checking instruction
            if self._is_check_instruction(bullet):
                check_instructions.append(bullet)
                continue

            # If it doesn't match specific patterns, might still be an instruction
            # (e.g., "Cross-check SER narrative with GC field reports")
            if len(bullet) > 20:  # Substantial text
                check_instructions.append(bullet)

        return StructuredValidationFact(
            fact_id=fact_id,
            domain=self.current_domain or "General",
            domain_title=self.current_domain_title or "General",
            validation_objective=self.current_objective or "Not specified",
            fact_title=fact_title,
            check_instructions=check_instructions,
            truth_standard=truth_standard,
            red_flags=red_flags,
            raw_text=f"FACT {fact_id} – {fact_title}"
        )

    def _is_check_instruction(self, text: str) -> bool:
        """
        Determine if a bullet point is a checking instruction
        """
        text_lower = text.lower()

        # Check for action verbs
        for keyword in self.CHECK_KEYWORDS:
            if text_lower.startswith(keyword):
                return True

        return False

    def _parse_rubric(self, paragraphs: List[str], start_idx: int, domain_name: str) -> Tuple[DomainRubric, int]:
        """
        Parse rubric criteria (Green/Yellow/Red)

        Returns:
            rubric: DomainRubric object
            next_idx: Index to continue parsing from
        """
        rubric = DomainRubric(
            domain=self.current_domain or domain_name,
            domain_title=domain_name
        )

        i = start_idx

        while i < len(paragraphs):
            text = paragraphs[i]

            # Stop if we hit another section
            if (self.DOMAIN_PATTERN.match(text) or
                self.FACT_PATTERN.match(text) or
                self.OBJECTIVE_PATTERN.match(text)):
                break

            # Check for Green criteria
            green_match = self.GREEN_PATTERN.match(text)
            if green_match:
                rubric.green_criteria = green_match.group(1).strip()
                i += 1
                continue

            # Check for Yellow criteria
            yellow_match = self.YELLOW_PATTERN.match(text)
            if yellow_match:
                rubric.yellow_criteria = yellow_match.group(1).strip()
                i += 1
                continue

            # Check for Red criteria
            red_match = self.RED_PATTERN.match(text)
            if red_match:
                rubric.red_criteria = red_match.group(1).strip()
                i += 1
                continue

            i += 1

        return rubric, i


# Test function
def test_parser(docx_path: str):
    """Test the parser on a validation facts file"""
    parser = UniversalFactParser()
    facts, rubrics = parser.parse_validation_facts(docx_path)

    print("\n" + "="*80)
    print("PARSING RESULTS")
    print("="*80)

    print(f"\nTotal Facts Parsed: {len(facts)}")
    print(f"Total Rubrics Parsed: {len(rubrics)}")

    # Show first fact in detail
    if facts:
        print("\n" + "-"*80)
        print("EXAMPLE FACT (First One):")
        print("-"*80)
        fact = facts[0]
        print(f"Fact ID: {fact.fact_id}")
        print(f"Domain: {fact.domain}")
        print(f"Objective: {fact.validation_objective}")
        print(f"Fact Title: {fact.fact_title}")
        print(f"\nCheck Instructions ({len(fact.check_instructions)}):")
        for i, instr in enumerate(fact.check_instructions, 1):
            print(f"  {i}. {instr}")
        print(f"\nTruth Standard:")
        print(f"  {fact.truth_standard or 'Not specified'}")
        print(f"\nRed Flags ({len(fact.red_flags)}):")
        for i, flag in enumerate(fact.red_flags, 1):
            print(f"  {i}. {flag}")

    # Show first rubric in detail
    if rubrics:
        print("\n" + "-"*80)
        print("EXAMPLE RUBRIC (First One):")
        print("-"*80)
        domain_key = list(rubrics.keys())[0]
        rubric = rubrics[domain_key]
        print(f"Domain: {rubric.domain_title}")
        print(f"\nGreen: {rubric.green_criteria}")
        print(f"\nYellow: {rubric.yellow_criteria}")
        print(f"\nRed: {rubric.red_criteria}")

    # Summary by domain
    print("\n" + "-"*80)
    print("FACTS BY DOMAIN:")
    print("-"*80)
    domain_counts = {}
    for fact in facts:
        domain_counts[fact.domain] = domain_counts.get(fact.domain, 0) + 1

    for domain, count in domain_counts.items():
        print(f"{domain}: {count} facts")

    return facts, rubrics


if __name__ == "__main__":
    # Test with the Structure Design Change validation facts
    import sys

    docx_path = "1_Structure_Design_Change/Validation_Facts.docx"

    if len(sys.argv) > 1:
        docx_path = sys.argv[1]

    print(f"Testing parser with: {docx_path}")
    facts, rubrics = test_parser(docx_path)
