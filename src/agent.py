"""
Core AI Agent implementing ReAct (Reasoning + Acting) pattern for browser automation.
This agent is fully autonomous and discovers actions dynamically without hardcoded steps.
"""

import asyncio
import json
import time
from typing import Dict, List, Optional, Any, Tuple
from dataclasses import dataclass
from enum import Enum

from loguru import logger
from openai import AsyncOpenAI
from pydantic import BaseModel

try:
    # Try relative imports first (for package installation)
    from .browser_manager import BrowserManager
    from .tool_system import ToolSystem
    from .memory_system import MemorySystem
    from .safety_system import SafetySystem
except ImportError:
    # Fallback to absolute imports (for direct execution)
    from browser_manager import BrowserManager
    from tool_system import ToolSystem
    from memory_system import MemorySystem
    from safety_system import SafetySystem


class AgentState(Enum):
    IDLE = "idle"
    REASONING = "reasoning"
    ACTING = "acting"
    OBSERVING = "observing"
    REFLECTING = "reflecting"
    WAITING_HUMAN = "waiting_human"
    COMPLETED = "completed"
    FAILED = "failed"


class TaskResult(BaseModel):
    success: bool
    message: str
    data: Optional[Dict[str, Any]] = None


@dataclass
class AgentStep:
    step_number: int
    timestamp: float
    state: AgentState
    reasoning: str
    action_taken: Optional[str] = None
    observation: Optional[str] = None
    tool_result: Optional[Dict[str, Any]] = None


