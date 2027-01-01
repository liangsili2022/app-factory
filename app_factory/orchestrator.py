"""App Factory Pipeline Orchestrator."""

import json
import os
import sys
import time
from typing import Dict, List
from app_factory.gates.gate1_architecture import run_gate1
from app_factory.gates.gate2_implementation import run_gate2
from app_factory.gates.gate3_review import run_gate3
from app_factory.gates.gate4_shipping import run_gate4


class PipelineOrchestrator:
    """Manages the 4-Gate Lifecycle for a project directory."""

    def __init__(self, project_dir: str):
        self.project_dir = os.path.abspath(project_dir)
        self.state_file = os.path.join(self.project_dir, ".app-factory-state.json")

    def load_state(self) -> Dict:
        """Load persistent pipeline state. A corrupt file is moved aside, not deleted."""
        if os.path.isfile(self.state_file):
            try:
                with open(self.state_file, "r", encoding="utf-8") as handle:
                    data = json.load(handle)
                if isinstance(data, dict):
                    data.setdefault("current_gate", 1)
                    data.setdefault("gate_history", {})
                    return data
            except (OSError, json.JSONDecodeError):
                backup = self.state_file + ".bak"
                try:
                    os.replace(self.state_file, backup)
                except OSError:
                    pass
                print(
                    f"Warning: could not read {self.state_file}; moved it aside and started fresh.",
                    file=sys.stderr,
                )
        return {
            "current_gate": 1,
            "gate_history": {},
            "created_at": time.time(),
            "updated_at": time.time(),
        }

    def save_state(self, state: Dict) -> None:
        """Save persistent pipeline state. Missing project directories are not created."""
        if not os.path.isdir(self.project_dir):
            return
        state["updated_at"] = time.time()
        with open(self.state_file, "w", encoding="utf-8") as handle:
            json.dump(state, handle, indent=2)

    def _record(self, result: Dict) -> None:
        """Remember one gate result. A failure clears a previous completed flag."""
        if not os.path.isdir(self.project_dir):
            return
        state = self.load_state()
        history = state.setdefault("gate_history", {})
        history[str(result["gate"])] = {
            "passed": result["passed"],
            "timestamp": result["timestamp"],
        }
        if not result["passed"]:
            state["current_gate"] = result["gate"]
            state["completed"] = False
        else:
            try:
                current = int(state.get("current_gate") or 1)
            except (TypeError, ValueError):
                current = 1
            if result["gate"] == current and current < 4:
                state["current_gate"] = current + 1
        self.save_state(state)

    def verify_gate(self, gate_num: int, **kwargs) -> Dict:
        """Run verification for a specific gate (1 to 4)."""
        if gate_num == 1:
            passed, errors = run_gate1(self.project_dir)
            name = "Gate 1: Architecture & PRD"
        elif gate_num == 2:
            test_cmd = kwargs.get("test_cmd", "pytest")
            passed, errors = run_gate2(self.project_dir, test_cmd=test_cmd)
            name = "Gate 2: Implementation & TDD"
        elif gate_num == 3:
            passed, errors = run_gate3(self.project_dir)
            name = "Gate 3: Security & Code Review"
        elif gate_num == 4:
            build_cmd = kwargs.get("build_cmd")
            passed, errors = run_gate4(self.project_dir, build_cmd=build_cmd)
            name = "Gate 4: Native Shipping & Compilation"
        else:
            raise ValueError(f"Invalid gate number: {gate_num}")

        result = {
            "gate": gate_num,
            "name": name,
            "passed": passed,
            "errors": errors,
            "timestamp": time.time(),
        }
        self._record(result)
        return result

    def run_all_gates(self, **kwargs) -> List[Dict]:
        """Run all 4 gates sequentially until one fails or all pass."""
        if os.path.isdir(self.project_dir):
            state = self.load_state()
            state["completed"] = False
            self.save_state(state)

        results = []
        for gate_num in range(1, 5):
            result = self.verify_gate(gate_num, **kwargs)
            results.append(result)
            if not result["passed"]:
                return results

        if os.path.isdir(self.project_dir):
            state = self.load_state()
            state["completed"] = True
            state["current_gate"] = 4
            self.save_state(state)
        return results
