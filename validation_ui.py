"""
Professional Contract Validation System
Enterprise-grade interface for document compliance validation
"""

import streamlit as st

# MUST be the first Streamlit command
st.set_page_config(
    page_title="Contract Validation System",
    page_icon="📋",
    layout="wide",
    initial_sidebar_state="expanded"
)

import json
import os
from pathlib import Path
from datetime import datetime
import pandas as pd
from typing import List, Dict, Optional
from contract_validator_azure import AzureContractValidator, ValidationFact


# ===========================
# Session State Management
# ===========================

def init_session_state():
    """Initialize all session state variables"""
    defaults = {
        'validator': None,
        'current_folder': None,
        'validation_results': None,
        'available_folders': [],
        'chat_history': [],
        'last_validation_time': None,
        'selected_doc_folder': None  # For document browser
    }

    for key, value in defaults.items():
        if key not in st.session_state:
            st.session_state[key] = value


# ===========================
# Utility Functions
# ===========================

def discover_validation_folders() -> List[str]:
    """Discover all folders containing validation facts"""
    base_path = Path(".")
    folders = []

    for item in base_path.iterdir():
        if item.is_dir() and not item.name.startswith('.') and item.name != 'venv':
            if (item / "Validation_Facts.docx").exists():
                folders.append(item.name)

    return sorted(folders)


def load_validator(folder_name: str) -> Optional[AzureContractValidator]:
    """Load and initialize validator for a specific folder"""
    try:
        with st.spinner(f'Loading project: {folder_name}...'):
            validator = AzureContractValidator(folder_name)
            validator.initialize()
            return validator
    except Exception as e:
        st.error(f"Error loading project: {str(e)}")
        return None


def get_folder_info(folder_name: str) -> Dict:
    """Get information about a folder's contents"""
    folder_path = Path(folder_name)
    info = {
        'name': folder_name,
        'has_documents': (folder_path / "Documents").exists(),
        'has_references': (folder_path / "Reference").exists(),
        'has_facts': (folder_path / "Validation_Facts.docx").exists(),
        'num_documents': 0,
        'num_references': 0
    }

    if info['has_documents']:
        doc_path = folder_path / "Documents"
        info['num_documents'] = len([f for f in doc_path.iterdir() if f.is_file() and not f.name.startswith('~$')])
        info['documents'] = [f.name for f in doc_path.iterdir() if f.is_file() and not f.name.startswith('~$')]

    if info['has_references']:
        ref_path = folder_path / "Reference"
        info['num_references'] = len([f for f in ref_path.iterdir() if f.is_file() and not f.name.startswith('~$')])
        info['references'] = [f.name for f in ref_path.iterdir() if f.is_file() and not f.name.startswith('~$')]

    return info


def format_confidence_badge(score: float) -> str:
    """Format confidence score as colored badge"""
    if score >= 0.8:
        color = "#28a745"
        label = "HIGH"
    elif score >= 0.5:
        color = "#ffc107"
        label = "MEDIUM"
    else:
        color = "#dc3545"
        label = "LOW"

    return f'<span style="background-color: {color}; color: white; padding: 3px 8px; border-radius: 3px; font-size: 0.85em; font-weight: bold;">{label} ({score:.0%})</span>'


def export_validation_report(results: List, folder_name: str) -> str:
    """Export validation results to JSON file"""
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    filename = f"validation_report_{folder_name}_{timestamp}.json"

    report_data = {
        'folder': folder_name,
        'timestamp': timestamp,
        'total_facts': len(results),
        'facts_met': sum(1 for r in results if r.meets_requirement),
        'average_confidence': sum(r.confidence_score for r in results) / len(results) if results else 0,
        'results': [
            {
                'fact_id': r.fact.fact_id,
                'domain': r.fact.domain,
                'fact_text': r.fact.fact_text,
                'meets_requirement': r.meets_requirement,
                'confidence_score': r.confidence_score,
                'evidence_count': len(r.found_evidence),
                'conflicts_count': len(r.conflicts),
                'summary': r.summary,
                'llm_analysis': r.llm_analysis
            }
            for r in results
        ]
    }

    with open(filename, 'w') as f:
        json.dump(report_data, f, indent=2)

    return filename


