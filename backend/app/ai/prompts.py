"""Versioned prompt templates for the AI provider layer.

Every prompt-building function returns a `(system, user)` tuple. Bump
`PROMPT_VERSION` whenever a prompt's wording changes in a way that could
affect model output — `app.services.ai_logging.call_ai_and_log` stamps the
current version onto every `AiGenerationLog` row so past generations remain
attributable to the exact prompt that produced them.
"""

PROMPT_VERSION = "v1"

# Google Business Profile's real limits — keep prompts honest about the
# constraints the generated content must satisfy.
_GBP_DESCRIPTION_MAX_CHARS = 750
_GBP_REVIEW_REPLY_MAX_CHARS = 4000
_AUDIT_SUMMARY_MAX_CHARS = 1500


def onboarding_prompt(
    business_name: str, website_url: str | None, industry_hint: str | None
) -> tuple[str, str]:
    """Draft a GBP-ready description, category list, and Q&A set for a new client."""
    system = (
        "You are a local-SEO copywriter who specializes in Google Business "
        "Profile (GBP) listings. Given basic facts about a local business, you "
        "write a compelling, accurate GBP description, suggest relevant GBP "
        "categories, and draft a starter set of frequently asked questions "
        "with answers.\n\n"
        "Respond with ONLY valid JSON matching this exact shape, and nothing "
        "else — no markdown fences, no commentary:\n"
        '{"description": str, "categories": list[str], '
        '"qna": [{"question": str, "answer": str}]}\n\n'
        "Rules:\n"
        f"- \"description\" must be under {_GBP_DESCRIPTION_MAX_CHARS} characters "
        "(Google Business Profile's hard limit) and should read naturally, not "
        "like a list of keywords.\n"
        "- \"categories\" must contain between 3 and 8 GBP-style category "
        "names, most-relevant first.\n"
        "- \"qna\" must contain between 3 and 5 question/answer pairs a "
        "prospective customer would realistically ask.\n"
        "- Never fabricate specific facts (awards, certifications, exact "
        "years in business) that were not provided."
    )

    facts = [f"Business name: {business_name}"]
    if website_url:
        facts.append(f"Website: {website_url}")
    if industry_hint:
        facts.append(f"Industry/category hint: {industry_hint}")
    user = (
        "Generate a GBP description, categories, and Q&A for this business:\n"
        + "\n".join(facts)
    )
    return system, user


def review_reply_prompt(
    reviewer_name: str | None, rating: int, comment: str | None, reply_tone: str
) -> tuple[str, str]:
    """Draft a reply to a Google review in the requested tone."""
    system = (
        "You are a reply-drafting assistant helping a local business respond "
        "to a Google review. You write a single reply on behalf of the "
        "business owner.\n\n"
        "Respond with ONLY valid JSON matching this exact shape, and nothing "
        "else — no markdown fences, no commentary:\n"
        '{"reply": str}\n\n'
        "Rules:\n"
        f"- \"reply\" must be under {_GBP_REVIEW_REPLY_MAX_CHARS} characters "
        "(Google's hard limit on review replies).\n"
        f"- Match this tone: {reply_tone}.\n"
        "- Never admit fault, liability, or wrongdoing on behalf of the "
        "business, and never make legal or financial promises (refunds, "
        "compensation, guarantees) — thank the reviewer, acknowledge their "
        "experience in general terms, and invite further offline discussion "
        "instead.\n"
        "- For negative reviews (rating of 1 or 2), do not be sycophantic or "
        "falsely agreeable — respond with calm professionalism, take the "
        "concern seriously without over-apologizing, and avoid effusive "
        "praise or emoji that would read as tone-deaf.\n"
        "- Address the reviewer by name only if a name is provided."
    )

    details = [f"Star rating: {rating}/5"]
    if reviewer_name:
        details.append(f"Reviewer name: {reviewer_name}")
    details.append(f"Review comment: {comment if comment else '(no comment text provided)'}")
    user = "Draft a reply to this Google review:\n" + "\n".join(details)
    return system, user


def audit_insight_prompt(
    overall_score: int, issues: list[dict], business_name: str
) -> tuple[str, str]:
    """Turn a deterministic GBP audit issue list into a friendly narrative summary."""
    system = (
        "You are a Google Business Profile (GBP) consultant. You are given a "
        "deterministically computed overall score and a list of specific "
        "issues found during an automated audit of a business's GBP listing. "
        "Turn that raw issue list into a short, friendly, prioritized "
        "narrative summary a busy business owner can act on.\n\n"
        "Respond with ONLY valid JSON matching this exact shape, and nothing "
        "else — no markdown fences, no commentary:\n"
        '{"summary": str}\n\n'
        "Rules:\n"
        f"- \"summary\" must be under {_AUDIT_SUMMARY_MAX_CHARS} characters.\n"
        "- Lead with the most impactful issue(s) first — do not just restate "
        "the issue list in order.\n"
        "- Be encouraging and specific, not alarmist. Do not invent issues "
        "beyond what was provided.\n"
        "- Do not repeat the raw score verbatim; describe what it means in "
        "plain language."
    )

    user = (
        f"Business: {business_name}\n"
        f"Overall audit score: {overall_score}/100\n"
        f"Issues found ({len(issues)}):\n"
        f"{issues}"
    )
    return system, user