class AutonomousAgent:
    """
    Fully autonomous AI agent for browser automation using ReAct pattern.

    Key features:
    - No hardcoded task flows or selectors
    - Dynamic reasoning and action discovery
    - Tool-based interaction with browser
    - Context and memory management
    - Human-in-the-loop only when necessary
    """

    def __init__(self, openai_api_key: str):
        self.client = AsyncOpenAI(api_key=openai_api_key)
        self.state = AgentState.IDLE

        # Core components
        self.browser_manager = BrowserManager()
        self.tool_system = ToolSystem(self.browser_manager)
        self.memory_system = MemorySystem()
        self.safety_system = SafetySystem()

        # Task tracking
        self.current_task: Optional[str] = None
        self.task_history: List[AgentStep] = []
        self.step_counter = 0

        # Configuration
        self.max_steps = 50  # Prevent infinite loops
        self.reflection_interval = 5  # Reflect every N steps

        logger.info("Autonomous AI Agent initialized")

    async def execute_task(self, task_description: str) -> TaskResult:
        """
        Execute a complex autonomous task using ReAct pattern.

        Args:
            task_description: Natural language description of the task

        Returns:
            TaskResult with success status and summary
        """
        try:
            logger.info(f"Starting autonomous task: {task_description}")

            # Initialize task
            self.current_task = task_description
            self.state = AgentState.REASONING
            self.task_history = []
            self.step_counter = 0

            # Initialize browser
            await self.browser_manager.initialize()

            # Main ReAct loop
            while self.step_counter < self.max_steps:
                try:
                    # Check for completion
                    if await self._check_task_completion():
                        self.state = AgentState.COMPLETED
                        break

                    # ReAct cycle
                    await self._reason()
                    await self._act()
                    await self._observe()

                    # Periodic reflection
                    if self.step_counter % self.reflection_interval == 0:
                        await self._reflect()

                    # Check for stuck state
                    if await self._detect_stuck_state():
                        await self._handle_stuck_state()
                        break

                    self.step_counter += 1

                except Exception as e:
                    logger.error(f"Error in ReAct cycle: {e}")
                    await self._handle_error(e)
                    break

            # Cleanup and summarize
            result = await self._finalize_task()
            return result

        except Exception as e:
            logger.error(f"Task execution failed: {e}")
            self.state = AgentState.FAILED
            return TaskResult(
                success=False,
                message=f"Task failed: {str(e)}",
                data={"error": str(e), "steps_taken": self.step_counter}
            )

    async def _reason(self) -> None:
        """Reason about current state and determine next action."""
        self.state = AgentState.REASONING

        # Get current context
        context = await self._get_current_context()

        # Build reasoning prompt
        prompt = self._build_reasoning_prompt(context)

        # Call LLM for reasoning
        response = await self.client.chat.completions.create(
            model="gpt-4",
            messages=[{"role": "user", "content": prompt}],
            temperature=0.3,
            max_tokens=1000
        )

        reasoning = response.choices[0].message.content

        # Parse reasoning and determine action
        action_plan = await self._parse_reasoning_response(reasoning)

        # Record step
        step = AgentStep(
            step_number=self.step_counter,
            timestamp=time.time(),
            state=AgentState.REASONING,
            reasoning=reasoning,
            action_taken=action_plan.get("action")
        )
        self.task_history.append(step)

        logger.info(f"Reasoning complete: {reasoning[:100]}...")

    async def _act(self) -> None:
        """Execute the planned action using tools."""
        self.state = AgentState.ACTING

        current_step = self.task_history[-1]
        action = current_step.action_taken

        if not action:
            logger.warning("No action determined in reasoning step")
            return

        # Execute action via tool system
        tool_result = await self.tool_system.execute_action(action)

        # Update step with result
        current_step.tool_result = tool_result

        logger.info(f"Action executed: {action}")

    async def _observe(self) -> None:
        """Observe the results of the action and update context."""
        self.state = AgentState.OBSERVING

        # Get page observation
        observation = await self.browser_manager.observe_page()

        # Analyze observation for insights
        analysis = await self._analyze_observation(observation)

        # Update memory with new information
        await self.memory_system.update_context(observation, analysis)

        # Record observation
        current_step = self.task_history[-1]
        current_step.observation = observation
        current_step.state = AgentState.OBSERVING

        logger.info(f"Observation complete: {observation[:100]}...")

    async def _reflect(self) -> None:
        """Reflect on progress and adjust strategy if needed."""
        self.state = AgentState.REFLECTING

        # Analyze recent steps
        recent_steps = self.task_history[-self.reflection_interval:]

        # Build reflection prompt
        prompt = self._build_reflection_prompt(recent_steps)

        # Get reflection from LLM
        response = await self.client.chat.completions.create(
            model="gpt-4",
            messages=[{"role": "user", "content": prompt}],
            temperature=0.2,
            max_tokens=500
        )

        reflection = response.choices[0].message.content

        # Apply reflection insights
        await self._apply_reflection_insights(reflection)

        logger.info(f"Reflection complete: {reflection[:100]}...")

    async def _check_task_completion(self) -> bool:
        """Check if the current task has been completed."""
        if not self.current_task:
            return False

        # Get current context
        context = await self._get_current_context()

        # Build completion check prompt
        prompt = f"""Analyze if the following task has been completed:

Task: {self.current_task}

Current Context:
{context}

Recent Actions:
{self._get_recent_actions_summary()}

Respond with only 'COMPLETED' if the task is clearly finished, or 'CONTINUE' if more work is needed.
"""

        response = await self.client.chat.completions.create(
            model="gpt-4",
            messages=[{"role": "user", "content": prompt}],
            temperature=0.1,
            max_tokens=50
        )

        result = response.choices[0].message.content.strip().upper()
        return result == "COMPLETED"

    async def _detect_stuck_state(self) -> bool:
        """Detect if the agent is stuck in a loop or unproductive."""
        if len(self.task_history) < 5:
            return False

        # Check for repetitive actions
        recent_actions = [step.action_taken for step in self.task_history[-5:] if step.action_taken]
        if len(set(recent_actions)) <= 2:  # Same actions repeating
            return True

        # Check for lack of progress
        recent_observations = [step.observation for step in self.task_history[-3:] if step.observation]
        if len(set(recent_observations)) <= 1:  # Same observations
            return True

        return False

    async def _handle_stuck_state(self) -> None:
        """Handle situation when agent appears stuck."""
        logger.warning("Agent detected as stuck, requesting human intervention")

        # Request human help
        human_input = await self.safety_system.request_human_input(
            "The agent appears to be stuck. Please provide guidance or confirm if the task should continue."
        )

        if human_input.lower() in ["stop", "cancel", "quit"]:
            self.state = AgentState.FAILED
        else:
            # Apply human guidance
            await self.memory_system.add_human_guidance(human_input)
            self.state = AgentState.REASONING

    async def _handle_error(self, error: Exception) -> None:
        """Handle errors during task execution."""
        logger.error(f"Handling error: {error}")

        # Request human intervention for critical errors
        if "critical" in str(error).lower():
            human_input = await self.safety_system.request_human_input(
                f"Critical error occurred: {error}. How should I proceed?"
            )
            await self.memory_system.add_human_guidance(human_input)

        self.state = AgentState.FAILED

    async def _finalize_task(self) -> TaskResult:
        """Finalize task execution and provide summary."""
        await self.browser_manager.cleanup()

        # Generate summary
        summary = await self._generate_task_summary()

        success = self.state == AgentState.COMPLETED

        return TaskResult(
            success=success,
            message=summary,
            data={
                "steps_taken": self.step_counter,
                "final_state": self.state.value,
                "task_history": [step.__dict__ for step in self.task_history]
            }
        )

    async def _get_current_context(self) -> str:
        """Get current task context for reasoning."""
        context_parts = []

        # Task description
        context_parts.append(f"Task: {self.current_task}")

        # Current page info
        page_info = await self.browser_manager.get_page_info()
        context_parts.append(f"Current Page: {page_info}")

        # Memory context
        memory_context = self.memory_system.get_context_summary()
        context_parts.append(f"Context: {memory_context}")

        # Recent actions
        recent_summary = self._get_recent_actions_summary()
        context_parts.append(f"Recent Actions: {recent_summary}")

        return "\n".join(context_parts)

    def _get_recent_actions_summary(self) -> str:
        """Get summary of recent actions."""
        if not self.task_history:
            return "No actions taken yet"

        recent_steps = self.task_history[-3:]
        summaries = []

        for step in recent_steps:
            action = step.action_taken or "None"
            result = step.tool_result.get("success", "Unknown") if step.tool_result else "None"
            summaries.append(f"Step {step.step_number}: {action} -> {result}")

        return "; ".join(summaries)

    def _build_reasoning_prompt(self, context: str) -> str:
        """Build the reasoning prompt for the LLM."""
        return f"""You are an autonomous AI agent controlling a web browser to complete complex tasks.

CONTEXT:
{context}

INSTRUCTIONS:
- Analyze the current situation and determine the best next action
- You have access to browser control tools but NO hardcoded knowledge
- Discover elements and actions dynamically by inspecting the page
- Think step-by-step about what needs to be done

AVAILABLE ACTIONS:
- navigate(url): Go to a specific URL
- click_element(description): Click an element described by its text/content/position
- type_text(selector_description, text): Type text into an input field
- scroll(direction): Scroll the page up/down
- observe_page(): Get detailed page information
- wait_for_change(): Wait for page to change
- extract_text(description): Extract specific text from the page

REASONING FORMAT:
1. Analyze current page and context
2. Identify what needs to be done next
3. Choose the most appropriate action
4. Explain why this action makes sense

Respond with a JSON object containing:
{{
    "reasoning": "Your step-by-step analysis",
    "action": "tool_name(parameters)",
    "confidence": 0.0-1.0
}}
"""

    def _build_reflection_prompt(self, recent_steps: List[AgentStep]) -> str:
        """Build reflection prompt for periodic self-assessment."""
        steps_summary = "\n".join([
            f"Step {step.step_number}: {step.reasoning[:100]}... -> {step.action_taken}"
            for step in recent_steps
        ])

        return f"""Reflect on the recent progress of this autonomous task:

Task: {self.current_task}

Recent Steps:
{steps_summary}

Questions to consider:
1. Am I making progress toward the goal?
2. Am I getting stuck in loops?
3. Should I change my approach?
4. Are there better strategies?

Provide brief insights and suggestions for improvement.
"""

    async def _parse_reasoning_response(self, response: str) -> Dict[str, Any]:
        """Parse the LLM reasoning response."""
        try:
            # Try to extract JSON from response
            start = response.find("{")
            end = response.rfind("}") + 1
            json_str = response[start:end]
            return json.loads(json_str)
        except:
            # Fallback parsing
            return {
                "reasoning": response,
                "action": self._extract_action_from_text(response),
                "confidence": 0.5
            }

    def _extract_action_from_text(self, text: str) -> Optional[str]:
        """Extract action from natural language response."""
        # Simple pattern matching for common actions
        text_lower = text.lower()

        if "navigate" in text_lower and "http" in text_lower:
            # Extract URL
            import re
            urls = re.findall(r'https?://[^\s]+', text)
            if urls:
                return f"navigate({urls[0]})"

        if "click" in text_lower:
            # Extract click target description
            return f"click_element({text})"

        if "type" in text_lower or "enter" in text_lower:
            return f"type_text({text})"

        return None

    async def _analyze_observation(self, observation: str) -> Dict[str, Any]:
        """Analyze page observation for actionable insights."""
        prompt = f"""Analyze this page observation and extract actionable insights:

{observation}

Identify:
- Key interactive elements (buttons, links, forms)
- Important content sections
- Navigation options
- Current page state

Respond with a JSON object containing the analysis.
"""

        response = await self.client.chat.completions.create(
            model="gpt-4",
            messages=[{"role": "user", "content": prompt}],
            temperature=0.1,
            max_tokens=500
        )

        try:
            return json.loads(response.choices[0].message.content)
        except:
            return {"analysis": "Could not parse analysis"}

    async def _apply_reflection_insights(self, reflection: str) -> None:
        """Apply insights from reflection to improve future actions."""
        # Store reflection in memory for future reference
        await self.memory_system.add_reflection(reflection)

        # Adjust strategy if needed (future enhancement)
        pass

    async def _generate_task_summary(self) -> str:
        """Generate a summary of the completed task."""
        total_steps = len(self.task_history)
        successful_actions = sum(1 for step in self.task_history if step.tool_result and step.tool_result.get("success"))

        summary = f"Task completed in {total_steps} steps with {successful_actions} successful actions."

        if self.state == AgentState.COMPLETED:
            summary += " The task appears to have been completed successfully."
        elif self.state == AgentState.FAILED:
            summary += " The task failed or was terminated early."

        return summary
