"""Intent and workflow selection integrity checks."""

from collections.abc import Mapping
from pathlib import Path
from typing import Any


WORKFLOW_INSTRUCTION_PATHS = {
    "student_opportunity": "workflows/student-opportunity.md",
    "resume_career": "workflows/resume-career.md",
    "research_technical": "workflows/research-technical.md",
    "education_study": "workflows/education-study.md",
    "financial_business": "workflows/financial-business.md",
    "legal_agreements": "workflows/legal-agreements.md",
    "privacy_terms": "workflows/privacy-terms.md",
    "data_spreadsheet": "workflows/data-spreadsheet.md",
    "presentation": "workflows/presentation.md",
    "general": "workflows/general.md",
}

WORKFLOW_NAMES = set(WORKFLOW_INSTRUCTION_PATHS)
PACKAGE_ROOT = Path(__file__).resolve().parents[1]

EXECUTION_ATTEMPTED = {
    "in_progress", "completed", "partially_completed", "failed", "blocked"
}


def validate_intent_workflow_integrity(
    context: Mapping[str, Any]
) -> list[str]:
    """Validate clarification, selection, loading, and execution consistency."""
    errors: list[str] = []

    request = context.get("request", {})
    intent = context.get("intent", {})
    workflow = context.get("workflow", {})

    confidence = intent.get("intent_confidence")
    intent_needs_clarification = intent.get("clarification_required") is True

    if confidence == "low" and not intent_needs_clarification:
        errors.append("Low-confidence intent requires clarification.")

    if intent_needs_clarification and not str(
        intent.get("clarification_reason") or ""
    ).strip():
        errors.append("Intent clarification requires a reason.")

    selection_status = workflow.get("selection_status")
    selection_confidence = workflow.get("selection_confidence")
    primary = workflow.get("primary_workflow")
    supporting = workflow.get("supporting_workflows", [])
    runs = workflow.get("workflow_runs", [])

    if selection_confidence == "low" and selection_status != "clarification_required":
        errors.append("Low-confidence workflow selection requires clarification.")

    if primary and primary not in WORKFLOW_NAMES:
        errors.append(f"Unknown primary workflow: {primary}.")

    if not isinstance(supporting, list) or len(supporting) > 1:
        errors.append("Supporting workflows must contain zero or one item.")
        supporting = []

    if primary and primary in supporting:
        errors.append("Primary workflow cannot also be a supporting workflow.")

    if any(item not in WORKFLOW_NAMES for item in supporting):
        errors.append("Supporting workflow contains an unknown workflow name.")

    clarification_needed = (
        intent_needs_clarification
        or selection_status == "clarification_required"
    )

    if clarification_needed:
        if request.get("clarification_required") is not True:
            errors.append(
                "Intent/workflow clarification must be reflected in request state."
            )
        if not request.get("clarification_questions"):
            errors.append(
                "A clarification request must contain at least one question."
            )

    if selection_status == "selected":
        if not primary:
            errors.append("Selected workflow requires a primary workflow.")
        if not str(workflow.get("selection_reason") or "").strip():
            errors.append("Selected workflow requires a selection reason.")

        if not isinstance(runs, list):
            errors.append("workflow_runs must be an array.")
            runs = []

        primary_runs = [
            run for run in runs
            if isinstance(run, Mapping) and run.get("role") == "primary"
        ]
        if len(primary_runs) != 1:
            errors.append("Selected workflow requires exactly one primary run record.")
        elif primary_runs[0].get("workflow_name") != primary:
            errors.append("Primary workflow run does not match primary_workflow.")

        run_names = [
            run.get("workflow_name")
            for run in runs if isinstance(run, Mapping)
        ]
        if len(run_names) != len(set(run_names)):
            errors.append("A workflow may have only one run record per selection.")

        expected_names = set(supporting)
        if primary:
            expected_names.add(primary)

        if set(run_names) != expected_names:
            errors.append(
                "Workflow run records must match the selected primary "
                "and supporting workflows."
            )

        if primary in WORKFLOW_INSTRUCTION_PATHS:
            expected_reference = WORKFLOW_INSTRUCTION_PATHS[primary]
            actual_reference = workflow.get("workflow_instructions_reference")

            if actual_reference != expected_reference:
                errors.append(
                    f"Primary workflow instruction reference must be "
                    f"{expected_reference}."
                )

            if not (PACKAGE_ROOT / expected_reference).is_file():
                errors.append(
                    f"Primary workflow instruction file does not exist: "
                    f"{expected_reference}."
                )

        for run in runs:
            if not isinstance(run, Mapping):
                errors.append("Each workflow run must be an object.")
                continue

            name = run.get("workflow_name")
            expected_role = "primary" if name == primary else "supporting"
            if run.get("role") != expected_role:
                errors.append(f"Incorrect role for workflow run {name}.")

            expected_reference = WORKFLOW_INSTRUCTION_PATHS.get(name)
            if expected_reference is not None:
                if run.get("instruction_reference") != expected_reference:
                    errors.append(
                        f"Workflow instruction reference for {name} must be "
                        f"{expected_reference}."
                    )

                if not (PACKAGE_ROOT / expected_reference).is_file():
                    errors.append(
                        f"Workflow instruction file for {name} does not exist: "
                        f"{expected_reference}."
                    )

            load_status = run.get("instruction_load_status")
            execution_status = run.get("execution_status")
            load_evidence = run.get("instruction_load_evidence", [])
            execution_evidence = run.get("execution_evidence", [])

            if load_status == "loaded" and not load_evidence:
                errors.append(f"Loaded instructions for {name} require load evidence.")

            if execution_status in EXECUTION_ATTEMPTED:
                if load_status != "loaded":
                    errors.append(
                        f"Workflow {name} cannot claim execution without loaded instructions."
                    )
                if not execution_evidence:
                    errors.append(
                        f"Workflow {name} execution requires execution evidence."
                    )

    elif selection_status == "clarification_required":
        if primary is not None:
            errors.append(
                "A workflow awaiting clarification cannot claim a final primary selection."
            )
        if supporting or runs:
            errors.append(
                "Workflow runs must not begin before required selection clarification."
            )

    return errors
