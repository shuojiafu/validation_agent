"""
Professional Contract Validation System
Enterprise-grade interface for document compliance validation
"""

import streamlit as st

# MUST be the first Streamlit command
st.set_page_config(
    page_title="Contract Validation System",
    page_icon=None,
    layout="wide",
    initial_sidebar_state="expanded"
)

import json
import os
from pathlib import Path
from datetime import datetime
import pandas as pd
from typing import List, Dict, Optional
import random
import time
import networkx as nx
import plotly.graph_objects as go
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
        with st.spinner(f'Loading node: {folder_name}...'):
            validator = AzureContractValidator(folder_name)
            validator.initialize()
            return validator
    except Exception as e:
        st.error(f"Error loading node: {str(e)}")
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
    st.subheader(f"Viewing: {filename}")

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
            st.info(f"Document has {len(doc.paragraphs)} paragraphs")

            # Display full content in scrollable container
            with st.container(height=500):
                st.markdown(full_text)

            # Download button
            st.markdown("---")
            with open(file_path, 'rb') as f:
                st.download_button(
                    label="Download Document",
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
                    label="Download File",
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
                    label="Download File",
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
        st.title("Validation System")
        st.markdown("---")

        # Folder selection
        st.header("Node Selection")

        folders = discover_validation_folders()
        st.session_state.available_folders = folders

        if not folders:
            st.error("No validation projects found")
            st.caption("Nodes must contain `Validation_Facts.docx`")
            return

        selected_folder = st.selectbox(
            "Choose Node",
            folders,
            index=folders.index(st.session_state.current_folder) if st.session_state.current_folder in folders else 0,
            key='folder_selector'
        )

        folder_info = get_folder_info(selected_folder)

        # Show folder structure
        with st.expander("Node Structure", expanded=False):
            st.caption(f"Documents: {folder_info['num_documents']}")
            st.caption(f"References: {folder_info['num_references']}")
            st.caption(f"✓ Validation Facts: {'Yes' if folder_info['has_facts'] else 'No'}")

        if st.button("Load Node", type="primary", use_container_width=True):
            validator = load_validator(selected_folder)
            if validator:
                st.session_state.validator = validator
                st.session_state.current_folder = selected_folder
                st.success(f"✓ Loaded {len(validator.validation_facts)} validation facts")
                st.rerun()

        st.markdown("---")

        # Status display
        if st.session_state.validator:
            st.success(f"**Active Node**")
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
        with st.expander("System Info"):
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
        st.info("Select a node from the sidebar to begin")

        # Show available projects
        st.markdown("---")
        st.subheader("Available Nodes")

        folders = st.session_state.available_folders
        if folders:
            for folder in folders:
                info = get_folder_info(folder)
                col1, col2, col3 = st.columns([3, 1, 1])
                with col1:
                    st.markdown(f"**{folder}**")
                with col2:
                    st.caption(f"{info['num_documents']} docs")
                with col3:
                    st.caption(f"{info['num_references']} refs")
        return

    # Node dashboard
    st.title(f"Node: {st.session_state.current_folder}")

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
        st.subheader("Node Files")
        info = get_folder_info(st.session_state.current_folder)
        st.metric("Documents", info['num_documents'])
        st.metric("References", info['num_references'])
        st.metric("Total Files", info['num_documents'] + info['num_references'])


def render_validation_tab():
    """Render the validation execution tab"""
    if not st.session_state.validator:
        st.warning("Please load a node first")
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
        st.info(f"Will validate all {len(validator.validation_facts)} facts in node")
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
        if st.button("Run Validation", type="primary", use_container_width=True):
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

                st.success(f"Validation complete! Report: {filename}")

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
        st.warning(f"{total_conflicts} conflicts detected")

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
            'Status': 'Compliant' if r.meets_requirement else 'Non-Compliant',
            'Confidence': f"{r.confidence_score:.0%}",
            'Evidence': len(r.found_evidence)
        })

    df = pd.DataFrame(table_data)
    st.dataframe(df, use_container_width=True, hide_index=True)

    st.markdown("---")

    # Detailed results
    st.subheader("Detailed Analysis")

    for result in filtered_results:
        status_color = "green" if result.meets_requirement else "red"
        status_text = "Compliant" if result.meets_requirement else "Non-Compliant"

        with st.expander(f"{status_text}: {result.fact.fact_id} - {result.fact.fact_text[:70]}..."):

            # Header info
            col1, col2 = st.columns([3, 1])

            with col1:
                st.markdown(f"**Domain:** {result.fact.domain}")
                st.markdown(f"**Requirement:** {result.fact.fact_text}")

            with col2:
                st.markdown(f"**Status:** :{status_color}[{status_text}]")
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
                    with st.expander(f"View All {len(result.found_evidence)} Evidence Items"):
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
                st.markdown(f"**Conflicts Detected ({len(result.conflicts)}):**")
                for conflict in result.conflicts:
                    st.error(conflict.get('description', 'Conflict detected'))


