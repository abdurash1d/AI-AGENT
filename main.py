#!/usr/bin/env python3
"""
AI Browser Automation Agent - Main Entry Point
Autonomous browser agent using GLM-4.6 for complex web tasks.
"""

import asyncio
import os
import sys
from pathlib import Path
from typing import Optional

from dotenv import load_dotenv
from loguru import logger

# Add src to path for imports
sys.path.insert(0, str(Path(__file__).parent / "src"))

from src.config import settings
from src.agent_core import BrowserAgent, AgentState
from src.browser_manager import BrowserManager
from src.llm_client import get_llm_client


class AIBrowserAgent:
    """Main AI Browser Agent application."""

    def __init__(self):
        self.browser_manager: Optional[BrowserManager] = None
        self.agent: Optional[BrowserAgent] = None
        self.llm_client = None

    async def initialize(self) -> bool:
        """Initialize the agent and browser."""
        try:
            # Load environment variables
            load_dotenv()

            # Get GLM API key (or use mock for development)
            glm_api_key = os.getenv("GLM_API_KEY")
            use_mock = os.getenv("USE_MOCK_LLM", "false").lower() == "true"

            if not glm_api_key and not use_mock:
                print("❌ GLM_API_KEY not found in environment variables")
                print("Get your FREE GLM API key at: https://z.ai/manage-apikey/apikey-list")
                print("Or set USE_MOCK_LLM=true for development testing")
                return False

            # Initialize LLM client
            if use_mock:
                self.llm_client = get_llm_client("mock")
                print("🧪 Using mock LLM client for development")
            else:
                self.llm_client = get_llm_client("glm", api_key=glm_api_key)

            # Initialize browser
            self.browser_manager = BrowserManager()
            await self.browser_manager.initialize()

            # Initialize agent
            self.agent = BrowserAgent(self.browser_manager.page, self.llm_client)

            logger.info("AI Browser Agent initialized successfully")
            return True

        except Exception as e:
            logger.error(f"Failed to initialize agent: {e}")
            return False

    async def execute_task(self, task_description: str) -> dict:
        """Execute a task autonomously."""
        if not self.agent:
            return {"success": False, "error": "Agent not initialized"}

        try:
            print(f"\n🤖 Executing task: {task_description}")
            print("📺 Browser is open and agent is working autonomously...\n")

            # Reset agent state
            self.agent.current_task = task_description
            self.agent.step_counter = 0
            self.agent.memory.clear()
            self.agent.history = []

            result = await self.agent.run_task(task_description)

            return result

        except Exception as e:
            logger.error(f"Task execution failed: {e}")
            return {"success": False, "error": str(e)}

    async def interactive_mode(self):
        """Run in interactive mode for multiple tasks."""
        print("\n🤖 AI Browser Automation Agent (using FREE GLM-4.6)")
        print("=" * 60)
        print("Enter tasks for the agent to complete autonomously.")
        print("Type 'quit', 'exit', or 'q' to exit.")
        print("Type 'help' for more information.\n")

        while True:
            try:
                user_input = input("🎯 Task: ").strip()

                if not user_input:
                    continue

                if user_input.lower() in ["quit", "exit", "q"]:
                    print("👋 Goodbye!")
                    break

                if user_input.lower() == "help":
                    self.show_help()
                    continue

                # Execute the task
                result = await self.execute_task(user_input)

                # Display results
                self.display_results(result)

            except KeyboardInterrupt:
                print("\n👋 Interrupted by user. Goodbye!")
                break
            except Exception as e:
                logger.error(f"Error in interactive mode: {e}")
                print(f"\n❌ Error: {e}")

    def show_help(self):
        """Show help information."""
        print("\n" + "=" * 60)
        print("🤖 AI BROWSER AUTOMATION AGENT - HELP")
        print("=" * 60)
        print()
        print("This agent uses FREE GLM-4.6 AI to autonomously control web browsers.")
        print()
        print("EXAMPLES OF TASKS:")
        print("• Find 3 AI Engineer jobs on hh.ru and apply with personalized cover letters")
        print("• Read last 10 emails in Gmail and delete spam")
        print("• Order food from your favorite restaurant on delivery sites")
        print("• Search for flights and book tickets")
        print()
        print("KEY FEATURES:")
        print("• Uses FREE GLM-4.6 AI model - no API costs!")
        print("• Discovers website elements dynamically - no hardcoded selectors")
        print("• Works fully autonomously for complex multi-step tasks")
        print("• Human confirmation only for sensitive operations")
        print("• Visible browser so you can watch the agent work")
        print()
        print("COMMANDS:")
        print("• Enter any task description to execute it")
        print("• 'help' - Show this help message")
        print("• 'quit', 'exit', 'q' - Exit the program")
        print()
        print("=" * 60 + "\n")

    def display_results(self, result: dict):
        """Display task execution results."""
        print("\n" + "=" * 60)
        print("📊 TASK RESULTS")
        print("=" * 60)

        if result.get("success"):
            print("✅ Task completed successfully!")
        else:
            print("❌ Task failed or was terminated")

        if "message" in result:
            print(f"📝 Message: {result['message']}")

        if "data" in result and result["data"]:
            data = result["data"]
            if "steps_taken" in data:
                print(f"⏱️  Steps taken: {data['steps_taken']}")
            if "final_state" in data:
                print(f"🏁 Final state: {data['final_state']}")

        # Show task history summary if available
        if result.get("data", {}).get("history"):
            history = result["data"]["history"]
            if len(history) > 0:
                print(f"\n📋 Execution Summary ({len(history)} steps):")
                for i, step in enumerate(history[-5:], 1):  # Show last 5 steps
                    action = step.get('action', 'N/A')
                    thought = step.get('thought', '')[:50]
                    print(f"  {i}. {action}: {thought}...")

        print("\n" + "=" * 60 + "\n")

    async def cleanup(self):
        """Clean up resources."""
        if self.browser_manager:
            await self.browser_manager.cleanup()


async def main():
    """Main entry point."""
    # Setup logging
    logger.remove()
    logger.add(
        sys.stdout,
        level=os.getenv("LOG_LEVEL", "INFO"),
        format="<green>{time:YYYY-MM-DD HH:mm:ss}</green> | <level>{level: <8}</level> | <cyan>{name}</cyan>:<cyan>{function}</cyan>:<cyan>{line}</cyan> - <level>{message}</level>"
    )

    # Also log to file
    logger.add(
        "agent.log",
        level="DEBUG",
        rotation="10 MB",
        retention="1 week"
    )

    agent_app = AIBrowserAgent()

    try:
        # Initialize the agent
        if not await agent_app.initialize():
            sys.exit(1)

        # Check command line arguments
        if len(sys.argv) > 1:
            # Single task mode
            task = " ".join(sys.argv[1:])
            result = await agent_app.execute_task(task)
            agent_app.display_results(result)
        else:
            # Interactive mode
            await agent_app.interactive_mode()

    except KeyboardInterrupt:
        print("\n👋 Goodbye!")
    except Exception as e:
        logger.error(f"Fatal error: {e}")
        print(f"\n❌ Fatal error: {e}")
        sys.exit(1)
    finally:
        await agent_app.cleanup()


if __name__ == "__main__":
    asyncio.run(main())