# ===========================
# UI Components
# ===========================

def display_document(file_path: Path, filename: str):
    """Display document content and provide download"""
    from docx import Document

    st.markdown("---")
    st.subheader(f"📖 Viewing: {filename}")

    try:
        if file_path.suffix.lower() == '.docx':
            doc = Document(str(file_path))

            # Extract all text with formatting
            content = []
            for para in doc.paragraphs:
                text = para.text.strip()
                if text:
                    # Detect headings/titles
                    if para.style.name.startswith('Heading'):
                        level = para.style.name.replace('Heading', '').strip()
                        if level.isdigit():
                            content.append(f"{'#' * int(level)} {text}")
                        else:
                            content.append(f"**{text}**")
                    else:
                        content.append(text)
                    content.append("")  # Add spacing

            # Display in scrollable container
            full_text = "\n".join(content)

            # Show document info
            st.info(f"📄 Document has {len(doc.paragraphs)} paragraphs")

            # Display full content in scrollable container
            with st.container(height=500):
                st.markdown(full_text)

            # Download button
            st.markdown("---")
            with open(file_path, 'rb') as f:
                st.download_button(
                    label="⬇️ Download Document",
                    data=f.read(),
                    file_name=filename,
                    mime="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                    use_container_width=True
                )

        else:
            st.warning(f"Cannot preview {file_path.suffix} files. Only .docx files are supported.")

            # Offer download
            with open(file_path, 'rb') as f:
                st.download_button(
                    label="⬇️ Download File",
                    data=f.read(),
                    file_name=filename,
                    use_container_width=True
                )

    except Exception as e:
        st.error(f"Error reading document: {str(e)}")

        # Still offer download on error
        try:
            with open(file_path, 'rb') as f:
                st.download_button(
                    label="⬇️ Download File",
                    data=f.read(),
                    file_name=filename,
                    use_container_width=True
                )
        except:
            st.error("Cannot access file")

    st.markdown("---")


def render_sidebar():
    """Render the sidebar with project selection"""
    with st.sidebar:
        st.title("📋 Validation System")
        st.markdown("---")

        # Folder selection
        st.header("Project Selection")

        folders = discover_validation_folders()
        st.session_state.available_folders = folders

        if not folders:
            st.error("No validation projects found")
            st.caption("Projects must contain `Validation_Facts.docx`")
            return

        selected_folder = st.selectbox(
            "Choose Project",
            folders,
            index=folders.index(st.session_state.current_folder) if st.session_state.current_folder in folders else 0,
            key='folder_selector'
        )

        folder_info = get_folder_info(selected_folder)

        # Show folder structure
        with st.expander("📂 Project Structure", expanded=False):
            st.caption(f"📄 Documents: {folder_info['num_documents']}")
            st.caption(f"📚 References: {folder_info['num_references']}")
            st.caption(f"✓ Validation Facts: {'Yes' if folder_info['has_facts'] else 'No'}")

        if st.button("🔄 Load Project", type="primary", use_container_width=True):
            validator = load_validator(selected_folder)
            if validator:
                st.session_state.validator = validator
                st.session_state.current_folder = selected_folder
                st.success(f"✓ Loaded {len(validator.validation_facts)} validation facts")
                st.rerun()

        st.markdown("---")

        # Status display
        if st.session_state.validator:
            st.success(f"**Active Project**")
            st.info(st.session_state.current_folder)

            col1, col2 = st.columns(2)
            col1.metric("Facts", len(st.session_state.validator.validation_facts))
            col2.metric("Chunks", len(st.session_state.validator.all_chunks))

            if st.session_state.last_validation_time:
                st.caption(f"Last run: {st.session_state.last_validation_time}")
        else:
            st.info("No project loaded")

        st.markdown("---")

        # System info
        with st.expander("ℹ️ System Info"):
            st.caption("**Validation Method:**")
            st.caption("• Semantic search via Azure OpenAI embeddings")
            st.caption("• AI analysis with Azure language models")
            st.caption("• Documents & references combined")
            st.caption("• Automated conflict detection")


