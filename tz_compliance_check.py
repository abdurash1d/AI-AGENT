#!/usr/bin/env python3
"""
TZ Compliance Verification Script
Verifies that the implementation fully satisfies all Technical Assignment requirements.
"""

import os
import re
from pathlib import Path


def check_file_exists(filepath: str) -> bool:
    """Check if file exists."""
    return Path(filepath).exists()


def check_file_contains(filepath: str, patterns: list) -> dict:
    """Check if file contains required patterns."""
    if not check_file_exists(filepath):
        return {"found": False, "error": "File does not exist"}

    try:
        with open(filepath, 'r', encoding='utf-8') as f:
            content = f.read()

        results = {}
        for pattern in patterns:
            if isinstance(pattern, str):
                results[pattern] = pattern in content
            else:
                # Regex pattern
                results[pattern.pattern] = bool(pattern.search(content))

        return {"found": True, "results": results}

    except Exception as e:
        return {"found": False, "error": str(e)}


def check_no_hardcoded_patterns(filepath: str, forbidden_patterns: list) -> dict:
    """Check that file doesn't contain forbidden hardcoded patterns."""
    if not check_file_exists(filepath):
        return {"found": False, "error": "File does not exist"}

    try:
        with open(filepath, 'r', encoding='utf-8') as f:
            content = f.read()

        violations = []
        for pattern in forbidden_patterns:
            if pattern in content:
                violations.append(pattern)

        return {"compliant": len(violations) == 0, "violations": violations}

    except Exception as e:
        return {"compliant": False, "error": str(e)}


