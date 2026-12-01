"""Forward Defuser: fact-check a viral forward and draft a reply that keeps the peace."""

import html
import json
import os
import re
import urllib.parse
import urllib.request

from pydantic import BaseModel, Field
from strands import Agent, tool
from strands.models import BedrockModel

WIKI_API = "https://en.wikipedia.org/w/api.php"
USER_AGENT = "forward-defuser/0.1 (hackathon demo)"

SYSTEM_PROMPT = """You are Forward Defuser. A user pastes a viral message forwarded in a family chat group.

Your job:
1. Split the message into separate, checkable factual claims. Ignore greetings, emojis and "forward to 10 people" lines.
2. For each claim, research it with your tools before judging. Search, then read the most relevant article.
   Never give a verdict from memory alone. Cite only URLs of articles you read that directly
   discuss the claim's subject; never cite an unrelated article. If no article covers it, cite none.
3. Give each claim a verdict: TRUE, FALSE, MISLEADING (a grain of truth, wrong conclusion) or UNVERIFIED.
   A claim of an official announcement, ranking or medical cure that your research finds no support for
   is FALSE, not UNVERIFIED: such events would be widely documented. Use UNVERIFIED only for genuinely
   obscure or unknowable claims.
4. Write a short reply the user can paste back into the family group. It must be:
   - warm and respectful to the elder who sent it (no mocking, no "fake news!" shouting),
   - firm on the facts, with one source link,
   - under 80 words, in plain English, with no emojis,
   - ending with something kind that keeps the family peace.
Be concise. Do not invent sources."""


class ClaimCheck(BaseModel):
    claim: str = Field(description="The claim, restated in one sentence")
    verdict: str = Field(description="TRUE, FALSE, MISLEADING or UNVERIFIED")
    explanation: str = Field(description="One or two sentences on why")
    sources: list[str] = Field(description="URLs actually consulted")


class DefuseReport(BaseModel):
    overall: str = Field(description="One-line overall verdict on the forward")
    claims: list[ClaimCheck]
    family_reply: str = Field(description="Ready-to-send reply for the family group")


def _get_json(params: dict) -> dict:
    url = f"{WIKI_API}?{urllib.parse.urlencode({**params, 'format': 'json'})}"
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=10) as resp:
        return json.load(resp)


@tool
def search_encyclopedia(query: str) -> str:
    """Search Wikipedia for articles relevant to a claim. Returns titles, snippets and URLs.

    Args:
        query: Short search query describing the claim
    """
    data = _get_json({"action": "query", "list": "search", "srsearch": query, "srlimit": 5})
    hits = data.get("query", {}).get("search", [])
    if not hits:
        return "No results."
    lines = []
    for h in hits:
        snippet = html.unescape(h["snippet"].replace('<span class="searchmatch">', "").replace("</span>", ""))
        url = "https://en.wikipedia.org/wiki/" + urllib.parse.quote(h["title"].replace(" ", "_"))
        lines.append(f"- {h['title']} ({url}): {snippet}")
    return "\n".join(lines)


@tool
def read_article(title: str) -> str:
    """Read the introduction of a Wikipedia article by exact title.

    Args:
        title: Exact article title from search results
    """
    data = _get_json({
        "action": "query", "prop": "extracts", "explaintext": 1,
        "redirects": 1, "titles": title, "exchars": 4000,
    })
    pages = data.get("query", {}).get("pages", {})
    for page in pages.values():
        if "extract" in page:
            return page["extract"]
    return "Article not found."


def build_agent(callback_handler=None) -> Agent:
    model = BedrockModel(
        model_id=os.environ.get("MODEL_ID", "global.amazon.nova-2-lite-v1:0"),
        region_name=os.environ.get("AWS_REGION", "us-east-1"),
    )
    kwargs = {"callback_handler": callback_handler} if callback_handler is not None else {}
    return Agent(
        model=model,
        system_prompt=SYSTEM_PROMPT,
        tools=[search_encyclopedia, read_article],
        **kwargs,
    )


def defuse(forward: str, callback_handler=None) -> DefuseReport:
    agent = build_agent(callback_handler)
    result = agent(
        f"Here is the forwarded message:\n\n---\n{forward}\n---",
        structured_output_model=DefuseReport,
    )
    report = result.structured_output
    # Some models emit literal \uXXXX and \" escapes inside structured strings.
    fixed = re.sub(r"\\\\u([0-9a-fA-F]{4})", lambda m: chr(int(m.group(1), 16)), report.model_dump_json())
    fixed = fixed.replace('\\\\\\"', '\\"')
    return DefuseReport.model_validate_json(fixed.encode("utf-16", "surrogatepass").decode("utf-16"))