def render_dashboard_tab():
    """Render the main dashboard"""

    if not st.session_state.validator:
        st.title("Contract Validation System")
        st.markdown("### Welcome to the Professional Validation Platform")
        st.info("👈 Select a project from the sidebar to begin")

        # Show available projects
        st.markdown("---")
        st.subheader("Available Projects")

        folders = st.session_state.available_folders
        if folders:
            for folder in folders:
                info = get_folder_info(folder)
                col1, col2, col3 = st.columns([3, 1, 1])
                with col1:
                    st.markdown(f"**{folder}**")
                with col2:
                    st.caption(f"📄 {info['num_documents']} docs")
                with col3:
                    st.caption(f"📚 {info['num_references']} refs")
        return

    # Project dashboard
    st.title(f"Project: {st.session_state.current_folder}")

    validator = st.session_state.validator

    # Metrics row
    col1, col2, col3, col4 = st.columns(4)

    with col1:
        st.metric("Validation Facts", len(validator.validation_facts))

    with col2:
        st.metric("Document Chunks", len(validator.all_chunks))

    with col3:
        domains = set(f.domain for f in validator.validation_facts)
        st.metric("Domains", len(domains))

    with col4:
        if st.session_state.validation_results:
            met = sum(1 for r in st.session_state.validation_results if r.meets_requirement)
            total = len(st.session_state.validation_results)
            st.metric("Compliance", f"{met/total*100:.0f}%")
        else:
            st.metric("Compliance", "Not run")

    st.markdown("---")

    # Domain breakdown
    col1, col2 = st.columns([2, 1])

    with col1:
        st.subheader("Facts by Domain")
        domain_counts = {}
        for fact in validator.validation_facts:
            domain_counts[fact.domain] = domain_counts.get(fact.domain, 0) + 1

        df = pd.DataFrame([
            {'Domain': domain, 'Fact Count': count}
            for domain, count in sorted(domain_counts.items())
        ])
        st.dataframe(df, use_container_width=True, hide_index=True)

    with col2:
        st.subheader("Project Files")
        info = get_folder_info(st.session_state.current_folder)
        st.metric("Documents", info['num_documents'])
        st.metric("References", info['num_references'])
        st.metric("Total Files", info['num_documents'] + info['num_references'])


