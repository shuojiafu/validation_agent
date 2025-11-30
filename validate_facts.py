#!/usr/bin/env python3
"""
Quick Fact Validation Script
Simplified interface for validating specific facts
"""

import sys
from contract_validator_azure import AzureContractValidator, ValidationFact

def print_banner():
    """Print welcome banner"""
    print("\n" + "="*80)
    print(" " * 20 + "AZURE CONTRACT FACT VALIDATOR")
    print("="*80 + "\n")

def select_folder():
    """Let user select a validation folder"""
    from pathlib import Path

    base_path = Path(".")
    folders = [f.name for f in base_path.iterdir()
               if f.is_dir() and not f.name.startswith('.')
               and not f.name == 'venv'
               and (f / "Validation_Facts.docx").exists()]

    if not folders:
        print("❌ No validation folders found!")
        print("   Make sure your folder contains a 'Validation_Facts.docx' file.")
        sys.exit(1)

    print("Available validation folders:")
    for i, folder in enumerate(folders, 1):
        print(f"  {i}. {folder}")

    while True:
        try:
            choice = input(f"\nSelect folder (1-{len(folders)}): ").strip()
            idx = int(choice) - 1
            if 0 <= idx < len(folders):
                return folders[idx]
            else:
                print(f"Please enter a number between 1 and {len(folders)}")
        except (ValueError, KeyboardInterrupt):
            print("\nExiting...")
            sys.exit(0)

def show_facts_menu(validator):
    """Show facts selection menu"""
    facts_by_domain = {}
    for fact in validator.validation_facts:
        if fact.domain not in facts_by_domain:
            facts_by_domain[fact.domain] = []
        facts_by_domain[fact.domain].append(fact)

    print("\n" + "="*80)
    print("SELECT FACTS TO VALIDATE")
    print("="*80)

    print("\nAvailable domains:")
    domains = list(facts_by_domain.keys())
    for i, domain in enumerate(domains, 1):
        fact_count = len(facts_by_domain[domain])
        print(f"  {i}. {domain} ({fact_count} facts)")

    print(f"\n  {len(domains) + 1}. View all facts")
    print(f"  {len(domains) + 2}. Validate ALL facts")
    print("  0. Exit")

    while True:
        try:
            choice = input(f"\nYour choice (0-{len(domains) + 2}): ").strip()

            if choice == '0':
                print("\nExiting...")
                sys.exit(0)

            idx = int(choice)

            if idx == len(domains) + 2:
                # Validate all
                return None, True
            elif idx == len(domains) + 1:
                # View all facts
                print("\n" + "="*80)
                print("ALL AVAILABLE FACTS")
                print("="*80)
                for domain, facts in facts_by_domain.items():
                    print(f"\n📁 {domain}")
                    print("-" * 80)
                    for fact in facts:
                        print(f"  {fact.fact_id}: {fact.fact_text}")
                continue
            elif 1 <= idx <= len(domains):
                # Select domain
                selected_domain = domains[idx - 1]
                return select_facts_from_domain(selected_domain, facts_by_domain[selected_domain])
            else:
                print(f"Please enter a number between 0 and {len(domains) + 2}")
        except (ValueError, KeyboardInterrupt):
            print("\nExiting...")
            sys.exit(0)

def select_facts_from_domain(domain_name, facts):
    """Select specific facts from a domain"""
    print("\n" + "="*80)
    print(f"FACTS IN DOMAIN: {domain_name}")
    print("="*80)

    for i, fact in enumerate(facts, 1):
        print(f"\n  {i}. {fact.fact_id}")
        print(f"     {fact.fact_text}")

    print(f"\n  {len(facts) + 1}. Validate ALL facts in this domain")
    print("  0. Back to domain selection")

    while True:
        try:
            choice = input(f"\nEnter numbers (comma-separated, e.g., 1,2,3) or option: ").strip()

            if choice == '0':
                return None, False

            if choice == str(len(facts) + 1):
                return f"domain:{domain_name}", True

            # Parse comma-separated numbers
            indices = [int(x.strip()) - 1 for x in choice.split(',')]

            # Validate all indices
            if all(0 <= idx < len(facts) for idx in indices):
                fact_ids = [facts[idx].fact_id for idx in indices]
                return ','.join(fact_ids), True
            else:
                print(f"Please enter numbers between 1 and {len(facts)}")
        except (ValueError, KeyboardInterrupt):
            print("\nExiting...")
            sys.exit(0)

def main():
    """Main entry point"""
    print_banner()

    # Select folder
    folder = select_folder()

    # Initialize validator
    print(f"\n⏳ Initializing validator for '{folder}'...")
    print("   - Loading validation facts")
    print("   - Processing documents")
    print("   - Creating embeddings (this may take a moment)")

    try:
        validator = AzureContractValidator(folder)
        validator.initialize()
    except Exception as e:
        print(f"\n❌ Error initializing validator: {e}")
        sys.exit(1)

    print(f"\n✅ Loaded {len(validator.validation_facts)} facts from {len(validator.all_chunks)} document chunks")

    # Select facts
    while True:
        fact_filter, should_validate = show_facts_menu(validator)

        if should_validate:
            break

    # Ask about LLM
    print("\n" + "="*80)
    print("VALIDATION OPTIONS")
    print("="*80)
    use_llm_input = input("\nUse GPT-4 for detailed analysis? (y/n, default=y): ").strip().lower()
    use_llm = use_llm_input != 'n'

    # Run validation
    print("\n⏳ Running validation...")
    if use_llm:
        print("   Using GPT-4 analysis (this will take longer but provide detailed insights)")

    try:
        results = validator.validate_all_facts(use_llm=use_llm, fact_filter=fact_filter)

        # Show summary
        print("\n" + validator.generate_summary_report())

        # Export results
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

        print("\n" + "="*80)
        print(f"✅ Results exported to: {output_file}")
        print("="*80 + "\n")

    except Exception as e:
        print(f"\n❌ Error during validation: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)

if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\n\nValidation cancelled by user.")
        sys.exit(0)
