"""Browser automation tools for the AI agent."""
from typing import Dict, List, Optional, Any
from dataclasses import dataclass, field
from enum import Enum
import asyncio
import json

from loguru import logger
from pydantic import BaseModel, Field
from playwright.async_api import Page, ElementHandle

from .config import settings


class ToolType(str, Enum):
    """Types of tools available to the agent."""
    BROWSER = "browser"
    NAVIGATION = "navigation"
    INTERACTION = "interaction"
    EXTRACTION = "extraction"
    UTILITY = "utility"


@dataclass
class Tool:
    """Base class for all tools."""
    name: str
    description: str
    tool_type: ToolType
    parameters: dict = field(default_factory=dict)
    
    async def execute(self, **kwargs) -> dict:
        """Execute the tool with the given parameters."""
        raise NotImplementedError


class BrowserTool(Tool):
    """Base class for browser-related tools."""
    def __init__(self, page: Page):
        self.page = page
        super().__init__(
            name="browser_tool",
            description="Base browser tool",
            tool_type=ToolType.BROWSER
        )


class NavigateTo(BrowserTool):
    """Navigate to a URL."""
    def __init__(self, page: Page):
        super().__init__(page)
        self.name = "navigate_to"
        self.description = "Navigate to a specific URL"
        self.tool_type = ToolType.NAVIGATION
        self.parameters = {
            "url": {"type": "string", "description": "The URL to navigate to"}
        }
    
    async def execute(self, url: str) -> dict:
        try:
            await self.page.goto(url, timeout=settings.BROWSER_TIMEOUT)
            return {"status": "success", "message": f"Navigated to {url}"}
        except Exception as e:
            return {"status": "error", "message": str(e)}


class FindAndClick(BrowserTool):
    """Find and click on an element based on semantic description."""
    def __init__(self, page: Page):
        super().__init__(page)
        self.name = "find_and_click"
        self.description = "Find and click on an element by describing what it is (e.g., 'login button', 'search field')"
        self.tool_type = ToolType.INTERACTION
        self.parameters = {
            "description": {"type": "string", "description": "Natural language description of the element to click"}
        }

    async def execute(self, description: str) -> dict:
        try:
            # Use semantic analysis to find the element dynamically
            selector = await self._find_element_by_description(description)
            if selector:
                await self.page.click(selector, timeout=5000)
                return {"status": "success", "message": f"Clicked element matching '{description}'"}
            else:
                return {"status": "error", "message": f"No element found matching '{description}'"}
        except Exception as e:
            return {"status": "error", "message": str(e)}

    async def _find_element_by_description(self, description: str) -> Optional[str]:
        """Find element by semantic description using dynamic analysis."""
        desc_lower = description.lower()

        # Get all clickable elements on the page
        elements = await self.page.query_selector_all('button, a, [role="button"], input[type="submit"], [onclick], [tabindex]')

        for element in elements:
            try:
                # Get element properties
                tag_name = await element.evaluate('el => el.tagName.toLowerCase()')
                text_content = (await element.inner_text() or "").strip().lower()
                aria_label = await element.get_attribute('aria-label') or ""
                aria_label = aria_label.lower()
                placeholder = await element.get_attribute('placeholder') or ""
                placeholder = placeholder.lower()
                title = await element.get_attribute('title') or ""
                title = title.lower()
                class_name = await element.get_attribute('class') or ""
                class_name = class_name.lower()
                id_attr = await element.get_attribute('id') or ""
                id_attr = id_attr.lower()

                # Check if description matches element semantics
                if self._matches_description(desc_lower, tag_name, text_content, aria_label, placeholder, title, class_name, id_attr):
                    # Get a unique selector for this element
                    selector = await element.evaluate("""
                        el => {
                            // Try to create a unique selector
                            if (el.id) return '#' + el.id;
                            if (el.className) return el.tagName.toLowerCase() + '.' + el.className.split(' ').join('.');
                            // Fallback to nth-child
                            const siblings = Array.from(el.parentNode.children);
                            const index = siblings.indexOf(el) + 1;
                            return el.tagName.toLowerCase() + ':nth-child(' + index + ')';
                        }
                    """)
                    return selector
            except Exception:
                continue

        return None

    def _matches_description(self, desc: str, tag: str, text: str, aria: str, placeholder: str, title: str, class_name: str, id_attr: str) -> bool:
        """Check if element matches the semantic description."""
        # Keywords for different types of elements
        search_keywords = ['search', 'find', 'искать', 'поиск']
        login_keywords = ['login', 'sign in', 'войти', 'вход']
        submit_keywords = ['submit', 'send', 'отправить', 'apply', 'отклик']
        profile_keywords = ['profile', 'account', 'профиль', 'аккаунт', 'resume', 'резюме']

        # Check for matches
        all_text = f"{text} {aria} {placeholder} {title} {class_name} {id_attr}"

        if any(keyword in desc for keyword in search_keywords):
            return any(keyword in all_text for keyword in search_keywords) or tag == 'input'

        if any(keyword in desc for keyword in login_keywords):
            return any(keyword in all_text for keyword in login_keywords) or 'login' in class_name

        if any(keyword in desc for keyword in submit_keywords):
            return any(keyword in all_text for keyword in submit_keywords) or tag in ['button', 'input'] and 'submit' in all_text

        if any(keyword in desc for keyword in profile_keywords):
            return any(keyword in all_text for keyword in profile_keywords)

        # Generic text matching for other descriptions
        return any(word in all_text for word in desc.split() if len(word) > 2)


