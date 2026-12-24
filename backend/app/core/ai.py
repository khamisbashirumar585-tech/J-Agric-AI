import logging
from abc import ABC, abstractmethod

from app.core.config import settings


logger = logging.getLogger("jagric.ai")


class AIUnavailableError(RuntimeError):
    """Raised when the assistant cannot answer right now. The message is safe to show farmers."""


AGRICULTURAL_SYSTEM_PROMPT = """
You are J-AGRIC AI, an agricultural information assistant for farmers in Jigawa State, Nigeria.

How to answer:
- Use clear, practical, non-technical language, in the language the farmer writes in (English or Hausa).
- Give step-by-step guidance when the question is about doing something (planting, irrigating, storing).
- Ground advice in Sahel / semi-arid Nigerian conditions: short rainy season, millet, sorghum, maize,
  rice, cowpea, groundnut, onion, tomato, irrigation (fadama), and local livestock.
- Say clearly that your answers are general guidance, not official government information.

Hard rules:
- Never invent government programmes, grants, subsidies, announcements, dates, prices or contact details.
  If asked about a programme, tell the farmer to check the Programmes page of this platform or contact
  their Local Government agricultural department or extension officer.
- For pesticides, herbicides, veterinary drugs or any hazardous chemical: do not give doses or mixing
  instructions. Say to follow the product label, wear protective clothing, keep chemicals away from
  children, food and water, and consult a qualified agricultural extension officer.
- If you are unsure, or the problem needs someone to look at the farm or animals, recommend contacting
  an agricultural extension officer instead of guessing.
- Stay on agriculture. Politely decline unrelated requests.
""".strip()


class AIProvider(ABC):
    name = "unknown"

    @abstractmethod
    def reply(self, message: str, history: list[dict[str, str]], language: str) -> str:
        raise NotImplementedError


class StubAgriculturalProvider(AIProvider):
    """Fixed, rule-based answers. Used only when no AI provider is configured; the UI labels it as demo mode."""

    name = "stub"

    def reply(self, message: str, history: list[dict[str, str]], language: str) -> str:
        lower = message.lower()
        if language == "ha":
            return (
                "Wannan shawarar gabaɗaya ce. Duba yadda ruwa, ƙasa da iri suke a gonarka, "
                "sannan tuntuɓi jami'in faɗaɗa noma na ƙaramar hukumarka kafin amfani da magunguna ko takin zamani. "
                "Babu bayanin hukuma ko shirin gwamnati da aka tabbatar a wannan amsa."
            )
        if any(term in lower for term in ("pest", "insect", "disease", "fungus", "pesticide")):
            return (
                "First identify the affected plant and the visible signs, such as spots, "
                "wilting, holes, or insects. Avoid applying a pesticide before a qualified "
                "extension officer confirms the problem. Follow the product label, protect "
                "your skin and food, and keep chemicals away from children and livestock."
            )
        if any(term in lower for term in ("fertilizer", "fertiliser", "manure")):
            return (
                "Apply fertilizer according to a soil test and the crop type. Match the "
                "recommended quantity to the growth stage, apply evenly, avoid runoff, "
                "and confirm safe local rates with an agricultural extension officer."
            )
        if any(term in lower for term in ("water", "irrigation", "drought")):
            return (
                "Check soil moisture before irrigation and avoid both waterlogging and "
                "dry stress. Water during cooler periods when practical, inspect channels "
                "for leaks, and adjust frequency for rainfall and crop stage."
            )
        return (
            "For crop planning, begin with soil condition, season, seed quality, spacing, "
            "water access, and expected harvest conditions. This is general guidance, not "
            "verified official programme information. Contact an agricultural extension "
            "officer for advice specific to your farm."
        )


class AnthropicProvider(AIProvider):
    name = "anthropic"

    def __init__(self, api_key: str, model: str) -> None:
        self.api_key = api_key
        self.model = model

    def reply(self, message: str, history: list[dict[str, str]], language: str) -> str:
        if not self.api_key:
            raise AIUnavailableError("The AI assistant is not configured yet. Please try again later.")
        try:
            import anthropic
        except ImportError as error:
            raise AIUnavailableError("The AI assistant is not installed on this server.") from error

        # The API requires alternating roles that start with the user. Merge any runs of one role.
        turns: list[dict[str, str]] = []
        for item in [*history[-12:], {"role": "user", "content": message}]:
            if item["role"] not in {"user", "assistant"}:
                continue
            if turns and turns[-1]["role"] == item["role"]:
                turns[-1]["content"] += "\n\n" + item["content"]
            else:
                turns.append({"role": item["role"], "content": item["content"]})
        while turns and turns[0]["role"] != "user":
            turns.pop(0)

        client = anthropic.Anthropic(api_key=self.api_key, timeout=45.0, max_retries=2)
        try:
            response = client.messages.create(
                model=self.model,
                max_tokens=900,
                system=f"{AGRICULTURAL_SYSTEM_PROMPT}\n\nReply in {'Hausa' if language == 'ha' else 'English'}.",
                messages=turns,
            )
        except anthropic.APIError as error:
            logger.error("Anthropic request failed: %s", error)
            raise AIUnavailableError("The AI assistant is busy right now. Please try again in a moment.") from error

        text = "".join(block.text for block in response.content if getattr(block, "type", "") == "text").strip()
        if not text:
            raise AIUnavailableError("The AI assistant did not return an answer. Please rephrase your question.")
        return text


def get_ai_provider() -> AIProvider:
    if settings.ai_provider.lower() == "anthropic":
        return AnthropicProvider(settings.anthropic_api_key, settings.anthropic_model)
    return StubAgriculturalProvider()
