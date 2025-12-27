"""
Memory System for context and task state management.
Maintains short-term and long-term memory for autonomous operation.
"""

import json
import time
from typing import Dict, List, Any, Optional
from dataclasses import dataclass, asdict
from collections import deque

from loguru import logger


@dataclass
class MemoryEntry:
    """Individual memory entry."""
    timestamp: float
    type: str  # 'observation', 'action', 'reflection', 'human_input'
    content: Dict[str, Any]
    importance: float  # 0.0 to 1.0
    tags: List[str]


@dataclass
class TaskContext:
    """Current task context."""
    task_description: str
    start_time: float
    current_phase: str
    completed_steps: List[str]
    failed_attempts: List[Dict[str, Any]]
    key_findings: List[str]
    user_guidance: List[str]


class MemorySystem:
    """
    Manages memory for the autonomous agent.
    Provides context for reasoning and prevents forgetting important information.
    """

    def __init__(self, max_short_term_memory: int = 20, max_long_term_memory: int = 100):
        self.short_term_memory: deque[MemoryEntry] = deque(maxlen=max_short_term_memory)
        self.long_term_memory: List[MemoryEntry] = []
        self.max_long_term_memory = max_long_term_memory

        # Current task context
        self.task_context: Optional[TaskContext] = None

        # Memory consolidation settings
        self.consolidation_threshold = 0.7  # Importance threshold for long-term storage
        self.consolidation_interval = 10  # Consolidate every N entries

        logger.info("Memory system initialized")

    def start_task(self, task_description: str) -> None:
        """Initialize memory for a new task."""
        self.task_context = TaskContext(
            task_description=task_description,
            start_time=time.time(),
            current_phase="initialization",
            completed_steps=[],
            failed_attempts=[],
            key_findings=[],
            user_guidance=[]
        )

        # Clear short-term memory for new task
        self.short_term_memory.clear()

        # Add task start to memory
        self._add_memory_entry(
            type="task_start",
            content={"task": task_description},
            importance=1.0,
            tags=["task", "start"]
        )

        logger.info(f"Task memory initialized: {task_description}")

    def update_context(self, observation: str, analysis: Dict[str, Any]) -> None:
        """
        Update task context with new observation and analysis.
        """
        if not self.task_context:
            return

        # Add observation to memory
        self._add_memory_entry(
            type="observation",
            content={
                "observation": observation,
                "analysis": analysis
            },
            importance=self._calculate_importance("observation", observation),
            tags=["observation", "page_content"]
        )

        # Update task context based on observation
        self._update_task_context_from_observation(observation, analysis)

        # Periodic consolidation
        if len(self.short_term_memory) % self.consolidation_interval == 0:
            self._consolidate_memories()

    def record_action(self, action: str, result: Dict[str, Any]) -> None:
        """Record an action and its result."""
        success = result.get("success", False)

        self._add_memory_entry(
            type="action",
            content={
                "action": action,
                "result": result,
                "success": success
            },
            importance=0.8 if success else 0.6,  # Successful actions are more important
            tags=["action", "success" if success else "failure"]
        )

        # Update task context
        if self.task_context:
            if success:
                self.task_context.completed_steps.append(action)
            else:
                self.task_context.failed_attempts.append({
                    "action": action,
                    "error": result.get("error", "Unknown error"),
                    "timestamp": time.time()
                })

    def add_reflection(self, reflection: str) -> None:
        """Add agent reflection to memory."""
        self._add_memory_entry(
            type="reflection",
            content={"reflection": reflection},
            importance=0.9,  # Reflections are very important
            tags=["reflection", "meta"]
        )

    def add_human_guidance(self, guidance: str) -> None:
        """Add human guidance to memory."""
        self._add_memory_entry(
            type="human_input",
            content={"guidance": guidance},
            importance=1.0,  # Human input is critical
            tags=["human", "guidance"]
        )

        # Update task context
        if self.task_context:
            self.task_context.user_guidance.append(guidance)

    def get_context_summary(self) -> str:
        """
        Get a summary of current context for agent reasoning.
        """
        if not self.task_context:
            return "No active task"

        # Build context summary
        summary_parts = []

        # Task basics
        summary_parts.append(f"Task: {self.task_context.task_description}")
        summary_parts.append(f"Phase: {self.task_context.current_phase}")

        # Progress
        completed_count = len(self.task_context.completed_steps)
        failed_count = len(self.task_context.failed_attempts)
        summary_parts.append(f"Progress: {completed_count} steps completed, {failed_count} failed")

        # Recent actions
        recent_actions = self._get_recent_memories_by_type("action", limit=3)
        if recent_actions:
            summary_parts.append("Recent actions:")
            for action in recent_actions:
                success = "✓" if action.content.get("success") else "✗"
                summary_parts.append(f"  {success} {action.content.get('action', 'Unknown')}")

        # Key findings
        if self.task_context.key_findings:
            summary_parts.append("Key findings:")
            for finding in self.task_context.key_findings[-3:]:  # Last 3 findings
                summary_parts.append(f"  • {finding}")

        # Human guidance
        if self.task_context.user_guidance:
            summary_parts.append("Human guidance:")
            for guidance in self.task_context.user_guidance[-2:]:  # Last 2 guidance items
                summary_parts.append(f"  • {guidance}")

        return "\n".join(summary_parts)

    def get_relevant_memories(self, query: str, limit: int = 5) -> List[MemoryEntry]:
        """
        Retrieve memories relevant to a query.
        Basic relevance based on content matching and recency.
        """
        relevant_memories = []

        # Search all memories
        all_memories = list(self.short_term_memory) + self.long_term_memory

        for memory in all_memories:
            relevance_score = self._calculate_relevance(memory, query)

            if relevance_score > 0.3:  # Relevance threshold
                relevant_memories.append((memory, relevance_score))

        # Sort by relevance and recency
        relevant_memories.sort(key=lambda x: (x[1], x[0].timestamp), reverse=True)

        return [mem for mem, _ in relevant_memories[:limit]]

    def detect_patterns(self) -> List[Dict[str, Any]]:
        """
        Detect patterns in agent behavior that might indicate issues.
        """
        patterns = []

        # Check for action repetition
        recent_actions = self._get_recent_memories_by_type("action", limit=10)
        if len(recent_actions) >= 5:
            action_counts = {}
            for memory in recent_actions:
                action = memory.content.get("action", "")
                action_counts[action] = action_counts.get(action, 0) + 1

            # Find repetitive actions
            for action, count in action_counts.items():
                if count >= 3:  # Same action 3+ times recently
                    patterns.append({
                        "type": "repetition",
                        "description": f"Action '{action}' repeated {count} times",
                        "severity": "warning" if count < 5 else "critical"
                    })

        # Check for consistent failures
        recent_failures = [m for m in recent_actions if not m.content.get("success", False)]
        if len(recent_failures) >= 3:
            patterns.append({
                "type": "consistent_failures",
                "description": f"{len(recent_failures)} recent actions failed",
                "severity": "warning"
            })

        # Check for lack of progress
        if self.task_context and len(self.task_context.completed_steps) == 0:
            task_duration = time.time() - self.task_context.start_time
            if task_duration > 300:  # 5 minutes without progress
                patterns.append({
                    "type": "no_progress",
                    "description": f"No completed steps after {task_duration:.0f} seconds",
                    "severity": "warning"
                })

        return patterns

    def _add_memory_entry(self, type: str, content: Dict[str, Any],
                         importance: float, tags: List[str]) -> None:
        """Add a new entry to memory."""
        entry = MemoryEntry(
            timestamp=time.time(),
            type=type,
            content=content,
            importance=importance,
            tags=tags
        )

        # Add to short-term memory (deque handles size limit)
        self.short_term_memory.append(entry)

        # Add to long-term if important enough
        if importance >= self.consolidation_threshold:
            self.long_term_memory.append(entry)

            # Maintain long-term memory size limit
            if len(self.long_term_memory) > self.max_long_term_memory:
                # Remove oldest, least important entries
                self.long_term_memory.sort(key=lambda x: (x.importance, x.timestamp))
                self.long_term_memory = self.long_term_memory[-self.max_long_term_memory:]

    def _calculate_importance(self, entry_type: str, content: str) -> float:
        """Calculate importance score for a memory entry."""
        base_importance = {
            "task_start": 1.0,
            "human_input": 1.0,
            "reflection": 0.9,
            "action": 0.7,
            "observation": 0.5,
            "error": 0.8
        }.get(entry_type, 0.5)

        # Boost importance for certain keywords
        important_keywords = [
            "error", "fail", "success", "complete", "login", "password",
            "confirmation", "warning", "critical", "important"
        ]

        content_lower = content.lower()
        keyword_matches = sum(1 for keyword in important_keywords if keyword in content_lower)

        # Increase importance based on keyword matches
        importance_boost = min(keyword_matches * 0.1, 0.3)

        return min(base_importance + importance_boost, 1.0)

    def _calculate_relevance(self, memory: MemoryEntry, query: str) -> float:
        """Calculate how relevant a memory is to a query."""
        relevance = 0.0

        # Content matching
        content_str = json.dumps(memory.content).lower()
        query_lower = query.lower()

        # Exact matches
        if query_lower in content_str:
            relevance += 0.8

        # Word matches
        query_words = set(query_lower.split())
        content_words = set(content_str.split())
        word_overlap = len(query_words.intersection(content_words))
        relevance += (word_overlap / len(query_words)) * 0.4 if query_words else 0

        # Type relevance
        type_weights = {
            "human_input": 1.0,
            "reflection": 0.9,
            "error": 0.8,
            "action": 0.6,
            "observation": 0.4
        }
        relevance *= type_weights.get(memory.type, 0.5)

        # Recency boost (newer memories are more relevant)
        time_diff = time.time() - memory.timestamp
        recency_boost = max(0, 1.0 - (time_diff / 3600))  # Fade over 1 hour
        relevance *= (0.7 + 0.3 * recency_boost)

        return min(relevance, 1.0)

    def _update_task_context_from_observation(self, observation: str, analysis: Dict[str, Any]) -> None:
        """Update task context based on new observation."""
        if not self.task_context:
            return

        # Extract key information from observation
        observation_lower = observation.lower()

        # Update phase based on content
        if "login" in observation_lower or "sign in" in observation_lower:
            self.task_context.current_phase = "authentication"
        elif "search" in observation_lower or "find" in observation_lower:
            self.task_context.current_phase = "searching"
        elif "cart" in observation_lower or "checkout" in observation_lower:
            self.task_context.current_phase = "purchasing"
        elif "complete" in observation_lower or "success" in observation_lower:
            self.task_context.current_phase = "completion"

        # Extract key findings
        potential_findings = []

        # Look for important information
        if "error" in observation_lower or "fail" in observation_lower:
            potential_findings.append(f"Error encountered: {observation[:100]}...")

        if "success" in observation_lower or "complete" in observation_lower:
            potential_findings.append(f"Success indicator: {observation[:100]}...")

        # Look for structured content insights
        if "buttons" in analysis:
            buttons = analysis.get("buttons", [])
            if buttons:
                potential_findings.append(f"Available actions: {len(buttons)} buttons found")

        if "forms" in analysis:
            forms = analysis.get("forms", [])
            if forms:
                potential_findings.append(f"Forms detected: {len(forms)} forms available")

        # Add new findings (avoid duplicates)
        for finding in potential_findings:
            if finding not in self.task_context.key_findings:
                self.task_context.key_findings.append(finding)

    def _consolidate_memories(self) -> None:
        """Consolidate short-term memories into long-term storage."""
        # Move important short-term memories to long-term
        entries_to_move = []

        for memory in self.short_term_memory:
            if memory.importance >= self.consolidation_threshold:
                # Check if not already in long-term
                if memory not in self.long_term_memory:
                    entries_to_move.append(memory)

        # Add to long-term memory
        for memory in entries_to_move:
            self.long_term_memory.append(memory)

        # Maintain size limit
        if len(self.long_term_memory) > self.max_long_term_memory:
            self.long_term_memory.sort(key=lambda x: (x.importance, x.timestamp), reverse=True)
            self.long_term_memory = self.long_term_memory[:self.max_long_term_memory]

        logger.debug(f"Memory consolidation: moved {len(entries_to_move)} entries to long-term")

    def _get_recent_memories_by_type(self, memory_type: str, limit: int = 5) -> List[MemoryEntry]:
        """Get recent memories of a specific type."""
        matching_memories = [
            memory for memory in self.short_term_memory
            if memory.type == memory_type
        ]

        return matching_memories[-limit:]  # Most recent

    def get_memory_stats(self) -> Dict[str, Any]:
        """Get statistics about current memory state."""
        return {
            "short_term_entries": len(self.short_term_memory),
            "long_term_entries": len(self.long_term_memory),
            "task_context": asdict(self.task_context) if self.task_context else None,
            "patterns_detected": self.detect_patterns()
        }