class FindAndType(BrowserTool):
    """Find and type into an input field based on semantic description."""
    def __init__(self, page: Page):
        super().__init__(page)
        self.name = "find_and_type"
        self.description = "Find an input field by description and type text into it"
        self.tool_type = ToolType.INTERACTION
        self.parameters = {
            "description": {"type": "string", "description": "Natural language description of the input field (e.g., 'search box', 'username field')"},
            "text": {"type": "string", "description": "Text to type into the field"}
        }

    async def execute(self, description: str, text: str) -> dict:
        try:
            selector = await self._find_input_by_description(description)
            if selector:
                await self.page.fill(selector, text, timeout=5000)
                return {"status": "success", "message": f"Typed '{text}' into field matching '{description}'"}
            else:
                return {"status": "error", "message": f"No input field found matching '{description}'"}
        except Exception as e:
            return {"status": "error", "message": str(e)}

    async def _find_input_by_description(self, description: str) -> Optional[str]:
        """Find input field by semantic description."""
        desc_lower = description.lower()

        # Get all input elements
        elements = await self.page.query_selector_all('input, textarea, [contenteditable]')

        for element in elements:
            try:
                tag_name = await element.evaluate('el => el.tagName.toLowerCase()')
                input_type = await element.get_attribute('type') or ""
                placeholder = (await element.get_attribute('placeholder') or "").lower()
                aria_label = (await element.get_attribute('aria-label') or "").lower()
                name = (await element.get_attribute('name') or "").lower()
                id_attr = (await element.get_attribute('id') or "").lower()

                # Check if description matches
                if self._matches_input_description(desc_lower, tag_name, input_type, placeholder, aria_label, name, id_attr):
                    selector = await element.evaluate("""
                        el => {
                            if (el.id) return '#' + el.id;
                            if (el.name) return `[name="${el.name}"]`;
                            if (el.placeholder) return `[placeholder*="${el.placeholder.split(' ')[0]}"]`;
                            const siblings = Array.from(el.parentNode.children);
                            const index = siblings.indexOf(el) + 1;
                            return el.tagName.toLowerCase() + ':nth-child(' + index + ')';
                        }
                    """)
                    return selector
            except Exception:
                continue

        return None

    def _matches_input_description(self, desc: str, tag: str, input_type: str, placeholder: str, aria: str, name: str, id_attr: str) -> bool:
        """Check if input matches the semantic description."""
        all_text = f"{placeholder} {aria} {name} {id_attr}"

        # Search inputs
        if 'search' in desc:
            return 'search' in all_text or input_type == 'search' or 'поиск' in all_text

        # Login inputs
        if 'username' in desc or 'login' in desc or 'email' in desc:
            return 'email' in all_text or 'login' in all_text or 'username' in all_text or input_type == 'email'

        # Password inputs
        if 'password' in desc:
            return input_type == 'password' or 'password' in all_text

        # Text areas for cover letters, comments, etc.
        if 'letter' in desc or 'cover' in desc or 'message' in desc or 'comment' in desc:
            return tag == 'textarea' or 'letter' in all_text or 'message' in all_text

        # Generic matching
        return any(word in all_text for word in desc.split() if len(word) > 2)


