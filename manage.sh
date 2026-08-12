#!/bin/bash

# Check if jq is installed
if ! command -v jq &> /dev/null; then
    echo "Error: jq is required to parse JSON. Please install jq."
    exit 1
fi

# Load scripts from scripts.json
load_scripts() {
    if [[ ! -f scripts.json ]]; then
        echo "Error: scripts.json not found"
        exit 1
    fi

    jq -r '.scripts | keys[]' scripts.json 2>/dev/null
    if [[ $? -ne 0 ]]; then
        echo "Error: Invalid JSON in scripts.json"
        exit 1
    fi
}

# Resolve script command by replacing aliases with their commands
resolve_script() {
    local script_name="$1"
    local command=$(jq -r ".scripts.\"$script_name\"" scripts.json 2>/dev/null)

    if [[ "$command" == "null" ]]; then
        echo "Error: Script '$script_name' not found in scripts.json"
        exit 1
    fi

    # Replace all script aliases in the command with their resolved commands
    local resolved_command="$command"
    local max_iterations=10  # Prevent infinite loops
    local iteration=0

    while [[ $iteration -lt $max_iterations ]]; do
        local found_alias=false
        # Get all script names
        while IFS= read -r alias; do
            # Check if the alias exists in the command and is not the script_name
            if [[ "$resolved_command" =~ (^|[[:space:]])"$alias"($|[[:space:]]) && "$alias" != "$script_name" ]]; then
                local alias_command=$(jq -r ".scripts.\"$alias\"" scripts.json)
                if [[ "$alias_command" == "null" ]]; then
                    echo "Error: Referenced script '$alias' not found"
                    exit 1
                fi
                # Replace the alias with its command
                resolved_command="${resolved_command//$alias/$alias_command}"
                found_alias=true
            fi
        done < <(load_scripts)
        
        # If no aliases were found, break the loop
        if [[ "$found_alias" == false ]]; then
            break
        fi
        ((iteration++))
    done

    if [[ $iteration -eq $max_iterations ]]; then
        echo "Error: Possible circular reference detected in script '$script_name'"
        exit 1
    fi

    echo "$resolved_command"
}

# Run a specific script with additional arguments
run_script() {
    local script_name="$1"
    shift  # Remove script_name from arguments
    local args=("$@")  # Capture remaining arguments
    local resolved_command=$(resolve_script "$script_name")

    # Append arguments to the resolved command
    if [[ ${#args[@]} -gt 0 ]]; then
        resolved_command="$resolved_command ${args[*]}"
    fi

    echo "Running script: $script_name"
    echo "Command: $resolved_command"
    eval "$resolved_command"
    if [[ $? -ne 0 ]]; then
        echo "Error: Script '$script_name' failed"
        exit 1
    fi
}

# List all available scripts
list_scripts() {
    echo "Available scripts:"
    while IFS= read -r script; do
        local command=$(jq -r ".scripts.\"$script\"" scripts.json)
        echo "  $script: $command"
    done < <(load_scripts)
}

# Main logic
main() {
    if [[ $# -eq 0 ]]; then
        echo "Usage: $0 <script-name> [args...] | list"
        list_scripts
        exit 0
    fi

    case "$1" in
        list)
            list_scripts
            ;;
        *)
            run_script "$@"
            ;;
    esac
}

main "$@"