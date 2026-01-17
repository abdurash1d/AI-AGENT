"""Browser automation with dynamic element discovery."""
import asyncio
from typing import Dict, List, Optional, Any, Tuple
from playwright.async_api import async_playwright, Browser, Page, BrowserContext

from loguru import logger


class BrowserManager:
    """Manages browser automation with dynamic element discovery."""

    def __init__(self):
        self.playwright = None
        self.browser: Optional[Browser] = None
        self.context: Optional[BrowserContext] = None
        self.page: Optional[Page] = None

    async def start(self):
        """Start the browser."""
        self.playwright = await async_playwright().start()
        self.browser = await self.playwright.chromium.launch(headless=False)
        self.context = await self.browser.new_context()
        self.page = await self.context.new_page()
        logger.info("Browser started successfully")

    async def stop(self):
        """Stop the browser."""
        if self.page:
            await self.page.close()
        if self.context:
            await self.context.close()
        if self.browser:
            await self.browser.close()
        if self.playwright:
            await self.playwright.stop()
        logger.info("Browser stopped")

    async def navigate_to(self, url: str) -> bool:
        """Navigate to a URL."""
        if not self.page:
            return False

        try:
            await self.page.goto(url, wait_until="networkidle")
            logger.info(f"Navigated to {url}")
            return True
        except Exception as e:
            logger.error(f"Failed to navigate to {url}: {e}")
            return False

    async def get_page_content(self) -> Dict[str, Any]:
        """Get comprehensive page content and analysis."""
        if not self.page:
            return {"error": "No active page"}

        try:
            # Get basic page info
            url = self.page.url
            title = await self.page.title()

            # Get visible text content
            visible_text = await self._extract_visible_text()

            # Get interactive elements
            elements = await self._discover_interactive_elements()

            # Get page structure summary
            page_summary = await self._analyze_page_structure()

            return {
                "url": url,
                "title": title,
                "visible_text": visible_text,
                "elements": elements,
                "page_summary": page_summary
            }
        except Exception as e:
            logger.error(f"Error getting page content: {e}")
            return {"error": str(e)}

    async def _extract_visible_text(self) -> str:
        """Extract visible text from the page."""
        if not self.page:
            return ""

        try:
            # Get text from visible elements
            text_content = await self.page.evaluate("""
                () => {
                    const elements = document.querySelectorAll('*');
                    const visibleText = [];

                    for (const el of elements) {
                        // Check if element is visible
                        const rect = el.getBoundingClientRect();
                        const style = window.getComputedStyle(el);

                        if (rect.width > 0 && rect.height > 0 &&
                            style.display !== 'none' &&
                            style.visibility !== 'hidden' &&
                            style.opacity !== '0') {

                            const text = el.textContent?.trim();
                            if (text && text.length > 0) {
                                visibleText.push(text);
                            }
                        }
                    }

                    return visibleText.join(' ').replace(/\s+/g, ' ').substring(0, 2000);
                }
            """)
            return text_content
        except Exception as e:
            logger.error(f"Error extracting visible text: {e}")
            return ""

    async def _discover_interactive_elements(self) -> List[Dict[str, Any]]:
        """Discover interactive elements on the page."""
        if not self.page:
            return []

        try:
            elements = await self.page.evaluate("""
                () => {
                    const interactiveElements = [];
                    const allElements = document.querySelectorAll('*');

                    for (const el of allElements) {
                        // Check if element is interactive
                        const tagName = el.tagName.toLowerCase();
                        const role = el.getAttribute('role') || '';
                        const ariaRole = el.getAttribute('aria-role') || '';
                        const type = el.getAttribute('type') || '';
                        const clickableTags = ['a', 'button', 'input', 'select', 'textarea'];
                        const clickableTypes = ['submit', 'button', 'reset'];

                        let isInteractive = false;
                        let elementType = 'unknown';

                        // Check for clickable elements
                        if (clickableTags.includes(tagName)) {
                            isInteractive = true;
                            elementType = tagName;
                        }

                        // Check for input types
                        if (tagName === 'input' && clickableTypes.includes(type)) {
                            isInteractive = true;
                            elementType = `input-${type}`;
                        }

                        // Check for ARIA roles
                        if (['button', 'link', 'menuitem', 'tab'].includes(role) ||
                            ['button', 'link', 'menuitem', 'tab'].includes(ariaRole)) {
                            isInteractive = true;
                            elementType = role || ariaRole;
                        }

                        // Check for event listeners (basic heuristic)
                        if (el.onclick || el.onmousedown || el.onmouseup) {
                            isInteractive = true;
                        }

                        // Check visibility
                        const rect = el.getBoundingClientRect();
                        const style = window.getComputedStyle(el);
                        const isVisible = rect.width > 0 && rect.height > 0 &&
                                        style.display !== 'none' &&
                                        style.visibility !== 'hidden';

                        if (isInteractive && isVisible) {
                            const text = el.textContent?.trim() || '';
                            const ariaLabel = el.getAttribute('aria-label') || '';
                            const placeholder = el.getAttribute('placeholder') || '';
                            const value = el.getAttribute('value') || '';

                            // Generate semantic description
                            let description = text || ariaLabel || placeholder || value || elementType;

                            // Add context from parent elements
                            let parent = el.parentElement;
                            let context = [];
                            for (let i = 0; i < 3 && parent; i++) {
                                const parentText = parent.textContent?.trim();
                                if (parentText && parentText !== text) {
                                    context.push(parentText.substring(0, 50));
                                }
                                parent = parent.parentElement;
                            }

                            interactiveElements.push({
                                id: el.id || '',
                                className: el.className || '',
                                tagName: tagName,
                                type: elementType,
                                text: text,
                                ariaLabel: ariaLabel,
                                placeholder: placeholder,
                                description: description,
                                context: context.join(' | '),
                                boundingRect: {
                                    x: Math.round(rect.x),
                                    y: Math.round(rect.y),
                                    width: Math.round(rect.width),
                                    height: Math.round(rect.height)
                                },
                                attributes: {
                                    href: el.getAttribute('href') || '',
                                    src: el.getAttribute('src') || '',
                                    alt: el.getAttribute('alt') || '',
                                    title: el.getAttribute('title') || ''
                                }
                            });
                        }
                    }

                    return interactiveElements.slice(0, 50); // Limit results
                }
            """)
            return elements
        except Exception as e:
            logger.error(f"Error discovering interactive elements: {e}")
            return []

    async def _analyze_page_structure(self) -> Dict[str, Any]:
        """Analyze the overall page structure."""
        if not self.page:
            return {}

        try:
            structure = await self.page.evaluate("""
                () => {
                    const headings = document.querySelectorAll('h1, h2, h3, h4, h5, h6');
                    const forms = document.querySelectorAll('form');
                    const links = document.querySelectorAll('a[href]');
                    const buttons = document.querySelectorAll('button');
                    const inputs = document.querySelectorAll('input, textarea, select');

                    return {
                        headings: Array.from(headings).map(h => ({
                            level: parseInt(h.tagName.substring(1)),
                            text: h.textContent?.trim() || ''
                        })),
                        forms: forms.length,
                        links: links.length,
                        buttons: buttons.length,
                        inputs: inputs.length,
                        hasSearch: !!document.querySelector('input[type="search"], input[placeholder*="search" i]'),
                        hasLogin: !!document.querySelector('input[type="password"], [data-qa*="login" i]'),
                        hasNavigation: !!document.querySelector('nav, [role="navigation"]')
                    };
                }
            """)
            return structure
        except Exception as e:
            logger.error(f"Error analyzing page structure: {e}")
            return {}

    async def click_element(self, description: str) -> bool:
        """Click an element based on semantic description."""
        if not self.page:
            return False

        try:
            # Find element by semantic matching
            element_info = await self._find_element_by_description(description)
            if not element_info:
                logger.warning(f"Could not find element matching: {description}")
                return False

            # Click the element
            await self.page.click(f'[data-temp-id="{element_info["temp_id"]}"]')
            logger.info(f"Clicked element: {description}")
            return True

        except Exception as e:
            logger.error(f"Error clicking element: {e}")
            return False

    async def type_text(self, description: str, text: str) -> bool:
        """Type text into an element based on semantic description."""
        if not self.page:
            return False

        try:
            # Find element by semantic matching
            element_info = await self._find_element_by_description(description)
            if not element_info:
                logger.warning(f"Could not find input element matching: {description}")
                return False

            # Type into the element
            await self.page.fill(f'[data-temp-id="{element_info["temp_id"]}"]', text)
            logger.info(f"Typed text into element: {description}")
            return True

        except Exception as e:
            logger.error(f"Error typing text: {e}")
            return False

    async def _find_element_by_description(self, description: str) -> Optional[Dict[str, Any]]:
        """Find an element by semantic description."""
        if not self.page:
            return None

        try:
            # Add temporary IDs to elements for precise selection
            await self.page.evaluate("""
                () => {
                    const elements = document.querySelectorAll('*');
                    let tempId = 0;
                    elements.forEach(el => {
                        if (!el.hasAttribute('data-temp-id')) {
                            el.setAttribute('data-temp-id', tempId++);
                        }
                    });
                }
            """)

            # Get elements and find best match
            elements = await self._discover_interactive_elements()

            # Simple semantic matching (can be enhanced with LLM)
            description_lower = description.lower()

            for element in elements:
                element_text = (element.get('text', '') + ' ' +
                              element.get('ariaLabel', '') + ' ' +
                              element.get('placeholder', '') + ' ' +
                              element.get('description', '')).lower()

                # Check for keyword matches
                if any(keyword in element_text for keyword in description_lower.split()):
                    return element

            return None

        except Exception as e:
            logger.error(f"Error finding element by description: {e}")
            return None

    async def scroll(self, direction: str = "down", amount: int = 500) -> bool:
        """Scroll the page."""
        if not self.page:
            return False

        try:
            if direction == "down":
                await self.page.evaluate(f"window.scrollBy(0, {amount})")
            elif direction == "up":
                await self.page.evaluate(f"window.scrollBy(0, -{amount})")
            elif direction == "top":
                await self.page.evaluate("window.scrollTo(0, 0)")
            elif direction == "bottom":
                await self.page.evaluate("window.scrollTo(0, document.body.scrollHeight)")

            logger.info(f"Scrolled {direction}")
            return True
        except Exception as e:
            logger.error(f"Error scrolling: {e}")
            return False

    async def wait_for_load(self, timeout: int = 10000) -> bool:
        """Wait for page to load."""
        if not self.page:
            return False

        try:
            await self.page.wait_for_load_state("networkidle", timeout=timeout)
            return True
        except Exception as e:
            logger.error(f"Error waiting for page load: {e}")
            return False