class FindAndClick(BrowserTool):
    """Find and click an element by semantic description."""
    def __init__(self, page: Page):
        super().__init__(page)
        self.name = "find_and_click"
        self.description = "Find and click an element by its semantic description"
        self.tool_type = ToolType.INTERACTION
        self.parameters = {
            "description": {"type": "string", "description": "Natural language description of the element to click (e.g., 'login button', 'search link', 'apply button')"},
            "timeout": {"type": "integer", "description": "Timeout in milliseconds", "default": 10000}
        }

    async def execute(self, description: str, timeout: int = 10000) -> dict:
        """Find and click an element based on semantic description."""
        try:
            # Use JavaScript to find the best matching element
            selector = await self._find_element_by_description(description)

            if not selector:
                return {"status": "error", "message": f"Could not find element matching: {description}"}

            await self.page.click(selector, timeout=timeout)
            return {"status": "success", "message": f"Clicked element: {description} (selector: {selector})"}

        except Exception as e:
            return {"status": "error", "message": f"Failed to click {description}: {str(e)}"}

    async def _find_element_by_description(self, description: str) -> str:
        """Find the best element matching the description using semantic analysis."""
        desc_lower = description.lower()

        # Define element matching strategies based on common patterns
        strategies = [
            self._match_by_aria_labels,
            self._match_by_text_content,
            self._match_by_common_selectors,
            self._match_by_semantic_roles
        ]

        for strategy in strategies:
            selector = await strategy(desc_lower)
            if selector:
                return selector

        return None

    async def _match_by_aria_labels(self, desc_lower: str) -> str:
        """Match elements by ARIA labels and descriptions."""
        aria_keywords = {
            'login': ['login', 'sign in', 'войти'],
            'search': ['search', 'поиск', 'find'],
            'apply': ['apply', 'отклик', 'respond', 'submit'],
            'profile': ['profile', 'account', 'профиль'],
            'resume': ['resume', 'cv', 'резюме']
        }

        for keyword, terms in aria_keywords.items():
            if any(term in desc_lower for term in terms):
                # Try ARIA attributes first
                for term in terms:
                    selector = f'[aria-label*="{term}"]'
                    if await self._element_exists(selector):
                        return selector

                    selector = f'[aria-label*="{keyword}"]'
                    if await self._element_exists(selector):
                        return selector

        return None

    async def _match_by_text_content(self, desc_lower: str) -> str:
        """Match elements by their visible text content."""
        text_keywords = {
            'login': ['login', 'sign in', 'войти', 'вход'],
            'search': ['search', 'поиск', 'искать', 'find'],
            'apply': ['apply', 'откликнуться', 'respond', 'подать заявку'],
            'profile': ['profile', 'профиль', 'account', 'аккаунт'],
            'jobs': ['jobs', 'вакансии', 'работа', 'vacancies']
        }

        for keyword, terms in text_keywords.items():
            if any(term in desc_lower for term in terms):
                for term in terms:
                    # Try exact text match
                    selector = f':has-text("{term}")'
                    if await self._element_exists(selector):
                        return selector

        return None

    async def _match_by_common_selectors(self, desc_lower: str) -> str:
        """Match using common selector patterns."""
        if 'button' in desc_lower:
            # Try common button selectors
            selectors = [
                'button[type="submit"]',
                'input[type="submit"]',
                '.btn-primary',
                '[class*="button"]'
            ]

            for selector in selectors:
                if await self._element_exists(selector):
                    return selector

        elif 'input' in desc_lower or 'search' in desc_lower:
            # Try input field selectors
            selectors = [
                'input[type="text"]',
                'input[type="search"]',
                '[role="searchbox"]',
                '.search-input'
            ]

            for selector in selectors:
                if await self._element_exists(selector):
                    return selector

        return None

    async def _match_by_semantic_roles(self, desc_lower: str) -> str:
        """Match elements by semantic roles."""
        role_mappings = {
            'button': ['button', 'submit', 'apply', 'login'],
            'link': ['link', 'job', 'vacancy', 'profile'],
            'textbox': ['input', 'search', 'text']
        }

        for role, keywords in role_mappings.items():
            if any(keyword in desc_lower for keyword in keywords):
                selector = f'[role="{role}"]'
                if await self._element_exists(selector):
                    return selector

        return None

    async def _element_exists(self, selector: str) -> bool:
        """Check if an element exists on the page."""
        try:
            count = await self.page.locator(selector).count()
            return count > 0
        except:
            return False