def render_query_tab():
    """Render document query and custom validation tab"""
    if not st.session_state.validator:
        st.warning("Please load a node first")
        return

    st.header("Document Query & Custom Validation")

    validator = st.session_state.validator

    tab1, tab2 = st.tabs(["Document Query", "Custom Validation"])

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
                            st.success("Requirement is SUPPORTED")
                        else:
                            st.error("Requirement is NOT SUPPORTED")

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
        st.warning("Please load a node first")
        return

    st.header("Node Files")

    info = get_folder_info(st.session_state.current_folder)

    col1, col2 = st.columns(2)

    with col1:
        st.subheader(f"Documents ({info['num_documents']})")
        if info['has_documents'] and info['num_documents'] > 0:
            for doc in info.get('documents', []):
                if st.button(f"{doc}", key=f"doc_{doc}"):
                    # Display file content
                    file_path = Path(st.session_state.current_folder) / "Documents" / doc
                    display_document(file_path, doc)
        else:
            st.caption("No documents")

    with col2:
        st.subheader(f"References ({info['num_references']})")
        if info['has_references'] and info['num_references'] > 0:
            for ref in info.get('references', []):
                if st.button(f"{ref}", key=f"ref_{ref}"):
                    # Display file content
                    file_path = Path(st.session_state.current_folder) / "Reference" / ref
                    display_document(file_path, ref)
        else:
            st.caption("No references")

    st.markdown("---")

    # Validation facts
    st.subheader("Validation Facts")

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
# Node Web (Visualization + Live Log)
# ===========================

