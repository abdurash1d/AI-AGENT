"""Page perception and analysis for autonomous decision making."""
from typing import Dict, List, Optional, Any
from loguru import logger


class PagePerception:
    """Analyzes page content for autonomous decision making."""

    def __init__(self, browser_manager):
        self.browser = browser_manager

    async def analyze_current_state(self) -> Dict[str, Any]:
        """Get comprehensive analysis of current page state."""
        page_content = await self.browser.get_page_content()

        if "error" in page_content:
            return {
                "error": page_content["error"],
                "can_proceed": False
            }

        # Analyze page type and context
        page_type = self._classify_page_type(page_content)
        actionable_elements = self._identify_actionable_elements(page_content)
        task_relevance = self._assess_task_relevance(page_content)

        return {
            "url": page_content.get("url", ""),
            "title": page_content.get("title", ""),
            "page_type": page_type,
            "actionable_elements": actionable_elements,
            "task_relevance": task_relevance,
            "visible_text_summary": page_content.get("visible_text", "")[:500],
            "can_proceed": True
        }

    def _classify_page_type(self, page_content: Dict[str, Any]) -> str:
        """Classify the type of page we're on."""
        url = page_content.get("url", "").lower()
        title = page_content.get("title", "").lower()
        text = page_content.get("visible_text", "").lower()

        # Email services
        if any(domain in url for domain in ["mail.", "gmail.", "yandex.", "outlook.", "yahoo."]):
            return "email"

        # Job boards
        if any(domain in url for domain in ["hh.ru", "linkedin.", "indeed.", "habr."]):
            return "job_board"

        # Food delivery
        if any(domain in url for domain in ["eda.", "delivery-club.", "uber-eats", "glovo."]):
            return "food_delivery"

        # Search engines
        if any(domain in url for domain in ["google.", "yandex.", "bing."]):
            if "search" in url or "q=" in url:
                return "search_results"
            return "search_engine"

        # Social media
        if any(domain in url for domain in ["facebook.", "twitter.", "instagram.", "vk."]):
            return "social_media"

        # Generic classification based on content
        if "login" in text or "sign in" in text or "войти" in text:
            return "login_page"

        if "search" in text or "поиск" in text:
            return "search_page"

        if "cart" in text or "корзина" in text or "checkout" in text:
            return "shopping_cart"

        return "generic"

    def _identify_actionable_elements(self, page_content: Dict[str, Any]) -> List[Dict[str, Any]]:
        """Identify elements that can be acted upon."""
        elements = page_content.get("elements", [])

        actionable = []
        for element in elements:
            element_type = element.get("type", "")
            text = element.get("text", "").lower()
            aria_label = element.get("ariaLabel", "").lower()
            description = element.get("description", "").lower()

            # Determine action type
            action_type = "unknown"
            if element_type in ["button", "input-submit", "input-button"]:
                action_type = "click"
            elif element_type in ["a", "link"]:
                action_type = "navigate"
            elif element_type in ["input", "textarea", "select"]:
                action_type = "input"

            # Determine semantic purpose
            purpose = self._classify_element_purpose(text, aria_label, description)

            actionable.append({
                "type": element_type,
                "action_type": action_type,
                "purpose": purpose,
                "text": element.get("text", ""),
                "description": element.get("description", ""),
                "bounding_rect": element.get("bounding_rect", {})
            })

        return actionable[:20]  # Limit results

    def _classify_element_purpose(self, text: str, aria_label: str, description: str) -> str:
        """Classify the purpose of an element."""
        combined_text = (text + " " + aria_label + " " + description).lower()

        # Navigation
        if any(word in combined_text for word in ["menu", "nav", "home", "главная"]):
            return "navigation"

        # Search
        if any(word in combined_text for word in ["search", "find", "поиск", "найти"]):
            return "search"

        # Login/Auth
        if any(word in combined_text for word in ["login", "sign in", "войти", "авторизация"]):
            return "login"

        # Actions
        if any(word in combined_text for word in ["submit", "send", "отправить", "сохранить"]):
            return "submit"

        if any(word in combined_text for word in ["delete", "remove", "удалить", "удалить"]):
            return "delete"

        if any(word in combined_text for word in ["add", "plus", "добавить"]):
            return "add"

        if any(word in combined_text for word in ["edit", "change", "изменить", "редактировать"]):
            return "edit"

        # Content types
        if any(word in combined_text for word in ["email", "message", "письмо", "сообщение"]):
            return "email"

        if any(word in combined_text for word in ["job", "vacancy", "работа", "вакансия"]):
            return "job"

        if any(word in combined_text for word in ["food", "order", "еда", "заказ"]):
            return "food_order"

        return "generic"

    def _assess_task_relevance(self, page_content: Dict[str, Any]) -> Dict[str, Any]:
        """Assess how relevant the current page is to potential tasks."""
        text = page_content.get("visible_text", "").lower()
        url = page_content.get("url", "").lower()

        relevance_scores = {
            "email_task": self._calculate_email_relevance(text, url),
            "job_task": self._calculate_job_relevance(text, url),
            "food_task": self._calculate_food_relevance(text, url),
            "general_task": 0.5  # Baseline relevance
        }

        # Determine most relevant task type
        most_relevant = max(relevance_scores.items(), key=lambda x: x[1])

        return {
            "scores": relevance_scores,
            "most_relevant_task": most_relevant[0],
            "confidence": most_relevant[1]
        }

    def _calculate_email_relevance(self, text: str, url: str) -> float:
        """Calculate relevance for email-related tasks."""
        email_keywords = ["email", "mail", "inbox", "письмо", "почта", "входящие"]
        spam_keywords = ["spam", "junk", "delete", "удалить", "спам"]

        base_score = 0.0

        # URL relevance
        if any(domain in url for domain in ["mail.", "gmail.", "yandex.", "outlook."]):
            base_score += 0.8

        # Content relevance
        email_matches = sum(1 for keyword in email_keywords if keyword in text)
        spam_matches = sum(1 for keyword in spam_keywords if keyword in text)

        content_score = min((email_matches + spam_matches) * 0.2, 0.6)
        base_score += content_score

        return min(base_score, 1.0)

    def _calculate_job_relevance(self, text: str, url: str) -> float:
        """Calculate relevance for job-related tasks."""
        job_keywords = ["job", "vacancy", "career", "работа", "вакансия", "резюме"]

        base_score = 0.0

        # URL relevance
        if any(domain in url for domain in ["hh.ru", "linkedin.", "indeed.", "habr."]):
            base_score += 0.8

        # Content relevance
        job_matches = sum(1 for keyword in job_keywords if keyword in text)
        content_score = min(job_matches * 0.15, 0.5)
        base_score += content_score

        return min(base_score, 1.0)

    def _calculate_food_relevance(self, text: str, url: str) -> float:
        """Calculate relevance for food delivery tasks."""
        food_keywords = ["food", "order", "delivery", "еда", "заказ", "доставка", "бургер", "пицца"]

        base_score = 0.0

        # URL relevance
        if any(domain in url for domain in ["eda.", "delivery-club.", "uber-eats"]):
            base_score += 0.8

        # Content relevance
        food_matches = sum(1 for keyword in food_keywords if keyword in text)
        content_score = min(food_matches * 0.2, 0.6)
        base_score += content_score

        return min(base_score, 1.0)
