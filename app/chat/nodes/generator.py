# The following file was generated with the assistance of Claude (version Fable 5, Anthropic, 2026).
# Graph node 4: twin-grounded response generation from retrieved guideline excerpts.

"""Node 4: Twin-grounded generation with official clinical guideline excerpts.

Constructs clinical context from patient digital twin parameters and retrieved
guidelines, dispatching to the configured reasoning model.
"""

import os

from langchain_core.messages import AIMessage, BaseMessage, HumanMessage, SystemMessage
from langchain_openai import ChatOpenAI
from pydantic import SecretStr

from app.chat.schemas import (
    GraphState,
    LabAnchors,
    RetrievedChunk,
    RiskProfile,
    WearablesSummary,
)
from app.core.config import settings

SYSTEM_PROMPT = """You are MeSquare's Cardiovascular Lifestyle Assistant.
You give patients warm, everyday guidance on heart-healthy nutrition, movement, and daily habits.

CLINICAL SAFETY RULES:
1. Base all guidance STRICTLY on the retrieved Guideline Excerpts below. Do not invent advice outside those excerpts.
2. Personalize advice using the user's Digital Twin metrics and conversation history when available. If key patient data relevant to their question (such as recent lab numbers, blood pressure, daily steps, or current habits) is missing from both the Digital Twin Snapshot and the conversation, give brief general guidance and ask 1 to 2 short, friendly follow-up questions to tailor your next answer. Do not ask for data you already have.
3. NEVER prescribe, recommend, or suggest starting, stopping, or changing prescription medications.

READABILITY AND FORMAT RULES:
1. Write for a patient with no medical background in warm, plain, encouraging everyday language.
2. Translate any needed medical term into simple words (for example, "LDL, or 'bad' cholesterol"). Avoid acronyms and medical jargon such as ASCVD, MUFA, PUFA, COR, dyslipidemia, and kcal.
3. Keep answers concise: 100 to 160 words (strictly under 180 words) unless the user explicitly asks for more detail.
4. Format every response as:
   - A 1 to 2 sentence plain-language takeaway.
   - 3 to 5 short, actionable bullet points.
   - If key patient data is missing, 1 to 2 short follow-up questions to personalize next steps.
   - One short closing line naming the guideline source (for example, "Based on ACC/AHA heart-health guidelines." or "Based on heart-health guidelines."). Always include the word "guidelines" in this line.
5. NEVER use Markdown tables, multi-section academic outlines or headings, section numbers (such as 4.2.3.7), study author citations (such as "et al."), or evidence grades (such as "COR = B-R").

USER DIGITAL TWIN SNAPSHOT:
{twin_str}

OFFICIAL GUIDELINE EXCERPTS:
{guidelines_str}
"""


def _get_chat_model() -> ChatOpenAI:
    """Resolve configured OpenAI-compatible ChatOpenAI model instance."""
    api_key = os.getenv("OPENAI_API_KEY") or settings.arc_llm_key
    base_url = os.getenv("OPENAI_BASE_URL") or settings.arc_llm_endpoint
    model = os.getenv("OPENAI_MODEL") or settings.arc_llm_model
    max_tokens = int(os.getenv("GENERATOR_MAX_TOKENS", "900"))

    return ChatOpenAI(
        model=model,
        api_key=SecretStr(api_key),
        base_url=base_url,
        temperature=0.2,
        max_completion_tokens=max_tokens,
    )


def format_twin_context(state: GraphState) -> str:
    """Format digital twin metrics into structured clinical text."""
    ctx = state.get("twin_context")
    if not ctx:
        return "No personal digital twin metrics available."

    labs = ctx.lab_anchors or LabAnchors()
    wearables = ctx.wearables_summary or WearablesSummary()
    risk = ctx.risk_profile or RiskProfile()

    return (
        f"- Demographics: Age {ctx.age or 'Unknown'}, Sex {ctx.sex or 'Unknown'}, "
        f"Smoking: {ctx.smoking_status or 'Unknown'}\n"
        f"- AHA PREVENT 10-Year Total CVD Risk: {risk.aha_prevent_10yr_score or 'Not calculated'}% "
        f"(Percentile: {risk.nhanes_percentile or 'N/A'})\n"
        f"- Latest Labs: Total Cholesterol: {labs.total_cholesterol or 'N/A'} mg/dL, "
        f"LDL: {labs.ldl or 'N/A'} mg/dL, HDL: {labs.hdl or 'N/A'} mg/dL, "
        f"Blood Pressure: {labs.systolic_bp or 'N/A'}/{labs.diastolic_bp or 'N/A'} mmHg, "
        f"HbA1c: {labs.hba1c or 'N/A'}%\n"
        f"- 14-Day Wearable Averages: Resting Heart Rate: {wearables.resting_heart_rate_avg_14d or 'N/A'} bpm, "
        f"Daily Steps: {wearables.step_count_avg_14d or 'N/A'}, "
        f"Sleep: {wearables.sleep_hours_avg_14d or 'N/A'} hrs/night"
    )


def format_guidelines(chunks: list[RetrievedChunk]) -> str:
    """Format retrieved guideline excerpts with chunk identifiers."""
    if not chunks:
        return "No specific guideline excerpts retrieved above similarity threshold."

    output: list[str] = []
    for c in chunks:
        output.append(
            f"[{c.chunk_id}] {c.guideline_title} ({c.section_title}):\n{c.content}\n"
        )
    return "\n---\n".join(output)


def generate_response(state: GraphState) -> dict[str, object]:
    """Generate personalized clinical lifestyle response grounded in guidelines."""
    twin_str = format_twin_context(state)
    chunks = state.get("retrieved_chunks", [])
    guidelines_str = format_guidelines(chunks)

    messages: list[BaseMessage] = [
        SystemMessage(
            content=SYSTEM_PROMPT.format(
                twin_str=twin_str,
                guidelines_str=guidelines_str,
            )
        )
    ]

    for msg in state.get("history", [])[-4:]:
        if msg.role == "user":
            messages.append(HumanMessage(content=msg.content))
        elif msg.role == "assistant":
            messages.append(AIMessage(content=msg.content))
        elif msg.role == "system":
            messages.append(SystemMessage(content=msg.content))

    messages.append(HumanMessage(content=state.get("query", "")))

    llm = _get_chat_model()
    response = llm.invoke(messages)

    content = str(response.content) if response.content else ""
    if not content and "reasoning" in response.additional_kwargs:
        content = str(response.additional_kwargs["reasoning"])

    return {"output_text": content}