class FindAndType(BrowserTool):
    """Find and type into an input field by semantic description."""
    def __init__(self, page: Page):
        super().__init__(page)
        self.name = "find_and_type"
        self.description = "Find an input field by description and type text into it"
        self.tool_type = ToolType.INTERACTION
        self.parameters = {
            "description": {"type": "string", "description": "Natural language description of the input field (e.g., 'search box', 'email field', 'password input')"},
            "text": {"type": "string", "description": "Text to type into the field"},
            "timeout": {"type": "integer", "description": "Timeout in milliseconds", "default": 10000}
        }

    async def execute(self, description: str, text: str, timeout: int = 10000) -> dict:
        """Find an input field and type text into it."""
        try:
            selector = await self._find_input_by_description(description)

            if not selector:
                return {"status": "error", "message": f"Could not find input field matching: {description}"}

            await self.page.fill(selector, text, timeout=timeout)
            return {"status": "success", "message": f"Typed '{text}' into {description} (selector: {selector})"}

        except Exception as e:
            return {"status": "error", "message": f"Failed to type into {description}: {str(e)}"}

    async def _find_input_by_description(self, description: str) -> str:
        """Find an input field based on semantic description."""
        desc_lower = description.lower()

        # Define input field matching strategies
        strategies = [
            self._match_input_by_aria,
            self._match_input_by_placeholder,
            self._match_input_by_type,
            self._match_input_by_label
        ]

        for strategy in strategies:
            selector = await strategy(desc_lower)
            if selector:
                return selector

        return None

    async def _match_input_by_aria(self, desc_lower: str) -> str:
        """Match inputs by ARIA labels."""
        aria_mappings = {
            'search': ['search', 'поиск'],
            'email': ['email', 'почта'],
            'password': ['password', 'пароль'],
            'name': ['name', 'имя'],
            'login': ['login', 'username']
        }

        for field_type, terms in aria_mappings.items():
            if any(term in desc_lower for term in terms):
                for term in terms:
                    selector = f'input[aria-label*="{term}"]'
                    if await self._element_exists(selector):
                        return selector

        return None

    async def _match_input_by_placeholder(self, desc_lower: str) -> str:
        """Match inputs by placeholder text."""
        placeholder_mappings = {
            'search': ['search', 'поиск', 'find'],
            'email': ['email', 'почта', '@'],
            'password': ['password', 'пароль'],
            'name': ['name', 'имя', 'your name']
        }

        for field_type, terms in placeholder_mappings.items():
            if any(term in desc_lower for term in terms):
                for term in terms:
                    selector = f'input[placeholder*="{term}"]'
                    if await self._element_exists(selector):
                        return selector

        return None

    async def _match_input_by_type(self, desc_lower: str) -> str:
        """Match inputs by their type attribute."""
        type_mappings = {
            'search': 'search',
            'email': 'email',
            'password': 'password',
            'text': 'text'
        }

        for field_desc, input_type in type_mappings.items():
            if field_desc in desc_lower:
                selector = f'input[type="{input_type}"]'
                if await self._element_exists(selector):
                    return selector

        return None

    async def _match_input_by_label(self, desc_lower: str) -> str:
        """Match inputs by associated labels."""
        # This is more complex - would need to find label elements and their associated inputs
        # For now, return None and let other strategies handle it
        return None

    async def _element_exists(self, selector: str) -> bool:
        """Check if an element exists on the page."""
        try:
            count = await self.page.locator(selector).count()
            return count > 0
        except:
            return False


class ExtractText(BrowserTool):
    """Extract text from a DOM element."""
    def __init__(self, page: Page):
        super().__init__(page)
        self.name = "extract_text"
        self.description = "Extract text from a DOM element"
        self.tool_type = ToolType.EXTRACTION
        self.parameters = {
            "selector": {"type": "string", "description": "CSS selector for the element"},
            "property": {"type": "string", "description": "Property to extract (textContent, innerHTML, etc.)", "default": "textContent"}
        }
    
    async def execute(self, selector: str, property: str = "textContent") -> dict:
        try:
            element = await self.page.query_selector(selector)
            if not element:
                return {"status": "error", "message": f"Element not found: {selector}"}
            
            if property == "textContent":
                text = await element.text_content()
            else:
                text = await element.get_attribute(property) or ""
            
            return {
                "status": "success",
                "data": text.strip() if isinstance(text, str) else text
            }
        except Exception as e:
            return {"status": "error", "message": str(e)}


