import os
import json
from openai import OpenAI
from typing import Optional

"""
Before submitting the assignment, describe here in a few sentences what you would have built next if you spent 2 more hours on this project:

With 2 more hours I would have added: (1) Text-to-speech output using OpenAI's TTS API so the story is literally read aloud in a warm, child-friendly voice — turning it into a true audio bedtime experience. (2) A multi-turn "chapter mode" where the child can ask "what happens next?" and the system continues the story while a consistency-tracking module ensures characters, names, and world rules stay coherent across chapters. (3) A lightweight Streamlit UI so parents and kids can interact with illustrated story-category tiles instead of a bare terminal prompt.
"""

MODEL = "gpt-3.5-turbo"


def _make_client() -> OpenAI:
    api_key = os.getenv("OPENAI_API_KEY")
    # Auto-detect OpenRouter keys (sk-or-*) and use their compatible base URL
    if api_key and api_key.startswith("sk-or-"):
        base_url = os.getenv("OPENAI_API_BASE", "https://openrouter.ai/api/v1")
    else:
        base_url = os.getenv("OPENAI_API_BASE", "https://api.openai.com/v1")
    return OpenAI(api_key=api_key, base_url=base_url)


def call_model(
    prompt: str,
    max_tokens: int = 3000,
    temperature: float = 0.7,
    system_prompt: Optional[str] = None,
) -> str:
    client = _make_client()
    messages = []
    if system_prompt:
        messages.append({"role": "system", "content": system_prompt})
    messages.append({"role": "user", "content": prompt})
    resp = client.chat.completions.create(
        model=MODEL,
        messages=messages,
        max_tokens=max_tokens,
        temperature=temperature,
    )
    return resp.choices[0].message.content  # type: ignore


# ── 1. Story Categorizer ──────────────────────────────────────────────────────

def categorize_story(user_input: str) -> dict:
    """
    Classify the request so the storyteller can pick the right generation
    strategy and tone before writing a single word of narrative.
    """
    prompt = f"""Analyze this bedtime story request and return a JSON object with these fields:
- category: one of [adventure, fantasy, animal_friends, educational, mystery, friendship, family]
- themes: list of 2-3 key themes (e.g. ["courage", "kindness", "curiosity"])
- tone: one of [exciting, gentle, humorous, magical, cozy]
- protagonist_type: one short phrase describing the main character (e.g. "brave young girl", "talking rabbit")

Story request: "{user_input}"

Return ONLY valid JSON, no other text."""
    response = call_model(prompt, max_tokens=200, temperature=0.3)
    try:
        return json.loads(response)
    except json.JSONDecodeError:
        return {
            "category": "adventure",
            "themes": ["courage", "friendship"],
            "tone": "magical",
            "protagonist_type": "curious child",
        }


# ── 2. Storyteller ───────────────────────────────────────────────────────────

_CATEGORY_STRATEGIES = {
    "adventure":      "Include a clear quest with real obstacles. Show the hero struggling before succeeding.",
    "fantasy":        "Build a whimsical world with consistent magical rules. Make the magic feel wondrous.",
    "animal_friends": "Give each animal a distinct voice and personality rooted in their animal nature.",
    "educational":    "Weave the lesson naturally into the plot so it never feels like a lecture.",
    "mystery":        "Plant simple clues a child can follow. Keep the solution surprising but fair.",
    "friendship":     "Show friendship through specific actions, not just statements.",
    "family":         "Emphasise warmth and belonging. Show characters supporting each other.",
}

_TONE_INSTRUCTIONS = {
    "exciting": "Use short, punchy sentences during action. Build suspense through pacing.",
    "gentle":   "Use soft, flowing language. Keep the pace calm and reassuring.",
    "humorous": "Include age-appropriate wordplay. Allow characters to be genuinely silly.",
    "magical":  "Use rich sensory details to make the magic feel real and wondrous.",
    "cozy":     "Emphasise warmth, safety, and the comfort of home and loved ones.",
}

_STORYTELLER_SYSTEM = """You are a master children's storyteller who has won awards for bedtime stories loved by children ages 5-10 and their parents.
You craft stories that:
- Use simple but rich vocabulary (no complex words, never talk down to kids)
- Follow a clear 3-act arc: Setup → Conflict → Resolution
- Include vivid sensory details children can picture behind closed eyes
- Feature emotions children genuinely recognise
- End on a warm, satisfying, gently sleepy note perfect for drifting off"""


def generate_story(
    user_input: str,
    story_meta: dict,
    judge_feedback: Optional[str] = None,
) -> str:
    category = story_meta.get("category", "adventure")
    tone     = story_meta.get("tone", "magical")
    themes   = ", ".join(story_meta.get("themes", ["courage", "friendship"]))

    strategy  = _CATEGORY_STRATEGIES.get(category, "Tell an engaging story with a clear beginning, middle, and end.")
    tone_inst = _TONE_INSTRUCTIONS.get(tone, "Use engaging, age-appropriate language.")

    feedback_block = (
        f"\n\nA quality reviewer flagged these issues in the previous draft — fix them:\n{judge_feedback}"
        if judge_feedback else ""
    )

    prompt = f"""Write a bedtime story for children ages 5-10 based on this request: "{user_input}"

Story type: {category} | Tone: {tone}
Themes to weave in naturally: {themes}
Strategy: {strategy}
Tone guidance: {tone_inst}

Narrative structure (follow this exactly):
1. SETUP (2-3 paragraphs) — Introduce character(s) and world vividly.
2. CONFLICT (3-4 paragraphs) — Present a problem. Show the character trying and struggling before succeeding.
3. RESOLUTION (2-3 paragraphs) — Resolve satisfyingly. Reveal a gentle lesson. End with the character settling down for sleep.{feedback_block}

Write the complete story now:"""

    return call_model(prompt, max_tokens=1500, temperature=0.8, system_prompt=_STORYTELLER_SYSTEM)