def render_validation_tab():
    """Render the validation execution tab"""
    if not st.session_state.validator:
        st.warning("Please load a project first")
        return

    st.header("Run Validation")

    validator = st.session_state.validator

    # Validation scope
    st.subheader("1. Select Validation Scope")

    mode = st.radio(
        "Scope",
        ["All Facts", "By Domain", "Specific Facts"],
        horizontal=True,
        help="Choose which facts to validate"
    )

    facts_to_validate = None

    if mode == "All Facts":
        st.info(f"Will validate all {len(validator.validation_facts)} facts in project")
        facts_to_validate = validator.validation_facts

    elif mode == "By Domain":
        domains = sorted(set(f.domain for f in validator.validation_facts))
        selected_domain = st.selectbox("Domain", domains)

        if selected_domain:
            facts_to_validate = [f for f in validator.validation_facts if f.domain == selected_domain]
            st.info(f"{len(facts_to_validate)} facts in '{selected_domain}' domain")

    elif mode == "Specific Facts":
        fact_options = {f"{f.fact_id}: {f.fact_text[:50]}...": f for f in validator.validation_facts}
        selected_facts = st.multiselect(
            "Select Facts",
            options=list(fact_options.keys())
        )

        if selected_facts:
            facts_to_validate = [fact_options[key] for key in selected_facts]
            st.success(f"{len(facts_to_validate)} facts selected")

    st.markdown("---")

    # Options
    st.subheader("2. Analysis Options")

    col1, col2 = st.columns(2)

    with col1:
        use_ai_analysis = st.checkbox(
            "Enable AI Analysis",
            value=True,
            help="Uses Azure AI to provide detailed reasoning and conflict detection"
        )

    with col2:
        if use_ai_analysis:
            st.caption("✓ Semantic search + AI reasoning")
            st.caption("✓ Automated conflict detection")
        else:
            st.caption("• Semantic search only")
            st.caption("• Faster processing")

    st.markdown("---")

    # Execute
    st.subheader("3. Execute Validation")

    if facts_to_validate:
        if st.button("▶ Run Validation", type="primary", use_container_width=True):
            with st.spinner(f"Processing {len(facts_to_validate)} facts..."):
                progress_bar = st.progress(0)
                status_text = st.empty()

                results = []
                for idx, fact in enumerate(facts_to_validate):
                    status_text.text(f"Validating {fact.fact_id}... ({idx+1}/{len(facts_to_validate)})")
                    result = validator.validate_fact(fact, use_llm=use_ai_analysis)
                    results.append(result)
                    progress_bar.progress((idx + 1) / len(facts_to_validate))

                st.session_state.validation_results = results
                st.session_state.last_validation_time = datetime.now().strftime("%Y-%m-%d %H:%M")

                # Export
                filename = export_validation_report(results, st.session_state.current_folder)

                progress_bar.empty()
                status_text.empty()

                st.success(f"✓ Validation complete! Report: {filename}")

                # Summary
                met = sum(1 for r in results if r.meets_requirement)
                avg_conf = sum(r.confidence_score for r in results) / len(results)

                col1, col2, col3 = st.columns(3)
                col1.metric("Validated", len(results))
                col2.metric("Compliant", f"{met} ({met/len(results)*100:.0f}%)")
                col3.metric("Avg Confidence", f"{avg_conf:.0%}")
    else:
        st.info("Select facts to validate")


