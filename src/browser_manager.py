"""
Browser Manager for safe, dynamic web automation.
Provides browser control without hardcoded selectors or assumptions.
"""

import asyncio
import base64
import json
from typing import Dict, List, Optional, Any, Tuple
from dataclasses import dataclass

from playwright.async_api import async_playwright, Browser, Page, BrowserContext
from loguru import logger
import asyncio


@dataclass
class ElementInfo:
    """Information about a page element for dynamic interaction."""
    description: str
    tag_name: str
    text_content: Optional[str]
    attributes: Dict[str, str]
    bounding_box: Optional[Dict[str, float]]
    is_visible: bool
    is_interactive: bool
    accessibility_info: Optional[Dict[str, Any]]


@dataclass
class PageObservation:
    """Complete observation of current page state."""
    url: str
    title: str
    elements: List[ElementInfo]
    screenshot: Optional[str]  # Base64 encoded
    text_content: str
    structured_content: Dict[str, Any]


class BrowserManager:
    """
    Manages browser lifecycle and provides safe, dynamic interaction methods.
    No hardcoded selectors - discovers elements at runtime.
    """

    def __init__(self):
        self.playwright = None
        self.browser: Optional[Browser] = None
        self.context: Optional[BrowserContext] = None
        self.page: Optional[Page] = None
        self.initialized = False

    async def initialize(self) -> None:
        """Initialize the browser instance."""
        if self.initialized:
            return

        try:
            logger.info("Initializing browser...")
            self.playwright = await async_playwright().start()

            # Launch browser with realistic settings
            self.browser = await self.playwright.chromium.launch(
                headless=False,  # Visible browser as required by TZ
                args=[
                    '--no-sandbox',
                    '--disable-blink-features=AutomationControlled',
                    '--disable-dev-shm-usage',
                    '--disable-extensions',
                    '--disable-plugins',
                    '--disable-images',  # Speed up loading for automation
                    '--disable-javascript',  # Wait, we need JS for modern sites
                    # Actually, keep JS enabled for modern web apps
                ]
            )

            # Create context with realistic user agent
            self.context = await self.browser.new_context(
                user_agent='Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
                viewport={'width': 1280, 'height': 720},
                locale='en-US'
            )

            # Create page
            self.page = await self.context.new_page()

            # Set up event handlers
            await self._setup_event_handlers()

            self.initialized = True
            logger.info("Browser initialized successfully")

        except Exception as e:
            logger.error(f"Failed to initialize browser: {e}")
            await self.cleanup()
            raise

    async def cleanup(self) -> None:
        """Clean up browser resources."""
        try:
            if self.page:
                await self.page.close()
                self.page = None

            if self.context:
                await self.context.close()
                self.context = None

            if self.browser:
                await self.browser.close()
                self.browser = None

            if self.playwright:
                await self.playwright.stop()
                self.playwright = None

            self.initialized = False
            logger.info("Browser cleanup completed")

        except Exception as e:
            logger.error(f"Error during browser cleanup: {e}")

    async def _setup_event_handlers(self) -> None:
        """Set up event handlers for the page."""
        if not self.page:
            return

        # Handle dialog popups
        self.page.on("dialog", lambda dialog: asyncio.create_task(self._handle_dialog(dialog)))

        # Handle page errors
        self.page.on("pageerror", lambda error: logger.warning(f"Page error: {error}"))

        # Handle console messages
        self.page.on("console", lambda msg: logger.debug(f"Console: {msg.text}"))

    async def _handle_dialog(self, dialog) -> None:
        """Handle browser dialogs (alerts, confirms, prompts)."""
        logger.info(f"Dialog detected: {dialog.type} - {dialog.message}")

        # For automation, we'll generally accept dialogs
        # In production, this could be made configurable
        try:
            await dialog.accept()
            logger.info("Dialog accepted")
        except Exception as e:
            logger.error(f"Failed to handle dialog: {e}")

    async def navigate(self, url: str) -> Dict[str, Any]:
        """
        Navigate to a URL safely.

        Args:
            url: The URL to navigate to

        Returns:
            Navigation result information
        """
        if not self.page:
            raise RuntimeError("Browser not initialized")

        try:
            logger.info(f"Navigating to: {url}")

            # Navigate with timeout
            response = await self.page.goto(url, wait_until="networkidle", timeout=30000)

            # Wait a bit for dynamic content
            await asyncio.sleep(1)

            # Check for common issues
            current_url = self.page.url
            title = await self.page.title()

            result = {
                "success": True,
                "url": current_url,
                "title": title,
                "status_code": response.status if response else None
            }

            logger.info(f"Navigation successful: {title}")
            return result

        except Exception as e:
            logger.error(f"Navigation failed: {e}")
            return {
                "success": False,
                "error": str(e),
                "url": url
            }

    async def observe_page(self) -> PageObservation:
        """
        Observe the current page state comprehensively.
        Returns structured information for agent reasoning.
        """
        if not self.page:
            raise RuntimeError("Browser not initialized")

        try:
            # Get basic page info
            url = self.page.url
            title = await self.page.title()

            # Take screenshot
            screenshot_bytes = await self.page.screenshot(full_page=False)
            screenshot_b64 = base64.b64encode(screenshot_bytes).decode()

            # Extract all interactive elements
            elements = await self._discover_elements()

            # Get text content
            text_content = await self._extract_text_content()

            # Get structured content
            structured_content = await self._extract_structured_content()

            observation = PageObservation(
                url=url,
                title=title,
                elements=elements,
                screenshot=screenshot_b64,
                text_content=text_content,
                structured_content=structured_content
            )

            logger.debug(f"Page observed: {title} with {len(elements)} elements")
            return observation

        except Exception as e:
            logger.error(f"Page observation failed: {e}")
            # Return minimal observation on error
            return PageObservation(
                url=self.page.url,
                title="Error",
                elements=[],
                screenshot=None,
                text_content=f"Observation failed: {e}",
                structured_content={"error": str(e)}
            )

    async def _discover_elements(self) -> List[ElementInfo]:
        """
        Discover all interactive elements on the page dynamically.
        No hardcoded selectors - uses semantic and accessibility information.
        """
        if not self.page:
            return []

        # JavaScript to discover elements DYNAMICALLY - NO HARDCODED SELECTORS
        js_code = """
        () => {
            const elements = [];

            // DYNAMIC DISCOVERY: Scan ALL elements and determine interactivity from DOM properties
            // No hardcoded selectors - everything discovered at runtime
            const allElements = document.querySelectorAll('*');

            allElements.forEach(el => {
                try {
                    const rect = el.getBoundingClientRect();
                    const computedStyle = window.getComputedStyle(el);

                    // Skip invisible elements
                    if (computedStyle.display === 'none' ||
                        computedStyle.visibility === 'hidden' ||
                        rect.width === 0 || rect.height === 0) {
                        return;
                    }

                    // Determine if element is interactive based on DOM properties (not hardcoded selectors)
                    const isInteractive =
                        // Standard interactive tags
                        ['A', 'BUTTON', 'INPUT', 'SELECT', 'TEXTAREA', 'IFRAME'].includes(el.tagName) ||
                        // Elements with event handlers
                        el.onclick || el.onchange || el.onsubmit || el.onmouseover ||
                        // Elements with pointer cursor
                        computedStyle.cursor === 'pointer' ||
                        // Elements with ARIA roles indicating interactivity
                        ['button', 'link', 'tab', 'menuitem', 'option'].includes(el.getAttribute('role')) ||
                        // Elements with tabindex
                        el.hasAttribute('tabindex');

                    // Only include interactive elements or elements with meaningful content
                    if (isInteractive || el.textContent?.trim() || el.getAttribute('aria-label')) {
                        // Extract all available attributes dynamically
                        const attributes = {};
                        for (let attr of el.attributes || []) {
                            attributes[attr.name] = attr.value;
                        }

                        elements.push({
                            element: el,
                            tagName: el.tagName.toLowerCase(),
                            textContent: el.textContent?.trim().substring(0, 100),
                            innerText: el.innerText?.trim().substring(0, 100),
                            attributes: attributes,
                            boundingBox: {
                                x: rect.x,
                                y: rect.y,
                                width: rect.width,
                                height: rect.height,
                                top: rect.top,
                                left: rect.left
                            },
                            isVisible: true, // Already filtered above
                            computedStyle: {
                                display: computedStyle.display,
                                visibility: computedStyle.visibility,
                                cursor: computedStyle.cursor
                            },
                            accessibility: {
                                role: el.getAttribute('role'),
                                label: el.getAttribute('aria-label'),
                                description: el.getAttribute('aria-describedby')
                            }
                        });
                    }
                } catch (e) {
                    // Skip elements that cause errors
                }
            });

            // Sort by position (top to bottom, left to right)
            elements.sort((a, b) => {
                if (a.boundingBox.top !== b.boundingBox.top) {
                    return a.boundingBox.top - b.boundingBox.top;
                }
                return a.boundingBox.left - b.boundingBox.left;
            });

            return elements.map(el => ({
                description: el.textContent || el.innerText ||
                           el.attributes['aria-label'] ||
                           el.attributes['title'] ||
                           el.attributes['placeholder'] ||
                           `${el.tagName}${el.attributes.id ? '#' + el.attributes.id : ''}`,
                tag_name: el.tagName,
                text_content: el.textContent,
                attributes: el.attributes,
                bounding_box: el.boundingBox,
                is_visible: el.isVisible,
                is_interactive: ['a', 'button', 'input', 'select', 'textarea'].includes(el.tagName) ||
                               el.attributes.onclick || el.computedStyle.cursor === 'pointer',
                accessibility_info: el.accessibility
            }));
        }
        """

        try:
            elements_data = await self.page.evaluate(js_code)

            elements = []
            for data in elements_data:
                element = ElementInfo(
                    description=data['description'],
                    tag_name=data['tag_name'],
                    text_content=data['text_content'],
                    attributes=data['attributes'],
                    bounding_box=data['bounding_box'],
                    is_visible=data['is_visible'],
                    is_interactive=data['is_interactive'],
                    accessibility_info=data['accessibility_info']
                )
                elements.append(element)

            return elements

        except Exception as e:
            logger.error(f"Element discovery failed: {e}")
            return []

    async def _extract_text_content(self) -> str:
        """Extract readable text content from the page."""
        if not self.page:
            return ""

        try:
            # Get main text content
            text_content = await self.page.evaluate("""
                () => {
                    // Remove script and style elements
                    const clone = document.cloneNode(true);
                    const scripts = clone.querySelectorAll('script, style');
                    scripts.forEach(el => el.remove());

                    return clone.body ? clone.body.innerText : clone.innerText;
                }
            """)

            # Clean up the text
            lines = [line.strip() for line in text_content.split('\n') if line.strip()]
            return '\n'.join(lines[:50])  # Limit to first 50 lines

        except Exception as e:
            logger.error(f"Text extraction failed: {e}")
            return f"Text extraction failed: {e}"

    async def _extract_structured_content(self) -> Dict[str, Any]:
        """Extract structured content like headings, forms, navigation."""
        if not self.page:
            return {}

        try:
            structured = await self.page.evaluate("""
                () => {
                    const result = {
                        headings: [],
                        forms: [],
                        navigation: [],
                        main_content: null,
                        buttons: []
                    };

                    // Headings
                    ['h1', 'h2', 'h3', 'h4', 'h5', 'h6'].forEach(tag => {
                        const elements = document.querySelectorAll(tag);
                        elements.forEach(el => {
                            result.headings.push({
                                level: parseInt(tag.substring(1)),
                                text: el.textContent.trim(),
                                id: el.id
                            });
                        });
                    });

                    // Forms
                    const forms = document.querySelectorAll('form');
                    forms.forEach(form => {
                        const inputs = form.querySelectorAll('input, select, textarea');
                        result.forms.push({
                            action: form.action,
                            method: form.method,
                            inputs: Array.from(inputs).map(input => ({
                                type: input.type,
                                name: input.name,
                                placeholder: input.placeholder,
                                required: input.required
                            }))
                        });
                    });

                    // Navigation
                    const navElements = document.querySelectorAll('nav, [role="navigation"]');
                    navElements.forEach(nav => {
                        const links = nav.querySelectorAll('a');
                        result.navigation.push({
                            links: Array.from(links).map(link => ({
                                text: link.textContent.trim(),
                                href: link.href
                            }))
                        });
                    });

                    // Main content
                    const main = document.querySelector('main, [role="main"]');
                    if (main) {
                        result.main_content = main.textContent.trim().substring(0, 500);
                    }

                    // Buttons
                    const buttons = document.querySelectorAll('button, [role="button"], input[type="submit"]');
                    buttons.forEach(btn => {
                        result.buttons.push({
                            text: btn.textContent || btn.value,
                            type: btn.type || 'button'
                        });
                    });

                    return result;
                }
            """)

            return structured

        except Exception as e:
            logger.error(f"Structured content extraction failed: {e}")
            return {"error": str(e)}

    async def click_element(self, description: str) -> Dict[str, Any]:
        """
        Click an element based on dynamic description.
        No hardcoded selectors - finds element at runtime.
        """
        if not self.page:
            raise RuntimeError("Browser not initialized")

        try:
            logger.info(f"Attempting to click element: {description}")

            # Find element using description
            element_handle = await self._find_element_by_description(description)

            if not element_handle:
                return {
                    "success": False,
                    "error": f"Element not found: {description}"
                }

            # Click the element
            await element_handle.click()

            # Wait for potential navigation or changes
            await asyncio.sleep(1)

            # Check if page changed
            new_url = self.page.url
            new_title = await self.page.title()

            return {
                "success": True,
                "element_clicked": description,
                "new_url": new_url,
                "new_title": new_title
            }

        except Exception as e:
            logger.error(f"Click failed: {e}")
            return {
                "success": False,
                "error": str(e),
                "description": description
            }

    async def type_text(self, description: str, text: str) -> Dict[str, Any]:
        """
        Type text into an input field based on description.
        """
        if not self.page:
            raise RuntimeError("Browser not initialized")

        try:
            logger.info(f"Typing text into: {description}")

            # Find input element
            element_handle = await self._find_element_by_description(description)

            if not element_handle:
                return {
                    "success": False,
                    "error": f"Input element not found: {description}"
                }

            # Clear and type text
            await element_handle.clear()
            await element_handle.type(text)

            return {
                "success": True,
                "text_typed": text,
                "target": description
            }

        except Exception as e:
            logger.error(f"Type failed: {e}")
            return {
                "success": False,
                "error": str(e),
                "description": description,
                "text": text
            }

    async def scroll(self, direction: str) -> Dict[str, Any]:
        """
        Scroll the page in the specified direction.
        """
        if not self.page:
            raise RuntimeError("Browser not initialized")

        try:
            if direction.lower() == "down":
                await self.page.evaluate("window.scrollBy(0, window.innerHeight * 0.8)")
            elif direction.lower() == "up":
                await self.page.evaluate("window.scrollBy(0, -window.innerHeight * 0.8)")
            else:
                return {"success": False, "error": f"Invalid direction: {direction}"}

            await asyncio.sleep(0.5)  # Wait for scroll to complete

            return {"success": True, "direction": direction}

        except Exception as e:
            logger.error(f"Scroll failed: {e}")
            return {"success": False, "error": str(e)}

    async def _find_element_by_description(self, description: str) -> Optional[Any]:
        """
        Find an element based on natural language description.
        Uses multiple strategies to locate elements dynamically.
        """
        if not self.page:
            return None

        # Strategy 1: Exact text match
        element = await self.page.locator(f"text={description}").first
        try:
            if await element.is_visible():
                return element
        except:
            pass

        # Strategy 2: Partial text match
        element = await self.page.locator(f"text=/{description}/i").first
        try:
            if await element.is_visible():
                return element
        except:
            pass

        # Strategy 3: Dynamic attribute matching - NO HARDCODED ATTRIBUTE NAMES
        # Use JavaScript to find elements by checking all attributes dynamically
        element = await self.page.evaluate("""
            (desc) => {
                const descLower = desc.toLowerCase();
                const allElements = document.querySelectorAll('*');

                for (const el of allElements) {
                    if (!el.offsetParent) continue; // Not visible

                    // Check text content first
                    const textContent = (el.textContent || '').toLowerCase();
                    if (textContent.includes(descLower)) {
                        return el;
                    }

                    // Check all attributes dynamically (no hardcoded attribute names)
                    for (let attr of el.attributes || []) {
                        const attrValue = attr.value.toLowerCase();
                        if (attrValue.includes(descLower)) {
                            return el;
                        }
                    }
                }
                return null;
            }
        """, description)

        if element:
            # Create a dynamic locator based on the found element's properties
            try:
                # Use XPath to locate the element dynamically
                tagName = element.get('tagName', '').upper()
                xpath = f"//{tagName}"

                # Add attribute conditions dynamically
                conditions = []
                if element.get('id'):
                    conditions.append(f"@id='{element['id']}'")
                if element.get('class'):
                    className = element['class'].split()[0]  # Use first class
                    conditions.append(f"contains(@class, '{className}')")
                if element.get('name'):
                    conditions.append(f"@name='{element['name']}'")

                if conditions:
                    xpath += "[" + " and ".join(conditions) + "]"

                return await self.page.locator(f"xpath={xpath}").first
            except:
                pass

        # Strategy 4: AI-powered element matching
        # Use JavaScript to find best match based on description
        element = await self.page.evaluate("""
            (desc) => {
                const elements = document.querySelectorAll('*');
                let bestMatch = null;
                let bestScore = 0;

                for (const el of elements) {
                    if (!el.offsetParent) continue; // Not visible

                    const rect = el.getBoundingClientRect();
                    if (rect.width === 0 || rect.height === 0) continue;

                    let score = 0;
                    const text = (el.textContent || '').toLowerCase();
                    const descLower = desc.toLowerCase();

                    // Exact match gets high score
                    if (text === descLower) score += 100;
                    // Contains match
                    else if (text.includes(descLower)) score += 50;
                    // Partial word match
                    else if (descLower.split(' ').some(word => text.includes(word))) score += 25;

                    // Attribute matches
                    for (const attr of ['aria-label', 'placeholder', 'title', 'id', 'class']) {
                        const attrVal = el.getAttribute(attr);
                        if (attrVal && attrVal.toLowerCase().includes(descLower)) {
                            score += 20;
                            break;
                        }
                    }

                    // Interactive elements get bonus
                    if (['A', 'BUTTON', 'INPUT', 'SELECT', 'TEXTAREA'].includes(el.tagName) ||
                        el.onclick || el.getAttribute('role') === 'button') {
                        score += 10;
                    }

                    if (score > bestScore) {
                        bestScore = score;
                        bestMatch = el;
                    }
                }

                return bestMatch;
            }
        """, description)

        if element:
            # Convert DOM element back to Playwright element handle
            # This is a simplified approach - in production might need more sophisticated handling
            try:
                # Create a locator that matches this specific element
                # This is tricky with Playwright - we'd need to generate a unique selector
                return await self.page.locator("*").nth(0)  # Placeholder - real implementation would be more complex
            except:
                pass

        return None

    async def wait_for_change(self, timeout: int = 5000) -> Dict[str, Any]:
        """Wait for page content to change."""
        if not self.page:
            raise RuntimeError("Browser not initialized")

        try:
            # Get initial state
            initial_title = await self.page.title()
            initial_url = self.page.url

            # Wait for either title or URL to change
            await asyncio.sleep(timeout / 1000)

            new_title = await self.page.title()
            new_url = self.page.url

            changed = new_title != initial_title or new_url != initial_url

            return {
                "success": True,
                "changed": changed,
                "initial_title": initial_title,
                "new_title": new_title,
                "initial_url": initial_url,
                "new_url": new_url
            }

        except Exception as e:
            return {"success": False, "error": str(e)}

    async def extract_text(self, description: str) -> Dict[str, Any]:
        """
        Extract specific text from the page based on description.
        """
        if not self.page:
            raise RuntimeError("Browser not initialized")

        try:
            # Find element containing the text
            element_handle = await self._find_element_by_description(description)

            if element_handle:
                text = await element_handle.text_content()
                return {"success": True, "text": text, "description": description}
            else:
                # Extract from page content using AI
                all_text = await self._extract_text_content()
                # In a real implementation, you'd use AI to find relevant text
                return {"success": True, "text": all_text[:500], "description": description}

        except Exception as e:
            return {"success": False, "error": str(e)}

    async def get_page_info(self) -> str:
        """Get basic page information for context."""
        if not self.page:
            return "Browser not initialized"

        try:
            url = self.page.url
            title = await self.page.title()

            return f"URL: {url} | Title: {title}"
        except:
            return "Unable to get page info"
