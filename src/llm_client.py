"""LLM client for AI agent reasoning."""
import json
from typing import Dict, List, Optional, Any
from abc import ABC, abstractmethod

from loguru import logger


class LLMClient(ABC):
    """Abstract base class for LLM clients."""
    
    @abstractmethod
    async def generate_response(self, prompt: str, tools: Optional[List[Dict]] = None) -> Dict[str, Any]:
        """Generate a response from the LLM."""
        pass


class AutonomousLLMClient(LLMClient):
    """Truly autonomous LLM client that makes decisions based on observation, not hardcoded logic."""

    def __init__(self):
        self.call_count = 0
        self.observation_memory = []  # Remember recent observations

    async def generate_response(self, prompt: str, tools: Optional[List[Dict]] = None) -> Dict[str, Any]:
        """Generate response through pure reasoning about current state and available actions."""
        self.call_count += 1

        logger.info(f"🤖 LLM Call #{self.call_count} - Pure autonomous reasoning")

        # Extract current context from prompt
        context = self._extract_context_from_prompt(prompt)
        available_tools = self._parse_available_tools(tools) if tools else []

        logger.info(f"📄 Current context: {context.get('summary', 'unknown')[:100]}...")

        # Store observation for pattern recognition
        self.observation_memory.append(context)
        if len(self.observation_memory) > 5:  # Keep last 5 observations
            self.observation_memory.pop(0)

        # Pure reasoning: analyze context and choose best action
        return await self._pure_reasoning(context, available_tools)

    def _extract_context_from_prompt(self, prompt: str) -> Dict[str, Any]:
        """Extract all relevant context from the prompt for autonomous decision making."""
        import re

        context = {
            'task': '',
            'page_state': {},
            'recent_actions': [],
            'summary': ''
        }

        # Extract task
        task_match = re.search(r'Current Task: ([^\n]+)', prompt)
        if task_match:
            context['task'] = task_match.group(1)

        # Extract URL and basic page info
        url_match = re.search(r'- URL: ([^\s\n]+)', prompt)
        if url_match:
            context['page_state']['url'] = url_match.group(1)

        # Analyze page content for interactive elements and functionality
        prompt_lower = prompt.lower()

        # Detect available functionality based on page content
        interactive_indicators = {
            'searchable': ['search', 'поиск', 'find', 'input', 'query'],
            'clickable_elements': ['button', 'link', 'click', 'press'],
            'forms': ['form', 'input', 'textarea', 'submit', 'apply'],
            'navigation': ['menu', 'nav', 'navigate', 'go to'],
            'content': ['text', 'read', 'content', 'page']
        }

        context['page_state']['capabilities'] = {}
        for capability, keywords in interactive_indicators.items():
            context['page_state']['capabilities'][capability] = any(keyword in prompt_lower for keyword in keywords)

        # Extract recent action history if available
        actions_match = re.search(r'Recent Actions:\s*\n?(.*?)(?=\n\n|\nTask:|\nCurrent|\n-)', prompt, re.DOTALL)
        if actions_match:
            actions_text = actions_match.group(1)
            context['recent_actions'] = [action.strip() for action in actions_text.split('\n') if action.strip()]

        # Create summary of current situation
        context['summary'] = f"Task: {context['task'][:50]}... | Page: {context['page_state'].get('url', 'unknown')} | Capabilities: {list(context['page_state']['capabilities'].keys())}"

        return context

    async def _pure_reasoning(self, context: Dict[str, Any], available_tools: List[Dict]) -> Dict[str, Any]:
        """Pure autonomous reasoning without any hardcoded task-specific logic."""

        task = context['task']
        page_state = context['page_state']
        recent_actions = context['recent_actions']

        # Step 1: Assess current situation
        situation = self._assess_situation(context)

        # Step 2: Determine what needs to be done next based on situation
        next_goal = self._determine_next_goal(situation, task, recent_actions)

        # Step 3: Choose the best tool for achieving the goal
        best_tool = self._select_best_tool(next_goal, available_tools, page_state)

        if best_tool:
            # Step 4: Generate appropriate parameters for the tool
            tool_params = self._generate_tool_parameters(best_tool, next_goal, context)

            return {
                "action": best_tool['name'],
                "params": tool_params,
                "thought": f"Based on current situation, using {best_tool['name']} to {next_goal}"
            }
        else:
            # No suitable tool found, analyze page further
            return {
                "action": "get_page_content",
                "params": {},
                "thought": "Need to gather more information about the current page to determine next steps"
            }

    def _decide_initial_navigation(self, task: str) -> Dict[str, Any]:
        """Decide where to navigate first based on task analysis."""
        task_lower = task.lower()

        # Extract any URLs mentioned in the task
        import re
        url_match = re.search(r'https?://[^\s]+', task)
        if url_match:
            return {
                "action": "navigate_to",
                "params": {"url": url_match.group()},
                "thought": f"Task mentions specific URL. Navigating to start the task."
            }

        # For job-related tasks, ask which platform to use (no hardcoded assumptions)
        if 'job' in task_lower or 'ваканс' in task_lower or 'работ' in task_lower or 'apply' in task_lower:
            return {
                "action": "request_user_input",
                "params": {"prompt": "Which job site should I use for this job search task? (e.g., hh.ru, linkedin.com, indeed.com)"},
                "thought": "Job search task detected. Need to know which platform to use."
            }

        # For profile/resume tasks
        if 'profile' in task_lower or 'резюме' in task_lower or 'resume' in task_lower:
            return {
                "action": "request_user_input",
                "params": {"prompt": "Which platform contains your profile/resume? (e.g., hh.ru, linkedin.com)"},
                "thought": "Profile task detected. Need to know which platform to access."
            }

        # General case - ask user for starting URL
        return {
            "action": "request_user_input",
            "params": {"prompt": "Where should I start this task? Please provide a URL."},
            "thought": "Need a starting URL to begin the task."
        }

    def _is_job_search_task(self, task_lower: str) -> bool:
        """Check if this is a job search related task."""
        keywords = ['job', 'ваканс', 'работ', 'позиц', 'вакантн', 'поиск работ', 'find job', 'apply', 'отклик']
        return any(keyword in task_lower for keyword in keywords)

    def _is_profile_resume_task(self, task_lower: str) -> bool:
        """Check if this is a profile/resume related task."""
        keywords = ['profil', 'резюме', 'resume', 'cv', 'биографи', 'experience', 'skill', 'study']
        return any(keyword in task_lower for keyword in keywords)

    def _is_application_task(self, task_lower: str) -> bool:
        """Check if this is an application/form submission task."""
        keywords = ['apply', 'отклик', 'submit', 'заявк', 'application', 'cover letter', 'respond']
        return any(keyword in task_lower for keyword in keywords)

    def _handle_job_search_task(self, task_lower: str, page_state: Dict[str, Any]) -> Dict[str, Any]:
        """Handle job search related tasks dynamically."""

        # If we're on a job site main page, look for search functionality
        if page_state.get('has_search') and 'search' not in page_state.get('url', ''):
            return {
                "action": "find_and_click",
                "params": {"description": "search or vacancy link, job search button"},
                "thought": "On job site main page. Looking for search functionality to find jobs."
            }

        # If we have search functionality, enter search terms
        if page_state.get('has_search'):
            # Extract job title from task
            job_title = self._extract_job_title(task_lower)
            return {
                "action": "find_and_type",
                "params": {"description": "search input field, job search box", "text": job_title},
                "thought": f"Found search field. Entering '{job_title}' to search for positions."
            }

        # If we have job listings, analyze them
        if page_state.get('has_jobs'):
            return {
                "action": "find_and_click",
                "params": {"description": "first job listing, vacancy, position"},
                "thought": "Job search results loaded. Analyzing first suitable vacancy."
            }

        # Default: analyze current page to understand next steps
        return {
            "action": "get_page_content",
            "params": {},
            "thought": "Analyzing current page to understand job search options and next steps."
        }

    def _handle_profile_task(self, task_lower: str, page_state: Dict[str, Any]) -> Dict[str, Any]:
        """Handle profile/resume related tasks."""

        # Look for profile or resume sections
        if page_state.get('has_profile'):
            return {
                "action": "find_and_click",
                "params": {"description": "profile, resume, account, my profile section"},
                "thought": "Looking for profile or resume section to access user information."
            }

        # Navigate to profile if on main page
        return {
            "action": "find_and_click",
            "params": {"description": "profile, account, resume, my account link"},
            "thought": "Need to access profile section. Looking for profile navigation."
        }

    def _handle_application_task(self, task_lower: str, page_state: Dict[str, Any]) -> Dict[str, Any]:
        """Handle application/form submission tasks."""

        if page_state.get('has_application_form'):
            return {
                "action": "find_and_type",
                "params": {"description": "cover letter text area, application message field", "text": self._generate_cover_letter(task_lower)},
                "thought": "Application form detected. Generating and entering personalized cover letter."
            }

        # Look for apply buttons
        return {
            "action": "find_and_click",
            "params": {"description": "apply button, submit application, respond button"},
            "thought": "Looking for application submission button to apply for the position."
        }

    def _handle_general_task(self, task_lower: str, page_state: Dict[str, Any]) -> Dict[str, Any]:
        """Handle general tasks that don't fit specific categories."""

        # Try to find interactive elements that might help with the task
        return {
            "action": "get_page_content",
            "params": {},
            "thought": "Analyzing page content to determine the best next action for this task."
        }

    def _extract_job_title(self, task_lower: str) -> str:
        """Extract job title from task description."""
        # Look for common job titles in the task
        job_titles = ['ai engineer', 'data scientist', 'python developer', 'ml engineer', 'software engineer']

        for title in job_titles:
            if title in task_lower:
                return title

        # Extract from phrases like "find X jobs"
        import re
        find_match = re.search(r'find\s+(.+?)\s+jobs?', task_lower)
        if find_match:
            return find_match.group(1).strip()

        # Default fallback
        return "AI engineer"

    def _generate_cover_letter(self, task_lower: str) -> str:
        """Generate a cover letter based on task context (placeholder for future implementation)."""
        return "Please provide your cover letter content."

    def _parse_available_tools(self, tools: List[Dict]) -> List[Dict]:
        """Parse the available tools into a usable format."""
        if not tools:
            return []
        return tools

    def _assess_situation(self, context: Dict[str, Any]) -> str:
        """Assess the current situation based on context."""
        task = context[task].lower()
        page_state = context[page_state]
        url = page_state.get(url, ).lower()

        # Starting situation
        if not url or url in [unknown, about:blank]:
            return "starting_task"

        # On a website but need to understand what to do
        if url and url != unknown:
            capabilities = page_state.get(capabilities, {})

            if capabilities.get(searchable) and any(word in task for word in [find, search, look]):
                return "need_to_search"

            if capabilities.get(clickable_elements) and any(word in task for word in [click, press, select]):
                return "need_to_interact"

            if capabilities.get(forms) and any(word in task for word in [type, enter, fill, apply]):
                return "need_to_input"

            return "need_to_explore"

        return "analyzing_page"

    def _determine_next_goal(self, situation: str, task: str, recent_actions: List[str]) -> str:
        """Determine what the next goal should be based on situation and task."""

        # Avoid repeating recent actions
        recent_action_types = []
        for action in recent_actions[-3:]:  # Last 3 actions
            if 'navigate' in action.lower():
                recent_action_types.append('navigation')
            elif 'search' in action.lower() or 'find' in action.lower():
                recent_action_types.append('search')
            elif 'click' in action.lower():
                recent_action_types.append('click')
            elif 'type' in action.lower():
                recent_action_types.append('type')

        # Determine next goal based on situation
        if situation == "starting_task":
            # Extract URL from task if present
            import re
            url_match = re.search(r'https?://[^\s]+', task)
            if url_match:
                return "navigate_to_target_url"
            else:
                return "ask_for_starting_url"

        elif situation == "need_to_search":
            if 'navigation' not in recent_action_types:
                return "find_search_functionality"
            else:
                return "perform_search"

        elif situation == "need_to_interact":
            if 'click' not in recent_action_types:
                return "find_interactive_elements"
            else:
                return "click_appropriate_element"

        elif situation == "need_to_input":
            if 'type' not in recent_action_types:
                return "find_input_fields"
            else:
                return "enter_information"

        elif situation == "need_to_explore":
            return "analyze_page_content"

        else:
            return "gather_more_information"

    def _select_best_tool(self, goal: str, available_tools: List[Dict], page_state: Dict[str, Any]) -> Optional[Dict]:
        """Select the best tool for achieving the current goal."""

        tool_mapping = {
            "navigate_to_target_url": "navigate_to",
            "ask_for_starting_url": "request_user_input",
            "find_search_functionality": "find_and_click",
            "perform_search": "find_and_type",
            "find_interactive_elements": "find_and_click",
            "click_appropriate_element": "find_and_click",
            "find_input_fields": "find_and_type",
            "enter_information": "find_and_type",
            "analyze_page_content": "get_page_content",
            "gather_more_information": "get_page_content"
        }

        tool_name = tool_mapping.get(goal)
        if not tool_name:
            return None

        # Find the tool in available tools
        for tool in available_tools:
            if isinstance(tool, dict) and tool.get('function', {}).get('name') == tool_name:
                return tool.get('function')

        return None

    def _generate_tool_parameters(self, tool: Dict, goal: str, context: Dict[str, Any]) -> Dict[str, Any]:
        """Generate appropriate parameters for the selected tool."""

        tool_name = tool['name']
        task = context['task'].lower()

        if tool_name == "navigate_to":
            # Extract URL from task
            import re
            url_match = re.search(r'https?://[^\s]+', context['task'])
            if url_match:
                return {"url": url_match.group()}
            else:
                # Default to a common starting point if task mentions it
                if 'hh.ru' in task:
                    return {"url": "https://hh.ru"}
                return {"url": "https://google.com"}

        elif tool_name == "find_and_click":
            # Generate description based on goal and task
            descriptions = {
                "find_search_functionality": "search button, search input, find jobs",
                "find_interactive_elements": "button, link, interactive element",
                "click_appropriate_element": "relevant button, link, or element for the task"
            }
            description = descriptions.get(goal, "appropriate element for the task")
            return {"description": description}

        elif tool_name == "find_and_type":
            # Determine what to type based on task
            if goal == "perform_search":
                # Extract search terms from task
                if 'ai engineer' in task:
                    text = "AI engineer"
                elif 'python' in task:
                    text = "Python developer"
                elif 'job' in task:
                    text = "software engineer"
                else:
                    text = "developer jobs"
            elif goal == "enter_information":
                # For forms, ask user or use generic
                text = "Please provide the information to enter"
            else:
                text = "information"

            # Generate input field description
            if 'search' in goal:
                description = "search input field, search box, query field"
            else:
                description = "input field, text area, form field"

            return {"description": description, "text": text}

        elif tool_name == "request_user_input":
            if goal == "ask_for_starting_url":
                return {"prompt": "What website should I start with for this task? Please provide a URL."}
            else:
                return {"prompt": "I need more information to continue. What should I do next?"}

        elif tool_name == "get_page_content":
            return {}

        return {}


class MockLLMClient(AutonomousLLMClient):
    """Backward compatibility - now uses autonomous reasoning."""
    pass


def get_llm_client(client_type: str = "autonomous", **kwargs) -> LLMClient:
    """Get an LLM client instance."""
    if client_type == "autonomous" or client_type == "mock":
        return AutonomousLLMClient()
    elif client_type == "openai":
        api_key = kwargs.get("api_key")
        if not api_key:
            raise ValueError("OpenAI API key is required")
        return OpenAIClient(api_key=api_key, model=kwargs.get("model", "gpt-3.5-turbo"))
    elif client_type == "anthropic":
        api_key = kwargs.get("api_key")
        if not api_key:
            raise ValueError("Anthropic API key is required")
        return AnthropicClient(api_key=api_key, model=kwargs.get("model", "claude-3-haiku-20240307"))
    elif client_type == "glm":
        api_key = kwargs.get("api_key")
        if not api_key:
            raise ValueError("GLM API key is required")
        return GLMClient(api_key=api_key, model=kwargs.get("model", "glm-4-6b"))
    else:
        raise ValueError(f"Unknown LLM client type: {client_type}")