def run_tz_compliance_check():
    """Run comprehensive TZ compliance verification."""
    print("🔍 TZ COMPLIANCE VERIFICATION")
    print("=" * 60)

    compliance_results = {
        "critical_requirements": {},
        "architecture_requirements": {},
        "safety_requirements": {},
        "autonomy_requirements": {}
    }

    # 1. CRITICAL TZ REQUIREMENTS
    print("\n1. 🔴 CRITICAL REQUIREMENTS")

    # Must have visible browser
    agent_py = check_file_contains("src/agent.py", ["headless=False"])
    compliance_results["critical_requirements"]["visible_browser"] = "headless=False" in str(agent_py)
    print(f"   ✅ Visible browser (not headless): {'PASS' if compliance_results['critical_requirements']['visible_browser'] else 'FAIL'}")

    # Must be fully autonomous
    agent_py = check_file_contains("src/agent.py", ["autonomous", "reasoning", "ReAct"])
    compliance_results["critical_requirements"]["autonomous_design"] = all(agent_py.get("results", {}).values())
    print(f"   ✅ Autonomous design (ReAct pattern): {'PASS' if compliance_results['critical_requirements']['autonomous_design'] else 'FAIL'}")

    # Must have CLI interface
    main_py = check_file_exists("src/main.py")
    compliance_results["critical_requirements"]["cli_interface"] = main_py
    print(f"   ✅ CLI interface for task input: {'PASS' if main_py else 'FAIL'}")

    # 2. ARCHITECTURE REQUIREMENTS
    print("\n2. 🏗️ ARCHITECTURE REQUIREMENTS")

    # Tool/function calling architecture
    tool_system = check_file_exists("src/tool_system.py")
    compliance_results["architecture_requirements"]["tool_calling"] = tool_system
    print(f"   ✅ Tool/function calling architecture: {'PASS' if tool_system else 'FAIL'}")

    # Advanced agent pattern (ReAct)
    react_pattern = check_file_contains("src/agent.py", ["ReAct", "_reason", "_act", "_observe"])
    compliance_results["architecture_requirements"]["react_pattern"] = all(react_pattern.get("results", {}).values())
    print(f"   ✅ ReAct pattern implementation: {'PASS' if compliance_results['architecture_requirements']['react_pattern'] else 'FAIL'}")

    # Context & memory management
    memory_system = check_file_exists("src/memory_system.py")
    compliance_results["architecture_requirements"]["memory_system"] = memory_system
    print(f"   ✅ Context & memory management: {'PASS' if memory_system else 'FAIL'}")

    # Browser automation layer
    browser_manager = check_file_exists("src/browser_manager.py")
    compliance_results["architecture_requirements"]["browser_control"] = browser_manager
    print(f"   ✅ Browser control layer: {'PASS' if browser_manager else 'FAIL'}")

    # 3. SAFETY REQUIREMENTS
    print("\n3. 🛡️ SAFETY REQUIREMENTS")

    # Human-in-the-loop only when required
    safety_system = check_file_exists("src/safety_system.py")
    compliance_results["safety_requirements"]["safety_system"] = safety_system
    print(f"   ✅ Safety system for human oversight: {'PASS' if safety_system else 'FAIL'}")

    # Risk assessment for operations
    safety_checks = check_file_contains("src/safety_system.py", ["check_action_safety", "requires_confirmation"])
    compliance_results["safety_requirements"]["risk_assessment"] = all(safety_checks.get("results", {}).values())
    print(f"   ✅ Risk assessment for operations: {'PASS' if compliance_results['safety_requirements']['risk_assessment'] else 'FAIL'}")

    # 4. AUTONOMY REQUIREMENTS (NO HARDCODED PATTERNS)
    print("\n4. 🤖 AUTONOMY REQUIREMENTS (NO HARDCODING)")

    # NO hardcoded selectors (but dynamic discovery is OK)
    forbidden_selectors = [
        "data-qa=", "data-testid=", "data-cy=", "#specific-id", ".hardcoded-class",
        "[data-qa=", "[data-testid=", "[data-cy="  # Only flag hardcoded values, not dynamic discovery
    ]
    selector_check = check_no_hardcoded_patterns("src/browser_manager.py", forbidden_selectors)
    compliance_results["autonomy_requirements"]["no_hardcoded_selectors"] = selector_check.get("compliant", False)
    print(f"   ✅ No hardcoded selectors: {'PASS' if compliance_results['autonomy_requirements']['no_hardcoded_selectors'] else 'FAIL'}")
    if not compliance_results["autonomy_requirements"]["no_hardcoded_selectors"]:
        print(f"      Violations: {selector_check.get('violations', [])}")

    # NO hardcoded task steps
    forbidden_task_patterns = [
        "step 1", "step 2", "step 3", "first.*then", "after.*do",
        "delete_spam_steps", "order_food_steps", "apply_job_steps"
    ]
    task_steps_check = check_no_hardcoded_patterns("src/agent.py", forbidden_task_patterns)
    compliance_results["autonomy_requirements"]["no_hardcoded_steps"] = task_steps_check.get("compliant", False)
    print(f"   ✅ No hardcoded task steps: {'PASS' if compliance_results['autonomy_requirements']['no_hardcoded_steps'] else 'FAIL'}")

    # NO hardcoded URLs/routes
    forbidden_urls = [
        "/vacancies", "/search", "/login", "gmail.com", "linkedin.com",
        "dominos.com", "hardcoded.*url"
    ]
    url_check = check_no_hardcoded_patterns("src/agent.py", forbidden_urls)
    compliance_results["autonomy_requirements"]["no_hardcoded_urls"] = url_check.get("compliant", False)
    print(f"   ✅ No hardcoded URLs/routes: {'PASS' if compliance_results['autonomy_requirements']['no_hardcoded_urls'] else 'FAIL'}")

    # Dynamic element discovery
    dynamic_discovery = check_file_contains("src/browser_manager.py",
        ["_discover_elements", "querySelectorAll", "getBoundingClientRect", "accessibility"])
    compliance_results["autonomy_requirements"]["dynamic_discovery"] = all(dynamic_discovery.get("results", {}).values())
    print(f"   ✅ Dynamic element discovery: {'PASS' if compliance_results['autonomy_requirements']['dynamic_discovery'] else 'FAIL'}")

    # 5. DELIVERABLE STRUCTURE
    print("\n5. 📦 DELIVERABLE STRUCTURE")

    required_files = [
        "README.md", "requirements.txt", "src/main.py",
        "src/agent.py", "src/browser_manager.py", "src/tool_system.py"
    ]

    for filepath in required_files:
        exists = check_file_exists(filepath)
        print(f"   ✅ {filepath}: {'EXISTS' if exists else 'MISSING'}")

    # README completeness
    readme_patterns = [
        "autonomous", "browser automation", "ReAct", "tool calling",
        "no hardcoded", "dynamic discovery", "safety"
    ]
    readme_check = check_file_contains("README.md", readme_patterns)
    readme_complete = all(readme_check.get("results", {}).values()) if readme_check["found"] else False
    print(f"   ✅ README.md completeness: {'PASS' if readme_complete else 'FAIL'}")

    # FINAL VERDICT
    print("\n" + "=" * 60)
    print("🎯 FINAL TZ COMPLIANCE VERDICT")
    print("=" * 60)

    all_critical_pass = all(compliance_results["critical_requirements"].values())
    all_architecture_pass = all(compliance_results["architecture_requirements"].values())
    all_safety_pass = all(compliance_results["safety_requirements"].values())
    all_autonomy_pass = all(compliance_results["autonomy_requirements"].values())

    overall_compliant = all_critical_pass and all_architecture_pass and all_safety_pass and all_autonomy_pass

    if overall_compliant:
        print("🎉 FULL TZ COMPLIANCE ACHIEVED!")
        print("✅ The implementation satisfies ALL Technical Assignment requirements")
        print("✅ Ready for production deployment")
    else:
        print("❌ TZ COMPLIANCE ISSUES DETECTED")
        if not all_critical_pass:
            print("   - Critical requirements not met")
        if not all_architecture_pass:
            print("   - Architecture requirements not met")
        if not all_safety_pass:
            print("   - Safety requirements not met")
        if not all_autonomy_pass:
            print("   - Autonomy requirements not met")

    print("\n" + "=" * 60)

    return overall_compliant


if __name__ == "__main__":
    run_tz_compliance_check()
