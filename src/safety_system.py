"""
Safety System for human-in-the-loop interactions.
Manages sensitive operations and user confirmations.
"""

import asyncio
import sys
from typing import Dict, Any, Optional, List
from dataclasses import dataclass
from enum import Enum

from loguru import logger


class SafetyLevel(Enum):
    LOW = "low"          # Basic operations, no human input needed
    MEDIUM = "medium"    # Potentially sensitive, ask for confirmation
    HIGH = "high"        # Critical operations, always require human input
    BLOCKED = "blocked"  # Operations that should never be automated


@dataclass
class SafetyRule:
    """Rule for determining when human intervention is required."""
    pattern: str  # What to match in action/content
    level: SafetyLevel
    reason: str
    requires_confirmation: bool


class SafetySystem:
    """
    Manages safety and human-in-the-loop interactions.
    Ensures the agent only performs safe operations autonomously.
    """

    def __init__(self):
        self.safety_rules = self._initialize_safety_rules()
        self.pending_confirmations: List[Dict[str, Any]] = []
        self.human_responses: Dict[str, Any] = {}

        logger.info("Safety system initialized")

    def _initialize_safety_rules(self) -> List[SafetyRule]:
        """Initialize safety rules for different operations."""
        return [
            # High-risk financial operations
            SafetyRule(
                pattern="purchase|buy|pay|checkout|payment",
                level=SafetyLevel.HIGH,
                reason="Financial transactions require explicit human confirmation",
                requires_confirmation=True
            ),

            # Authentication and credentials
            SafetyRule(
                pattern="password|login|signin|authenticate|credentials",
                level=SafetyLevel.HIGH,
                reason="Authentication operations require human input",
                requires_confirmation=True
            ),

            # Personal information
            SafetyRule(
                pattern="email|phone|address|personal|private|ssn|social",
                level=SafetyLevel.MEDIUM,
                reason="Operations involving personal information need verification",
                requires_confirmation=True
            ),

            # Data deletion
            SafetyRule(
                pattern="delete|remove|erase|destroy|uninstall",
                level=SafetyLevel.MEDIUM,
                reason="Data deletion operations should be confirmed",
                requires_confirmation=True
            ),

            # System-level operations
            SafetyRule(
                pattern="admin|root|system|install|uninstall|configure",
                level=SafetyLevel.HIGH,
                reason="System-level operations are restricted",
                requires_confirmation=True
            ),

            # Navigation to unknown sites
            SafetyRule(
                pattern="navigate.*http",
                level=SafetyLevel.LOW,
                reason="Basic navigation is allowed",
                requires_confirmation=False
            ),

            # Reading content
            SafetyRule(
                pattern="read|view|observe|extract",
                level=SafetyLevel.LOW,
                reason="Reading content is safe",
                requires_confirmation=False
            ),

            # Clicking and interaction
            SafetyRule(
                pattern="click|type|scroll|select",
                level=SafetyLevel.LOW,
                reason="Basic UI interactions are allowed",
                requires_confirmation=False
            ),

            # Blocked operations
            SafetyRule(
                pattern="hack|exploit|attack|malware|virus",
                level=SafetyLevel.BLOCKED,
                reason="Security violations are blocked",
                requires_confirmation=False
            )
        ]

    def check_action_safety(self, action: str, context: str = "") -> Dict[str, Any]:
        """
        Check if an action is safe to perform autonomously.

        Args:
            action: The action being considered
            context: Additional context about the action

        Returns:
            Safety assessment with required interventions
        """
        action_lower = action.lower()
        context_lower = context.lower()
        combined_text = f"{action_lower} {context_lower}"

        # Check against all safety rules
        triggered_rules = []

        for rule in self.safety_rules:
            if self._matches_pattern(combined_text, rule.pattern):
                triggered_rules.append(rule)

        if not triggered_rules:
            # No specific rules triggered, default to low safety
            return {
                "safe": True,
                "level": SafetyLevel.LOW.value,
                "requires_confirmation": False,
                "reason": "No safety concerns detected"
            }

        # Find the highest safety level triggered
        highest_level = max(triggered_rules, key=lambda r: self._safety_level_priority(r.level))

        # Check if any rule requires confirmation
        requires_confirmation = any(rule.requires_confirmation for rule in triggered_rules)

        # Check for blocked operations
        if highest_level.level == SafetyLevel.BLOCKED:
            return {
                "safe": False,
                "level": SafetyLevel.BLOCKED.value,
                "requires_confirmation": False,
                "reason": highest_level.reason,
                "blocked": True
            }

        return {
            "safe": highest_level.level != SafetyLevel.BLOCKED,
            "level": highest_level.level.value,
            "requires_confirmation": requires_confirmation,
            "reason": highest_level.reason,
            "triggered_rules": [rule.reason for rule in triggered_rules]
        }

    def _matches_pattern(self, text: str, pattern: str) -> bool:
        """Check if text matches a safety pattern."""
        import re

        try:
            # Try regex matching for patterns with special characters
            if '|' in pattern or '*' in pattern or '+' in pattern or '?' in pattern:
                return bool(re.search(pattern, text, re.IGNORECASE))
            else:
                # Simple substring match for simple patterns
                return pattern.lower() in text.lower()
        except re.error:
            # Fallback to substring match if regex fails
            return pattern.lower() in text.lower()

    def _safety_level_priority(self, level: SafetyLevel) -> int:
        """Get priority order for safety levels (higher = more restrictive)."""
        priorities = {
            SafetyLevel.LOW: 1,
            SafetyLevel.MEDIUM: 2,
            SafetyLevel.HIGH: 3,
            SafetyLevel.BLOCKED: 4
        }
        return priorities[level]

    async def request_human_input(self, prompt: str, timeout: int = 300) -> str:
        """
        Request human input for a decision or information.

        Args:
            prompt: The question or prompt for the user
            timeout: How long to wait for response (seconds)

        Returns:
            User's response
        """
        logger.info(f"Requesting human input: {prompt}")

        # Create confirmation request
        request_id = f"human_input_{len(self.pending_confirmations)}"
        confirmation = {
            "id": request_id,
            "type": "input_request",
            "prompt": prompt,
            "timestamp": asyncio.get_event_loop().time(),
            "status": "pending"
        }

        self.pending_confirmations.append(confirmation)

        # In a real implementation, this would:
        # 1. Show a UI dialog
        # 2. Send notification
        # 3. Wait for user response
        # For this demo, we'll simulate console input

        try:
            # Check if running in interactive mode
            if sys.stdin.isatty():
                print(f"\n🤖 Agent needs your input:")
                print(f"❓ {prompt}")
                print("Your response: ", end="", flush=True)

                # Create task to read input with timeout
                loop = asyncio.get_event_loop()

                def read_input():
                    try:
                        return input().strip()
                    except (EOFError, KeyboardInterrupt):
                        return "cancel"

                # Read input asynchronously
                response = await asyncio.wait_for(
                    loop.run_in_executor(None, read_input),
                    timeout=timeout
                )

                confirmation["status"] = "completed"
                confirmation["response"] = response

                logger.info(f"Human input received: {response}")
                return response

            else:
                # Non-interactive mode - simulate a safe default
                logger.warning("Non-interactive mode - providing default response")
                confirmation["status"] = "default"
                confirmation["response"] = "proceed"
                return "proceed"

        except asyncio.TimeoutError:
            logger.warning(f"Human input timeout after {timeout}s")
            confirmation["status"] = "timeout"
            confirmation["response"] = "timeout"
            return "timeout"

        except Exception as e:
            logger.error(f"Error getting human input: {e}")
            confirmation["status"] = "error"
            confirmation["response"] = "error"
            return "cancel"

    async def request_confirmation(self, action: str, details: Dict[str, Any] = None) -> bool:
        """
        Request human confirmation for a sensitive action.

        Args:
            action: Description of the action requiring confirmation
            details: Additional details about the action

        Returns:
            True if confirmed, False otherwise
        """
        details_str = ""
        if details:
            details_str = "\nDetails: " + "\n".join(f"  {k}: {v}" for k, v in details.items())

        prompt = f"""The agent wants to perform this action:
{action}{details_str}

Do you want to proceed? (yes/no): """

        response = await self.request_human_input(prompt)

        confirmed = response.lower() in ["yes", "y", "proceed", "confirm"]

        logger.info(f"Confirmation request: {action} -> {'APPROVED' if confirmed else 'DENIED'}")

        return confirmed

    def is_financial_operation(self, action: str) -> bool:
        """Check if action involves financial operations."""
        action_lower = action.lower()
        financial_keywords = ["purchase", "buy", "pay", "checkout", "payment", "price", "cost", "money"]

        return any(keyword in action_lower for keyword in financial_keywords)

    def is_personal_data_operation(self, action: str) -> bool:
        """Check if action involves personal data."""
        action_lower = action.lower()
        personal_keywords = ["email", "phone", "address", "name", "personal", "private", "data"]

        return any(keyword in action_lower for keyword in personal_keywords)

    def get_pending_confirmations(self) -> List[Dict[str, Any]]:
        """Get list of pending confirmations."""
        return [c for c in self.pending_confirmations if c["status"] == "pending"]

    def get_confirmation_history(self) -> List[Dict[str, Any]]:
        """Get history of all confirmations."""
        return self.pending_confirmations.copy()

    def approve_pending_action(self, action_id: str, approved: bool, reason: str = "") -> bool:
        """
        Approve or deny a pending action (for programmatic control).

        Args:
            action_id: ID of the pending action
            approved: Whether to approve the action
            reason: Optional reason for the decision

        Returns:
            True if action was found and updated
        """
        for confirmation in self.pending_confirmations:
            if confirmation["id"] == action_id and confirmation["status"] == "pending":
                confirmation["status"] = "completed" if approved else "denied"
                confirmation["response"] = "approved" if approved else "denied"
                confirmation["reason"] = reason

                logger.info(f"Action {action_id} {'approved' if approved else 'denied'}: {reason}")
                return True

        return False
