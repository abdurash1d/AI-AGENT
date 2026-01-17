#!/usr/bin/env python3
"""
Main application entry point for the AI Browser Agent.
"""

import asyncio
import sys
from pathlib import Path
from typing import Optional, Dict, Any

from loguru import logger
from dotenv import load_dotenv
import click

from src.config import settings
from src.agent_core import BrowserAgent
from src.browser_manager import BrowserManager
from src.tools import ToolManager


def setup_logging():
    """Configure logging for the application."""
    log_level = settings.LOG_LEVEL
    log_format = (
        "<green>{time:YYYY-MM-DD HH:mm:ss}</green> | "
        "<level>{level: <8}</level> | "
        "<cyan>{name}</cyan>:<cyan>{function}</cyan>:<cyan>{line}</cyan> - "
        "<level>{message}</level>"
    )
    
    # Configure console logging
    logger.remove()  # Remove default handler
    logger.add(
        sys.stdout,
        level=log_level,
        format=log_format,
        colorize=True
    )
    
    # Configure file logging
    log_file = settings.LOGS_DIR / "ai_agent.log"
    logger.add(
        log_file,
        level="DEBUG",
        rotation="10 MB",
        retention="1 week",
        format=log_format,
        enqueue=True
    )
    
    logger.info("Logging configured")


async def initialize_browser() -> BrowserManager:
    """Initialize and return a browser instance."""
    logger.info("Initializing browser...")
    browser_manager = BrowserManager()
    await browser_manager.initialize()
    return browser_manager


async def run_agent(task: str, headless: bool = False) -> Dict[str, Any]:
    """
    Run the AI agent with the given task.
    
    Args:
        task: The task description for the agent
        headless: Whether to run the browser in headless mode
        
    Returns:
        Dict containing the result of the agent's execution
    """
    settings.HEADLESS = headless
    setup_logging()
    
    logger.info(f"Starting AI Browser Agent with task: {task}")
    
    try:
        # Initialize browser
        browser_manager = await initialize_browser()
        page = browser_manager.page  # Use the existing page from browser_manager
        
        if not page:
            raise Exception("Browser page not initialized")
        
        # Initialize agent
        agent = BrowserAgent(page)
        
        # Run the agent
        result = await agent.run(task)
        
        return result
        
    finally:
        # Clean up
        if 'browser_manager' in locals():
            await browser_manager.cleanup()


@click.group()
def cli():
    """AI Browser Agent - Automate web tasks with AI."""
    pass


@cli.command()
@click.argument('task', required=False)
@click.option('--headless/--no-headless', default=None, help='Run browser in headless mode (overrides HEADLESS env var)')
def run(task: Optional[str], headless: Optional[bool]):
    """
    Run the AI agent with an optional task.
    If no task is provided, runs in interactive mode.
    """
    # Use environment variable if headless option is not specified
    if headless is None:
        headless = os.getenv('HEADLESS', 'false').lower() == 'true'
    
    if task:
        # Run single task
        result = asyncio.run(run_agent(task, headless))
        print("\n" + "=" * 50)
        print(f"Task: {task}")
        print("=" * 50)
        print(f"Status: {result.get('status', 'unknown')}")
        print(f"Message: {result.get('message', 'No message')}")
        print("\nSteps taken:")
        for i, step in enumerate(result.get('steps', []), 1):
            print(f"\nStep {i}:")
            print(f"  State: {step.get('state')}")
            if step.get('thought'):
                print(f"  Thought: {step.get('thought')}")
            if step.get('action'):
                print(f"  Action: {step.get('action')}")
            if step.get('observation'):
                obs = step.get('observation', {})
                print(f"  Observation: {obs.get('status', 'N/A')} - {obs.get('message', 'No details')}")
    else:
        # Interactive mode
        print("\n🤖 AI Browser Agent - Interactive Mode")
        print("=" * 50)
        print("Enter a task for the agent to complete, or 'quit' to exit.\n")
        
        while True:
            task = input("🎯 Task: ").strip()
            if not task:
                continue
                
            if task.lower() in ('quit', 'exit', 'q'):
                print("👋 Goodbye!")
                break
                
            print("\n🚀 Starting task... (check logs for details)")
            result = asyncio.run(run_agent(task, headless))
            
            print("\n" + "=" * 50)
            print(f"Task: {task}")
            print("=" * 50)
            print(f"Status: {result.get('status', 'unknown')}")
            print(f"Message: {result.get('message', 'No message')}")
            print(f"Steps taken: {len(result.get('steps', []))}")
            print("\n")



if __name__ == "__main__":
    # Load environment variables
    env_path = Path(__file__).parent / ".env"
    if env_path.exists():
        load_dotenv(env_path)
    
    # Run CLI
    cli()