def render_network_tab():
    """Render the node web visualization and simulated real-time validation log"""
    # Initialize session variables
    if 'network_logs' not in st.session_state:
        st.session_state.network_logs = []
    if 'network_last_activity' not in st.session_state:
        st.session_state.network_last_activity = None

    st.header("Project Map and Real-time Validation Log")

    # Build a set of 100 plausible nodes under Airport Development
    base_nodes = [
        "City Board Review", "Land Development", "Environmental Impact Assessment",
        "Geotechnical Surveys", "Soils & Foundation Analysis", "Runway Design",
        "Taxiway Design", "Apron Layout", "Terminal Architecture", "Terminal Interior Fit-out",
        "Baggage Handling Systems", "Security Screening Systems", "Customs & Border Control",
        "Airside Lighting", "Airside Signage", "Navigational Aids (NAVAIDs)",
        "Air Traffic Control Coordination", "Fuel Farm Design", "Utilities Relocation",
        "Stormwater Management", "Potable Water Supply", "Sanitary Sewer Design",
        "Electrical Substation", "Primary Power Distribution", "Emergency Power Systems",
        "HVAC Central Plant", "Fire Protection Systems", "Life Safety Egress Planning",
        "Structural Steel Procurement", "Concrete Procurement", "Paving & Grading",
        "Earthwork & Cut-Fill", "Perimeter Security", "Access Roads",
        "Parking Structures", "Curbside Operations", "Signage & Wayfinding",
        "Information Technology Backbone", "Fiber Network", "Public Address System",
        "CCTV & Physical Security", "Wireless & DAS", "SCADA Integrations",
        "Commissioning Plan", "Testing & Balancing", "Operational Readiness (ORAT)",
        "Stakeholder Engagement", "Public Outreach", "Airline Coordination",
        "Concessions Program", "Sustainability & LEED", "Noise Abatement",
        "Wildlife Hazard Management", "Deicing Facilities", "Maintenance Facilities",
        "Hangar Upgrades", "Cargo Facilities", "Customs Warehouse",
        "Emergency Response Planning", "Fuel Hydrant System", "Jet Bridges",
        "Apron Drainage", "Runway Safety Area", "Runway Protection Zone",
        "Instrument Landing System (ILS)", "Surface Movement Guidance",
        "Airside Fencing", "Blast Fencing", "Thermal Comfort Studies",
        "Solar & Renewables", "Microgrid Feasibility", "Air Quality Monitoring",
        "Material Staging Logistics", "Construction Phasing", "Night Work Planning",
        "Permit Amendments", "Building Code Compliance", "ADA Compliance",
        "Seismic Design Checks", "Wind Load Studies", "Snow & Ice Plans",
        "HazMat Handling", "Fuel Spill Containment", "Emergency Exits Audit",
        "Fire Marshal Reviews", "City Utilities Coordination", "State DOT Interface",
        "FAA Coordination", "TSA Certification", "CBP Certification",
        "Gate Allocation Strategy", "Apron Markings", "Runway Markings",
        "Ground Support Equipment", "Noise Insulation Program", "Tenant Fit-out",
        "Wayfinding Pilot", "Digital Signage", "Public Art Program",
        "Training & SOPs", "Maintenance Manuals", "Turnover & Handover"
    ]
    # Pad to exactly 100 with numbered work packages if needed
    while len(base_nodes) < 100:
        base_nodes.append(f"Work Package {len(base_nodes)+1}")

    # Include discovered folders if any, mapping to friendlier names
    folders = discover_validation_folders()
    folder_mapped = []
    friendly_map = {
        "1_Structure_Design_Change": "Structure Design Change",
        "5_Permit_Amendement": "Permit Amendments",
        "6_Critical_Inspection": "Critical Inspection"
    }
    for f in folders:
        folder_mapped.append(friendly_map.get(f, f))

    # Merge and unique, keep order preference for base list
    node_names = []
    seen = set()
    for n in base_nodes + folder_mapped:
        if n not in seen and len(node_names) < 100:
            node_names.append(n)
            seen.add(n)

    # Create fake doc/ref counts for visuals
    rng = random.Random(42)
    node_infos = [{
        'name': n,
        'num_documents': rng.randint(1, 12),
        'num_references': rng.randint(0, 8)
    } for n in node_names]

    total_docs = sum(i['num_documents'] for i in node_infos)
    total_refs = sum(i['num_references'] for i in node_infos)

    m1, m2, m3, m4 = st.columns(4)
    m1.metric("Nodes", len(node_infos))
    m2.metric("Documents", total_docs)
    m3.metric("References", total_refs)
    m4.metric("Last Activity", st.session_state.network_last_activity or "—")

    st.markdown("---")

    # Build graph: central program with edges to each node
    program_name = "Airport Development"
    G = nx.Graph()
    G.add_node(program_name, type="program")
    for info in node_infos:
        node_name = info['name']
        G.add_node(
            node_name,
            type="node",
            documents=info.get('num_documents', 0),
            references=info.get('num_references', 0),
        )
        G.add_edge(program_name, node_name)

    # Light, aesthetic cross-links
    if len(node_infos) >= 2:
        for i in range(len(node_infos) - 1):
            if random.random() > 0.5:
                G.add_edge(node_infos[i]['name'], node_infos[i + 1]['name'])

    pos = nx.spring_layout(G, seed=42, k=1.0, iterations=100)
    # Force program node to center
    pos[program_name] = (0.0, 0.0)

    # Helper to build the figure, with optional highlight ring for a node
    permit_node_name = "Permit Amendments"
    def build_project_figure(highlight_node: Optional[str] = None) -> go.Figure:
        # Edges
        edge_x, edge_y = [], []
        for u, v in G.edges():
            x0, y0 = pos[u]
            x1, y1 = pos[v]
            edge_x += [x0, x1, None]
            edge_y += [y0, y1, None]
        edge_trace_local = go.Scatter(
            x=edge_x, y=edge_y,
            line=dict(width=1, color="#9aa0a6"),
            hoverinfo='none',
            mode='lines'
        )
        # Nodes
        node_x, node_y, node_size, node_color, node_labels = [], [], [], [], []
        for n, data in G.nodes(data=True):
            x, y = pos[n]
            node_x.append(x)
            node_y.append(y)
            if data.get('type') == 'program':
                size = 40
                color = "#6a1b9a"  # purple
            else:
                size = 16
                color = "#34a853"  # green
            node_labels.append(n)
            node_size.append(size)
            node_color.append(color)
        node_trace_local = go.Scatter(
            x=node_x, y=node_y,
            mode='markers+text',
            hoverinfo='text',
            text=node_labels,
            textposition="top center",
            marker=dict(
                showscale=False,
                color=node_color,
                size=node_size,
                line_width=2,
                line_color="#ffffff"
            )
        )
        fig_local = go.Figure(data=[edge_trace_local, node_trace_local])
        fig_local.update_layout(
            showlegend=False,
            hovermode='closest',
            margin=dict(b=20, l=20, r=20, t=20),
            xaxis=dict(showgrid=False, zeroline=False, showticklabels=False),
            yaxis=dict(showgrid=False, zeroline=False, showticklabels=False),
            plot_bgcolor="white",
            paper_bgcolor="white",
        )
        # Base green rings
        shapes_local = []
        for n, data in G.nodes(data=True):
            if data.get('type') == 'node':
                x, y = pos[n]
                r = 0.08
                shapes_local.append(dict(
                    type="circle",
                    xref="x", yref="y",
                    x0=x - r, y0=y - r, x1=x + r, y1=y + r,
                    line=dict(color="rgba(52,168,83,0.4)", width=2),
                    fillcolor="rgba(0,0,0,0)"
                ))
        # Permit Amendments red glow + hover + red label
        if permit_node_name in pos:
            px, py = pos[permit_node_name]
            r_red = 0.12
            shapes_local.append(dict(
                type="circle",
                xref="x", yref="y",
                x0=px - r_red, y0=py - r_red, x1=px + r_red, y1=py + r_red,
                line=dict(color="rgba(234,67,53,0.75)", width=4),
                fillcolor="rgba(234,67,53,0.08)"
            ))
            conflict_summary = (
                "Conflict: Remaining clashes vs. statement of no remaining clashes\n"
                "Between: Passages 2 and 9\n"
                "Reason: Passage 2 notes 2 noncritical ductwork clashes remain, while Passage 9 says "
                "no clashes remain that affect foundation start. Likely an ambiguity—clarify that the "
                "remaining clashes are unrelated to foundation construction."
            )
            fig_local.add_trace(go.Scatter(
                x=[px], y=[py],
                mode="markers",
                marker=dict(size=30, color="rgba(234,67,53,0.001)"),
                hovertemplate=f"<b>{permit_node_name}</b><br>{conflict_summary}<extra></extra>"
            ))
            fig_local.add_trace(go.Scatter(
                x=[px], y=[py],
                mode="text",
                text=[permit_node_name],
                textposition="top center",
                textfont=dict(color="red", size=14),
                hoverinfo="skip",
                showlegend=False
            ))
        # Temporary highlight ring
        if highlight_node and highlight_node in pos:
            hx, hy = pos[highlight_node]
            r_h = 0.14
            shapes_local.append(dict(
                type="circle",
                xref="x", yref="y",
                x0=hx - r_h, y0=hy - r_h, x1=hx + r_h, y1=hy + r_h,
                line=dict(color="#00c853", width=5),
                fillcolor="rgba(0,0,0,0)"
            ))
        fig_local.update_layout(shapes=shapes_local)
        return fig_local
    left, right = st.columns([2, 1])
    with left:
        st.subheader("Project Map")
        map_placeholder = st.empty()
        # Unique key sequencing for map renders
        if 'map_render_seq' not in st.session_state:
            st.session_state.map_render_seq = 0
        def render_map(fig_obj: go.Figure):
            st.session_state.map_render_seq += 1
            map_placeholder.plotly_chart(
                fig_obj,
                use_container_width=True,
                config={"displayModeBar": False},
                key=f"project_map_{st.session_state.map_render_seq}"
            )
        # Initial render
        render_map(build_project_figure())
        # Flags box under the map
        st.subheader("Flags")
        st.error("Permit Amendments: Potential ambiguity about remaining clashes vs. statement of no remaining clashes. Clarify that any remaining clashes are unrelated to foundation construction start.")
    with right:
        st.subheader("Real-time Validation Log")

        def append_log(event_type: str, node_name: str, detail: str, status: str, confidence: float):
            st.session_state.network_logs.append({
                "time": datetime.now().strftime("%H:%M:%S"),
                "event": event_type,
                "node": node_name,
                "detail": detail,
                "status": status,
                "confidence": confidence
            })
            st.session_state.network_last_activity = datetime.now().strftime("%H:%M")

        # Initialize live update timer (new entry every 2 seconds)
        if 'next_log_time' not in st.session_state:
            st.session_state.next_log_time = time.time() + 2
        if 'highlight_node' not in st.session_state:
            st.session_state.highlight_node = None
        if 'highlight_until' not in st.session_state:
            st.session_state.highlight_until = 0

        # Table placeholder (updates without reloading the page)
        table_placeholder = st.empty()

        # Ensure table renders at least once
        df_logs_initial = pd.DataFrame(reversed(st.session_state.network_logs[-200:])) if st.session_state.network_logs else pd.DataFrame(columns=["time","event","node","detail","status","confidence"])
        table_placeholder.dataframe(df_logs_initial, use_container_width=True, hide_index=True, height=420)

        # Lightweight live loop: append only when timer elapses, then refresh table
        loop_end_time = time.time() + 600  # run updates for ~10 minutes
        while time.time() < loop_end_time:
            now = time.time()
            if now >= st.session_state.next_log_time and node_infos:
                node = random.choice(node_names)
                append_log(
                    "Validation",
                    node,
                    f"Automatic validation sweep: {random.randint(6,14)} facts checked",
                    "Accepted",
                    round(random.uniform(0.85, 0.98), 2)
                )
                st.session_state.next_log_time = now + 2
                # Trigger highlight for this node for 2 seconds
                st.session_state.highlight_node = node
                st.session_state.highlight_until = now + 2
                # Render highlighted map once at trigger time
                render_map(build_project_figure(st.session_state.highlight_node))

                # Re-render table with newest entry
                df_logs = pd.DataFrame(reversed(st.session_state.network_logs[-200:]))
                table_placeholder.dataframe(df_logs, use_container_width=True, hide_index=True, height=420)
            # Update map highlight state (render only on state transitions)
            if st.session_state.highlight_node and now < st.session_state.highlight_until:
                # Do not re-render continuously while active; render occurred on trigger
                pass
            elif st.session_state.highlight_node and now >= st.session_state.highlight_until:
                # Highlight period ended: revert to base map once
                st.session_state.highlight_node = None
                render_map(build_project_figure())
            time.sleep(0.1)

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
        "Dashboard",
        "Validation",
        "Results",
        "Query",
        "Files",
        "Project Map"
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
    with tabs[5]:
        render_network_tab()


if __name__ == "__main__":
    main()