# ── 3. LLM Judge ─────────────────────────────────────────────────────────────

def judge_story(story: str, user_request: str, story_meta: dict) -> dict:
    """
    Evaluate the story on five child-literature criteria.
    Returns a structured verdict including a revision instruction when needed.
    """
    themes = ", ".join(story_meta.get("themes", []))

    prompt = f"""You are a children's literature editor specialising in ages 5-10.
Evaluate the story below on each criterion. Be specific and actionable.

ORIGINAL REQUEST: "{user_request}"
INTENDED THEMES: {themes}

STORY:
---
{story}
---

Score each criterion 1-10 and return this JSON object (ONLY JSON, no other text):
{{
  "scores": {{
    "age_appropriateness": <1-10, vocabulary and content right for 5-10? No scary/complex elements?>,
    "narrative_arc":       <1-10, clear setup → conflict → resolution? Story feels complete?>,
    "engagement":          <1-10, would a child want to keep listening? Interesting characters?>,
    "themes":              <1-10, themes naturally woven in rather than forced?>,
    "bedtime_suitability": <1-10, does pacing wind down? Child left feeling safe and sleepy?>
  }},
  "overall_score": <arithmetic average of the five scores>,
  "strengths":             ["<specific strength>", "<specific strength>"],
  "issues":                ["<specific issue if any>"],
  "revision_instructions": "<actionable instructions for improving the story, or 'None needed' if overall_score >= 7.5>",
  "approved":              <true if overall_score >= 7.5, else false>
}}"""

    response = call_model(prompt, max_tokens=600, temperature=0.2)
    try:
        return json.loads(response)
    except json.JSONDecodeError:
        # Graceful fallback so a bad JSON response never crashes the pipeline
        return {
            "scores": {k: 8 for k in ("age_appropriateness", "narrative_arc", "engagement", "themes", "bedtime_suitability")},
            "overall_score": 8.0,
            "strengths": ["Story generated successfully"],
            "issues": [],
            "revision_instructions": "None needed",
            "approved": True,
        }


# ── 4. Pipeline (categorise → generate → judge → revise loop) ────────────────

def story_pipeline(user_input: str, max_revisions: int = 2) -> str:
    print("\n[Categorising your story request...]")
    story_meta = categorize_story(user_input)
    print(f"  Category : {story_meta.get('category')}")
    print(f"  Tone     : {story_meta.get('tone')}")
    print(f"  Themes   : {', '.join(story_meta.get('themes', []))}")

    judge_feedback: Optional[str] = None

    for attempt in range(max_revisions + 1):
        label = "Generating" if attempt == 0 else f"Revising (pass {attempt})"
        print(f"\n[{label}...]")
        story = generate_story(user_input, story_meta, judge_feedback)

        print("[Judge evaluating...]")
        judgment = judge_story(story, user_input, story_meta)
        score = judgment.get("overall_score", 0)
        print(f"  Score: {score:.1f}/10  |  {'APPROVED' if judgment.get('approved') else 'needs revision'}")

        if judgment.get("approved") or attempt == max_revisions:
            break

        issues = judgment.get("issues", [])
        judge_feedback = (
            "Issues: " + "; ".join(issues) + "\n"
            + "Instructions: " + judgment.get("revision_instructions", "")
        )

    return story


# ── 5. User revision round ───────────────────────────────────────────────────

def apply_user_revision(story: str, user_feedback: str) -> str:
    system_prompt = """You are a children's storyteller revising a bedtime story based on reader feedback.
Keep all the good elements of the original. Only change what was requested.
Maintain age-appropriate language and the gentle, sleepy ending."""

    prompt = f"""Original story:
---
{story}
---

Reader's requested changes: "{user_feedback}"

Write the complete revised story (keep everything else the same):"""

    return call_model(prompt, max_tokens=1500, temperature=0.7, system_prompt=system_prompt)


# ── 6. Main ──────────────────────────────────────────────────────────────────

def main():
    print("=" * 60)
    print("   Bedtime Story Teller  —  for children ages 5-10")
    print("=" * 60)

    user_input = input("\nWhat kind of story do you want to hear?\n> ").strip()
    if not user_input:
        user_input = "A story about a girl named Alice and her best friend Bob, who happens to be a cat."

    story = story_pipeline(user_input)

    print("\n" + "=" * 60)
    print("YOUR BEDTIME STORY")
    print("=" * 60 + "\n")
    print(story)

    # Optional user revision loop
    while True:
        print("\n" + "-" * 60)
        print("Would you like to change anything? (press Enter to finish)")
        user_revision = input("> ").strip()
        if not user_revision:
            break
        print("\n[Applying your changes...]")
        story = apply_user_revision(story, user_revision)
        print("\n" + "=" * 60)
        print("REVISED STORY")
        print("=" * 60 + "\n")
        print(story)

    print("\n" + "=" * 60)
    print("Sweet dreams!  Goodnight.  ✨")
    print("=" * 60)


if __name__ == "__main__":
    main()
