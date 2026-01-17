"""Browser actions for autonomous task execution."""
from typing import Dict, List, Optional, Any
from loguru import logger


class BrowserActions:
    """Handles browser actions for autonomous task execution."""

    def __init__(self, browser_manager):
        self.browser = browser_manager

    async def execute_action(self, action_name: str, params: Dict[str, Any]) -> Dict[str, Any]:
        """Execute a browser action."""
        try:
            if action_name == "navigate_to":
                return await self._navigate_to(params)
            elif action_name == "click_element":
                return await self._click_element(params)
            elif action_name == "type_text":
                return await self._type_text(params)
            elif action_name == "scroll":
                return await self._scroll(params)
            elif action_name == "get_page_content":
                return await self._get_page_content(params)
            elif action_name == "wait_for_element":
                return await self._wait_for_element(params)
            else:
                return {
                    "success": False,
                    "message": f"Unknown action: {action_name}",
                    "error": f"Action '{action_name}' is not implemented"
                }
        except Exception as e:
            logger.error(f"Error executing action {action_name}: {e}")
            return {
                "success": False,
                "message": f"Failed to execute {action_name}",
                "error": str(e)
            }

    async def _navigate_to(self, params: Dict[str, Any]) -> Dict[str, Any]:
        """Navigate to a URL."""
        url = params.get("url", "")
        if not url:
            return {
                "success": False,
                "message": "No URL provided for navigation"
            }

        success = await self.browser.navigate_to(url)
        if success:
            # Wait a bit for page to load
            await self.browser.wait_for_load()

        return {
            "success": success,
            "message": f"Navigated to {url}" if success else f"Failed to navigate to {url}",
            "url": url
        }

    async def _click_element(self, params: Dict[str, Any]) -> Dict[str, Any]:
        """Click an element by description."""
        description = params.get("description", params.get("selector", ""))
        if not description:
            return {
                "success": False,
                "message": "No element description provided for clicking"
            }

        success = await self.browser.click_element(description)
        return {
            "success": success,
            "message": f"Clicked element: {description}" if success else f"Failed to click element: {description}",
            "element_description": description
        }

    async def _type_text(self, params: Dict[str, Any]) -> Dict[str, Any]:
        """Type text into an element."""
        description = params.get("description", params.get("selector", ""))
        text = params.get("text", "")

        if not description:
            return {
                "success": False,
                "message": "No element description provided for typing"
            }

        if not text:
            return {
                "success": False,
                "message": "No text provided to type"
            }

        success = await self.browser.type_text(description, text)
        return {
            "success": success,
            "message": f"Typed '{text}' into element: {description}" if success else f"Failed to type into element: {description}",
            "text": text,
            "element_description": description
        }

    async def _scroll(self, params: Dict[str, Any]) -> Dict[str, Any]:
        """Scroll the page."""
        direction = params.get("direction", "down")
        amount = params.get("amount", 500)

        success = await self.browser.scroll(direction, amount)
        return {
            "success": success,
            "message": f"Scrolled {direction}" if success else f"Failed to scroll {direction}",
            "direction": direction,
            "amount": amount
        }

    async def _get_page_content(self, params: Dict[str, Any]) -> Dict[str, Any]:
        """Get current page content."""
        content = await self.browser.get_page_content()
        return {
            "success": True,
            "message": "Retrieved page content",
            "content": content
        }

    async def _wait_for_element(self, params: Dict[str, Any]) -> Dict[str, Any]:
        """Wait for an element to appear."""
        description = params.get("description", "")
        timeout = params.get("timeout", 5000)

        if not description:
            return {
                "success": False,
                "message": "No element description provided for waiting"
            }

        # For now, just wait a bit and check if element exists
        # This could be enhanced with proper element waiting logic
        await asyncio.sleep(1)  # Simple wait

        # Check if element exists
        page_content = await self.browser.get_page_content()
        elements = page_content.get("elements", [])

        found = any(
            description.lower() in (el.get("description", "") + el.get("text", "")).lower()
            for el in elements
        )

        return {
            "success": found,
            "message": f"Element found: {description}" if found else f"Element not found: {description}",
            "element_description": description,
            "timeout": timeout
        }
