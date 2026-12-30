import json
import unittest
from pathlib import Path

from jsonschema import Draft202012Validator
from scripts.workflow_selection import (
    WORKFLOW_INSTRUCTION_PATHS,
    validate_intent_workflow_integrity,
)

ROOT = Path(__file__).resolve().parents[1]
SCHEMA = json.loads(
    (ROOT / "schemas/shared-context.schema.json").read_text(encoding="utf-8")
)
NOW = "2026-12-29T11:00:00Z"


def make_run(
    name="research_technical",
    role="primary",
    load_status="loaded",
    execution_status="completed",
):
    return {
        "workflow_name": name,
        "role": role,
        "instruction_reference": WORKFLOW_INSTRUCTION_PATHS[name],
        "instruction_load_status": load_status,
        "instruction_load_evidence": (
            ["load-event-1"] if load_status == "loaded" else []
        ),
        "execution_status": execution_status,
        "execution_evidence": (
            ["execution-event-1"] if execution_status in {
                "in_progress", "completed", "partially_completed", "failed", "blocked"
            } else []
        ),
    }


def make_context():
    return {
        "request": {
            "clarification_required": False,
            "clarification_questions": [],
        },
        "intent": {
            "user_objective": "Understand a research paper.",
            "document_topic": "Technical research",
            "intent_confidence": "high",
            "clarification_required": False,
            "clarification_reason": None,
            "clarification_response": None,
        },
        "workflow": {
            "primary_workflow": "research_technical",
            "supporting_workflows": [],
            "selection_reason": "The user requests technical understanding.",
            "selection_confidence": "high",
            "selection_status": "selected",
            "workflow_instructions_reference": WORKFLOW_INSTRUCTION_PATHS["research_technical"],
            "workflow_runs": [make_run()],
        },
    }


class TestWorkflowSelection(unittest.TestCase):
    def test_valid_selected_workflow(self):
        self.assertEqual(validate_intent_workflow_integrity(make_context()), [])

    def test_all_workflow_instruction_paths_exist(self):
        self.assertEqual(len(WORKFLOW_INSTRUCTION_PATHS), 10)
        for name, relative_path in WORKFLOW_INSTRUCTION_PATHS.items():
            with self.subTest(workflow=name):
                self.assertTrue((ROOT / relative_path).is_file())

    def test_primary_instruction_reference_must_be_canonical(self):
        context = make_context()
        context["workflow"]["workflow_instructions_reference"] = (
            "workflows/research_technical.md"
        )
        self.assertTrue(validate_intent_workflow_integrity(context))

    def test_supporting_instruction_reference_must_be_canonical(self):
        context = make_context()
        context["workflow"]["supporting_workflows"] = ["general"]
        context["workflow"]["workflow_runs"].append(
            make_run("general", "supporting")
        )
        self.assertEqual(validate_intent_workflow_integrity(context), [])

        context["workflow"]["workflow_runs"][1]["instruction_reference"] = (
            "workflows/general.txt"
        )
        self.assertTrue(validate_intent_workflow_integrity(context))

    def test_low_intent_confidence_requires_clarification_in_schema(self):
        definition = {
            "$schema": SCHEMA["$schema"],
            "$ref": "#/$defs/intent",
            "$defs": SCHEMA["$defs"],
        }
        validator = Draft202012Validator(definition)
        intent = make_context()["intent"]
        intent["intent_confidence"] = "low"
        self.assertFalse(validator.is_valid(intent))

    def test_low_intent_confidence_requires_clarification_in_integrity_check(self):
        context = make_context()
        context["intent"]["intent_confidence"] = "low"
        self.assertTrue(validate_intent_workflow_integrity(context))

    def test_low_workflow_confidence_cannot_be_selected(self):
        definition = {
            "$schema": SCHEMA["$schema"],
            "$ref": "#/$defs/workflow",
            "$defs": SCHEMA["$defs"],
        }
        validator = Draft202012Validator(definition)
        workflow = make_context()["workflow"]
        workflow["selection_confidence"] = "low"
        self.assertFalse(validator.is_valid(workflow))

    def test_selected_workflow_requires_selection_reason(self):
        context = make_context()
        context["workflow"]["selection_reason"] = None
        self.assertTrue(validate_intent_workflow_integrity(context))

    def test_primary_cannot_also_be_supporting(self):
        context = make_context()
        context["workflow"]["supporting_workflows"] = ["research_technical"]
        context["workflow"]["workflow_runs"].append(
            make_run("research_technical", "supporting")
        )
        self.assertTrue(validate_intent_workflow_integrity(context))

    def test_selected_workflow_requires_primary_run_record(self):
        context = make_context()
        context["workflow"]["workflow_runs"] = []
        self.assertTrue(validate_intent_workflow_integrity(context))

    def test_supporting_run_must_match_selected_supporting_workflow(self):
        context = make_context()
        context["workflow"]["supporting_workflows"] = ["general"]
        context["workflow"]["workflow_runs"].append(
            make_run("presentation", "supporting")
        )
        self.assertTrue(validate_intent_workflow_integrity(context))

    def test_instruction_load_and_execution_are_independent(self):
        definition = {
            "$schema": SCHEMA["$schema"],
            "$ref": "#/$defs/workflowExecutionRecord",
            "$defs": SCHEMA["$defs"],
        }
        validator = Draft202012Validator(definition)
        run = make_run(execution_status="not_executed")
        run["execution_evidence"] = []
        self.assertTrue(validator.is_valid(run))

    def test_loaded_instructions_require_load_evidence(self):
        definition = {
            "$schema": SCHEMA["$schema"],
            "$ref": "#/$defs/workflowExecutionRecord",
            "$defs": SCHEMA["$defs"],
        }
        validator = Draft202012Validator(definition)
        run = make_run()
        run["instruction_load_evidence"] = []
        self.assertFalse(validator.is_valid(run))

    def test_completed_execution_requires_execution_evidence(self):
        definition = {
            "$schema": SCHEMA["$schema"],
            "$ref": "#/$defs/workflowExecutionRecord",
            "$defs": SCHEMA["$defs"],
        }
        validator = Draft202012Validator(definition)
        run = make_run()
        run["execution_evidence"] = []
        self.assertFalse(validator.is_valid(run))

    def test_execution_cannot_be_claimed_without_loaded_instructions(self):
        context = make_context()
        run = context["workflow"]["workflow_runs"][0]
        run["instruction_load_status"] = "unavailable"
        run["instruction_load_evidence"] = []
        self.assertTrue(validate_intent_workflow_integrity(context))

    def test_clarification_state_does_not_claim_a_final_selection(self):
        context = make_context()
        context["request"] = {
            "clarification_required": True,
            "clarification_questions": ["Which analysis do you need?"],
        }
        context["workflow"].update({
            "primary_workflow": None,
            "supporting_workflows": [],
            "selection_reason": "Two workflows remain plausible.",
            "selection_confidence": "low",
            "selection_status": "clarification_required",
            "workflow_runs": [],
        })
        context["intent"]["intent_confidence"] = "high"
        self.assertEqual(validate_intent_workflow_integrity(context), [])

    def test_clarification_requires_reason_in_schema(self):
        definition = {
            "$schema": SCHEMA["$schema"],
            "$ref": "#/$defs/intent",
            "$defs": SCHEMA["$defs"],
        }
        validator = Draft202012Validator(definition)
        intent = make_context()["intent"]
        intent["clarification_required"] = True
        intent["clarification_reason"] = None
        self.assertFalse(validator.is_valid(intent))


if __name__ == "__main__":
    unittest.main()