def render_results_tab():
    """Render results analysis tab"""
    st.header("Validation Results")

    if not st.session_state.validation_results:
        st.info("No results available. Run a validation first.")
        return

    results = st.session_state.validation_results

    # Summary
    st.subheader("Summary")

    col1, col2, col3, col4 = st.columns(4)

    met = sum(1 for r in results if r.meets_requirement)
    avg_conf = sum(r.confidence_score for r in results) / len(results)
    total_evidence = sum(len(r.found_evidence) for r in results)
    total_conflicts = sum(len(r.conflicts) for r in results)

    col1.metric("Total", len(results))
    col2.metric("Compliant", f"{met} ({met/len(results)*100:.0f}%)")
    col3.metric("Confidence", f"{avg_conf:.0%}")
    col4.metric("Evidence", total_evidence)

    if total_conflicts > 0:
        st.warning(f"⚠ {total_conflicts} conflicts detected")

    st.markdown("---")

    # Filters
    col1, col2 = st.columns(2)

    with col1:
        filter_status = st.selectbox(
            "Filter by Status",
            ["All Results", "Compliant", "Non-Compliant", "Low Confidence (<50%)"]
        )

    with col2:
        sort_by = st.selectbox(
            "Sort by",
            ["Fact ID", "Confidence Score", "Evidence Count"]
        )

    # Apply filters
    filtered_results = results

    if filter_status == "Compliant":
        filtered_results = [r for r in results if r.meets_requirement]
    elif filter_status == "Non-Compliant":
        filtered_results = [r for r in results if not r.meets_requirement]
    elif filter_status == "Low Confidence (<50%)":
        filtered_results = [r for r in results if r.confidence_score < 0.5]

    # Apply sorting
    if sort_by == "Confidence Score":
        filtered_results = sorted(filtered_results, key=lambda r: r.confidence_score, reverse=True)
    elif sort_by == "Evidence Count":
        filtered_results = sorted(filtered_results, key=lambda r: len(r.found_evidence), reverse=True)

    # Results table
    st.subheader(f"Results ({len(filtered_results)} facts)")

    table_data = []
    for r in filtered_results:
        table_data.append({
            'ID': r.fact.fact_id,
            'Domain': r.fact.domain,
            'Status': '✓' if r.meets_requirement else '✗',
            'Confidence': f"{r.confidence_score:.0%}",
            'Evidence': len(r.found_evidence)
        })

    df = pd.DataFrame(table_data)
    st.dataframe(df, use_container_width=True, hide_index=True)

    st.markdown("---")

    # Detailed results
    st.subheader("Detailed Analysis")

    for result in filtered_results:
        status_icon = "✓" if result.meets_requirement else "✗"
        status_color = "green" if result.meets_requirement else "red"

        with st.expander(f"{status_icon} {result.fact.fact_id} - {result.fact.fact_text[:70]}..."):

            # Header info
            col1, col2 = st.columns([3, 1])

            with col1:
                st.markdown(f"**Domain:** {result.fact.domain}")
                st.markdown(f"**Requirement:** {result.fact.fact_text}")

            with col2:
                st.markdown(f"**Status:** :{status_color}[{status_icon} {'Compliant' if result.meets_requirement else 'Non-Compliant'}]")
                st.markdown(f"**Confidence:** {format_confidence_badge(result.confidence_score)}", unsafe_allow_html=True)

            # AI Analysis
            if result.llm_analysis:
                st.markdown("**AI Analysis:**")
                st.info(result.llm_analysis)

            # Evidence
            if result.found_evidence:
                st.markdown(f"**Supporting Evidence ({len(result.found_evidence)} items):**")

                # Show top 5 always
                st.markdown("**Top 5 Evidence:**")
                for idx, evidence in enumerate(result.found_evidence[:5], 1):
                    with st.container():
                        st.markdown(f"**{idx}. {evidence['doc_name']}** (Relevance: {evidence['similarity_score']:.0%})")
                        st.caption(evidence['content'][:300] + ('...' if len(evidence['content']) > 300 else ''))

                # Show all evidence in expandable section
                if len(result.found_evidence) > 5:
                    with st.expander(f"📋 View All {len(result.found_evidence)} Evidence Items"):
                        for idx, evidence in enumerate(result.found_evidence, 1):
                            st.markdown(f"---")
                            st.markdown(f"**Evidence {idx}: {evidence['doc_name']}**")
                            st.markdown(f"*Relevance Score: {evidence['similarity_score']:.1%}*")
                            st.text_area(
                                f"Content {idx}",
                                evidence['content'],
                                height=150,
                                key=f"evidence_{result.fact.fact_id}_{idx}",
                                disabled=True
                            )

            # Conflicts
            if result.conflicts:
                st.markdown(f"**⚠ Conflicts Detected ({len(result.conflicts)}):**")
                for conflict in result.conflicts:
                    st.error(conflict.get('description', 'Conflict detected'))


def render_query_tab():
    """Render document query and custom validation tab"""
    if not st.session_state.validator:
        st.warning("Please load a project first")
        return

    st.header("Document Query & Custom Validation")

    validator = st.session_state.validator

    tab1, tab2 = st.tabs(["📝 Document Query", "✓ Custom Validation"])

    with tab1:
        st.subheader("Ask Questions About Documents")
        st.caption("Query the document corpus using AI-powered search")

        question = st.text_area(
            "Your Question",
            placeholder="Example: What are the structural requirements for foundation modifications?",
            height=100
        )

        if st.button("Search", type="primary"):
            if question:
                with st.spinner("Analyzing documents..."):
                    response = validator.chat(question)

                    st.markdown("### Answer")
                    st.success(response)

                    # Add to history
                    st.session_state.chat_history.append({
                        'time': datetime.now().strftime("%H:%M"),
                        'q': question,
                        'a': response
                    })
            else:
                st.warning("Please enter a question")

        # History
        if st.session_state.chat_history:
            st.markdown("---")
            st.subheader("Query History")
            for item in reversed(st.session_state.chat_history[-5:]):
                with st.expander(f"{item['time']} - {item['q'][:50]}..."):
                    st.markdown(f"**Q:** {item['q']}")
                    st.markdown(f"**A:** {item['a']}")

    with tab2:
        st.subheader("Validate Custom Requirement")
        st.caption("Test any requirement against the document corpus")

        custom_fact = st.text_area(
            "Requirement to Validate",
            placeholder="Example: All structural changes must be reviewed by a licensed engineer",
            height=100
        )

        use_ai = st.checkbox("Enable AI Analysis", value=True)

        if st.button("Validate", type="primary"):
            if custom_fact:
                with st.spinner("Validating requirement..."):
                    fact_obj = ValidationFact(
                        domain="Custom",
                        objective="User validation",
                        fact_id="CUSTOM",
                        fact_text=custom_fact
                    )

                    result = validator.validate_fact(fact_obj, use_llm=use_ai)

                    st.markdown("---")
                    st.subheader("Validation Result")

                    col1, col2 = st.columns([2, 1])

                    with col1:
                        if result.meets_requirement:
                            st.success("✓ Requirement is SUPPORTED")
                        else:
                            st.error("✗ Requirement is NOT SUPPORTED")

                    with col2:
                        st.metric("Confidence", f"{result.confidence_score:.0%}")
                        st.metric("Evidence", len(result.found_evidence))

                    if result.llm_analysis:
                        st.markdown("**AI Analysis:**")
                        st.info(result.llm_analysis)

                    if result.found_evidence:
                        st.markdown("**Evidence:**")
                        for idx, ev in enumerate(result.found_evidence[:3], 1):
                            with st.expander(f"{idx}. {ev['doc_name']} ({ev['similarity_score']:.0%})"):
                                st.write(ev['content'])
            else:
                st.warning("Please enter a requirement")


