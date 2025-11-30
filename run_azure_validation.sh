#!/bin/bash
# Azure Contract Validation Runner
# Usage:
#   ./run_azure_validation.sh                          # Validate all facts
#   ./run_azure_validation.sh --facts FACT_001         # Validate specific fact
#   ./run_azure_validation.sh --list-facts             # List available facts

# Activate virtual environment
cd "/Users/shuojiafu/Desktop/Validation Agent"
source venv/bin/activate

# Default folder
FOLDER="1_Structure_Design_Change"

echo "Azure Contract Validation System"
echo "================================================"
echo ""

# Run validation with all arguments passed through
python contract_validator_azure.py "$FOLDER" "$@"

echo ""
echo "Done!"