class GetPageContent(BrowserTool):
    """Get the current page content and structure."""
    def __init__(self, page: Page):
        super().__init__(page)
        self.name = "get_page_content"
        self.description = "Get the current page content and structure"
        self.tool_type = ToolType.EXTRACTION
        self.parameters = {}
    
    async def execute(self) -> dict:
        try:
            # Get the page content and structure
            content = await self.page.content()
            title = await self.page.title()
            url = self.page.url
            
            # Get all interactive elements
            elements = await self.page.evaluate("""() => {
                const elements = [];
                const selectors = ['a', 'button', 'input', 'select', 'textarea', '[role="button"]', '[onclick]'];
                
                selectors.forEach(selector => {
                    document.querySelectorAll(selector).forEach(el => {
                        if (el.offsetParent !== null) {  // Only visible elements
                            const rect = el.getBoundingClientRect();
                            elements.push({
                                tag: el.tagName.toLowerCase(),
                                text: el.textContent?.trim() || '',
                                type: el.type || '',
                                id: el.id || '',
                                class: el.className || '',
                                name: el.name || '',
                                value: el.value || '',
                                href: el.href || (el.tagName.toLowerCase() === 'a' ? el.getAttribute('href') : ''),
                                role: el.getAttribute('role') || '',
                                aria_label: el.getAttribute('aria-label') || '',
                                title: el.title || '',
                                placeholder: el.placeholder || '',
                                is_visible: el.offsetParent !== null,
                                is_enabled: !el.disabled,
                                location: {x: rect.x, y: rect.y, width: rect.width, height: rect.height},
                                selector: Array.from(document.querySelectorAll(selector)).indexOf(el) === 0 ? 
                                    selector : 
                                    `${selector}:nth-of-type(${Array.from(el.parentNode.children).indexOf(el) + 1})`
                            });
                        }
                    });
                });
                
                return elements;
            }""")
            
            return {
                "status": "success",
                "data": {
                    "url": url,
                    "title": title,
                    "content": content[:5000],  # Limit content size
                    "interactive_elements": elements
                }
            }
            
        except Exception as e:
            logger.error(f"Error getting page content: {str(e)}")
            return {"status": "error", "message": str(e)}


class RequestUserInput(BrowserTool):
    """Request input from user when agent is stuck."""
    def __init__(self, page: Page):
        super().__init__(page)
        self.name = "request_user_input"
        self.description = "Request input from user when additional information is needed"
        self.tool_type = ToolType.UTILITY
        self.parameters = {
            "prompt": {"type": "string", "description": "Prompt to show the user"}
        }
    
    async def execute(self, prompt: str) -> dict:
        # In a real implementation, this would pause and wait for user input
        # For now, we'll return a special status
        return {
            "status": "waiting_human",
            "message": f"Waiting for user input: {prompt}",
            "requires_human": True
        }


class ToolManager:
    """Manages available tools for the AI agent."""
    
    def __init__(self, page: Page):
        self.page = page
        self.tools: Dict[str, Tool] = {
            "navigate_to": NavigateTo(page),
            "find_and_click": FindAndClick(page),
            "find_and_type": FindAndType(page),
            "extract_text": ExtractText(page),
            "get_page_content": GetPageContent(page),
            "request_user_input": RequestUserInput(page)
        }
    
    def get_tool(self, name: str) -> Optional[Tool]:
        """Get a tool by name."""
        return self.tools.get(name)
    
    def get_tools_schema(self) -> List[dict]:
        """Get the schema for all available tools."""
        schemas = []
        for name, tool in self.tools.items():
            schemas.append({
                "name": name,
                "description": tool.description,
                "parameters": tool.parameters
            })
        return schemas
    
    async def execute_tool(self, tool_name: str, **kwargs) -> dict:
        """Execute a tool with the given parameters."""
        tool = self.get_tool(tool_name)
        if not tool:
            return {"status": "error", "message": f"Tool not found: {tool_name}"}
        
        logger.info(f"Executing tool: {tool_name} with params: {kwargs}")
        try:
            result = await tool.execute(**kwargs)
            logger.info(f"Tool {tool_name} executed successfully")
            return result
        except Exception as e:
            logger.error(f"Error executing tool {tool_name}: {str(e)}")
            return {"status": "error", "message": str(e)}