def render_files_tab():
    """Render file browser tab"""
    if not st.session_state.validator:
        st.warning("Please load a project first")
        return

    st.header("Project Files")

    info = get_folder_info(st.session_state.current_folder)

    col1, col2 = st.columns(2)

    with col1:
        st.subheader(f"📄 Documents ({info['num_documents']})")
        if info['has_documents'] and info['num_documents'] > 0:
            for doc in info.get('documents', []):
                if st.button(f"📄 {doc}", key=f"doc_{doc}"):
                    # Display file content
                    file_path = Path(st.session_state.current_folder) / "Documents" / doc
                    display_document(file_path, doc)
        else:
            st.caption("No documents")

    with col2:
        st.subheader(f"📚 References ({info['num_references']})")
        if info['has_references'] and info['num_references'] > 0:
            for ref in info.get('references', []):
                if st.button(f"📚 {ref}", key=f"ref_{ref}"):
                    # Display file content
                    file_path = Path(st.session_state.current_folder) / "Reference" / ref
                    display_document(file_path, ref)
        else:
            st.caption("No references")

    st.markdown("---")

    # Validation facts
    st.subheader("📋 Validation Facts")

    validator = st.session_state.validator
    domains = {}
    for fact in validator.validation_facts:
        if fact.domain not in domains:
            domains[fact.domain] = []
        domains[fact.domain].append(fact)

    for domain, facts in sorted(domains.items()):
        with st.expander(f"{domain} ({len(facts)} facts)"):
            for fact in facts:
                st.markdown(f"**{fact.fact_id}:** {fact.fact_text}")


# ===========================
# Main Application
# ===========================

def main():
    """Main application entry point"""
    init_session_state()

    # Custom styling
    st.markdown("""
    <style>
        .stTabs [data-baseweb="tab-list"] {
            gap: 1.5rem;
        }
        .stTabs [data-baseweb="tab"] {
            height: 3rem;
            padding: 0 1.5rem;
        }
        div[data-testid="metric-container"] {
            background-color: #f0f2f6;
            padding: 1rem;
            border-radius: 0.5rem;
        }
    </style>
    """, unsafe_allow_html=True)

    render_sidebar()

    # Main tabs
    tabs = st.tabs([
        "📊 Dashboard",
        "▶ Validation",
        "📈 Results",
        "🔍 Query",
        "📁 Files"
    ])

    with tabs[0]:
        render_dashboard_tab()

    with tabs[1]:
        render_validation_tab()

    with tabs[2]:
        render_results_tab()

    with tabs[3]:
        render_query_tab()

    with tabs[4]:
        render_files_tab()


if __name__ == "__main__":
    main()
