#!/usr/bin/env python3
"""
Main entry point for the AI Browser Automation Agent.
Provides CLI interface to send tasks to the autonomous agent.
"""

import asyncio
import sys
import os
from typing import Optional
from pathlib import Path

from loguru import logger
from dotenv import load_dotenv

try:
    # Try relative imports first (for package installation)
    from .agent import AutonomousAgent
except ImportError:
    # Fallback to absolute imports (for direct execution)
    from agent import AutonomousAgent


def setup_logging():
    """Setup logging configuration."""
    log_level = os.getenv("LOG_LEVEL", "INFO")

    # Configure loguru
    logger.remove()  # Remove default handler
    logger.add(
        sys.stdout,
        level=log_level,
        format="<green>{time:YYYY-MM-DD HH:mm:ss}</green> | <level>{level: <8}</level> | <cyan>{name}</cyan>:<cyan>{function}</cyan>:<cyan>{line}</cyan> - <level>{message}</level>"
    )

    # Also log to file
    logger.add(
        "agent.log",
        level="DEBUG",
        rotation="10 MB",
        retention="1 week",
        format="{time:YYYY-MM-DD HH:mm:ss} | {level: <8} | {name}:{function}:{line} - {message}"
    )


def load_environment():
    """Load environment variables from .env file."""
    env_path = Path(__file__).parent.parent / ".env"
    if env_path.exists():
        load_dotenv(env_path)
        logger.info("Loaded environment from .env file")
    else:
        logger.warning("No .env file found - using environment variables")


def get_api_key() -> str:
    """Get OpenAI API key from environment."""
    api_key = os.getenv("OPENAI_API_KEY")
    if not api_key:
        logger.error("OPENAI_API_KEY environment variable not set")
        print("\n❌ Error: OPENAI_API_KEY environment variable is required.")
        print("\nTo get an API key:")
        print("1. Go to https://platform.openai.com/api-keys")
        print("2. Create a new API key")
        print("3. Set it as an environment variable: export OPENAI_API_KEY='your-key-here'")
        print("   Or create a .env file with: OPENAI_API_KEY=your-key-here")
        sys.exit(1)

    return api_key


async def run_interactive_mode(agent: AutonomousAgent):
    """Run the agent in interactive mode."""
    print("\n🤖 AI Browser Automation Agent")
    print("=" * 50)
    print("Enter tasks for the agent to complete autonomously.")
    print("Type 'quit', 'exit', or 'q' to exit.")
    print("Type 'help' for more information.\n")

    while True:
        try:
            # Get user input
            user_input = input("🎯 Task: ").strip()

            if not user_input:
                continue

            if user_input.lower() in ["quit", "exit", "q"]:
                print("👋 Goodbye!")
                break

            if user_input.lower() == "help":
                print_help()
                continue

            # Execute the task
            print(f"\n🚀 Starting task: {user_input}")
            print("📺 Browser will open and agent will work autonomously...")
            print("(This may take some time depending on the task complexity)\n")

            result = await agent.execute_task(user_input)

            # Display results
            print("\n" + "=" * 50)
            print("📊 TASK RESULTS")
            print("=" * 50)

            if result.success:
                print("✅ Task completed successfully!")
            else:
                print("❌ Task failed or was terminated")

            print(f"📝 Message: {result.message}")

            if result.data:
                print(f"⏱️  Steps taken: {result.data.get('steps_taken', 'Unknown')}")
                print(f"🏁 Final state: {result.data.get('final_state', 'Unknown')}")

            print("\n" + "=" * 50 + "\n")

        except KeyboardInterrupt:
            print("\n👋 Interrupted by user. Goodbye!")
            break
        except Exception as e:
            logger.error(f"Error in interactive mode: {e}")
            print(f"\n❌ Error: {e}")
            print("Please try again or check the logs.\n")


async def run_single_task(agent: AutonomousAgent, task: str):
    """Run a single task and exit."""
    print(f"🚀 Executing task: {task}")
    print("📺 Browser will open and agent will work autonomously...\n")

    result = await agent.execute_task(task)

    print("\n" + "=" * 50)
    print("📊 TASK RESULTS")
    print("=" * 50)

    if result.success:
        print("✅ Task completed successfully!")
    else:
        print("❌ Task failed or was terminated")

    print(f"📝 Message: {result.message}")

    if result.data:
        print(f"⏱️  Steps taken: {result.data.get('steps_taken', 'Unknown')}")
        print(f"🏁 Final state: {result.data.get('final_state', 'Unknown')}")

    # Show task history summary
    if result.data and "task_history" in result.data:
        history = result.data["task_history"]
        if history:
            print(f"\n📋 Task History ({len(history)} steps):")
            for step in history[-5:]:  # Show last 5 steps
                action = step.get('action_taken', 'N/A')
                reasoning = step.get('reasoning', '')[:60]
                print(f"  • {action}: {reasoning}...")

    print("\n" + "=" * 50)


def print_help():
    """Print help information."""
    print("\n" + "=" * 50)
    print("🤖 AI BROWSER AUTOMATION AGENT - HELP")
    print("=" * 50)
    print()
    print("This agent can autonomously control a web browser to complete complex tasks.")
    print()
    print("EXAMPLES OF TASKS:")
    print("• Read the last 10 emails in Gmail and delete spam")
    print("• Order pizza from Domino's with my usual toppings")
    print("• Find Python developer jobs on LinkedIn and apply")
    print("• Check my bank balance and recent transactions")
    print("• Book a flight from New York to London for next week")
    print()
    print("IMPORTANT NOTES:")
    print("• The agent discovers website elements dynamically - no hardcoded selectors")
    print("• Human confirmation is required only for sensitive operations")
    print("• The browser will be visible so you can watch the agent work")
    print("• Tasks are executed step-by-step with reasoning shown in logs")
    print()
    print("COMMANDS:")
    print("• Enter any task description to execute it")
    print("• 'help' - Show this help message")
    print("• 'quit', 'exit', 'q' - Exit the program")
    print()
    print("=" * 50 + "\n")


async def main():
    """Main entry point."""
    # Setup
    setup_logging()
    load_environment()

    # Get API key
    api_key = get_api_key()

    # Initialize agent
    try:
        agent = AutonomousAgent(api_key)
        logger.info("Agent initialized successfully")
    except Exception as e:
        logger.error(f"Failed to initialize agent: {e}")
        print(f"❌ Failed to initialize agent: {e}")
        sys.exit(1)

    # Check command line arguments
    if len(sys.argv) > 1:
        # Run single task mode
        task = " ".join(sys.argv[1:])
        await run_single_task(agent, task)
    else:
        # Run interactive mode
        await run_interactive_mode(agent)


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("\n👋 Goodbye!")
    except Exception as e:
        logger.error(f"Unhandled error: {e}")
        print(f"\n❌ Fatal error: {e}")
        sys.exit(1)
