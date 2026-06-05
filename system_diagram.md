# System Block Diagram — Bedtime Story Pipeline

```
┌─────────────────────────────────────────────────────────────┐
│                          USER                               │
│  "Tell me a story about a dragon afraid of fire"            │
└───────────────────────────┬─────────────────────────────────┘
                            │ story request (free text)
                            ▼
┌─────────────────────────────────────────────────────────────┐
│                   STORY CATEGORISER                         │
│  Prompt → LLM (gpt-3.5-turbo, temp 0.3)                    │
│  Output (JSON): category · tone · themes · protagonist_type │
│  e.g. { category: "fantasy", tone: "magical",               │
│          themes: ["courage","kindness"] }                   │
└───────────────────────────┬─────────────────────────────────┘
                            │ structured metadata
                            ▼
┌─────────────────────────────────────────────────────────────┐
│                      STORYTELLER                            │
│  System prompt : master children's storyteller persona      │
│  User prompt   : request + category strategy + tone guide   │
│                  + enforced 3-act structure                  │
│                  + judge feedback (on revision passes)       │
│  LLM call      : gpt-3.5-turbo, temp 0.8, max 1500 tokens  │
└───────────────────────────┬─────────────────────────────────┘
                            │ draft story
                            ▼
┌─────────────────────────────────────────────────────────────┐
│                       LLM JUDGE                             │
│  System prompt : children's literature editor persona       │
│  Evaluates 5 dimensions (each scored 1–10):                 │
│    • Age appropriateness   • Narrative arc completeness     │
│    • Engagement            • Theme integration              │
│    • Bedtime suitability                                    │
│  Output (JSON): scores · overall_score · strengths ·        │
│                 issues · revision_instructions · approved   │
│  LLM call      : gpt-3.5-turbo, temp 0.2 (deterministic)   │
└──────────────┬────────────────────────────┬─────────────────┘
               │                            │
         approved?                    NOT approved
     (overall ≥ 7.5)               (overall < 7.5)
               │                            │
               │               ┌────────────▼────────────┐
               │               │   REVISION FEEDBACK      │
               │               │   issues + instructions  │
               │               │   passed back to         │
               │               │   STORYTELLER (max 2×)   │
               │               └────────────┬────────────┘
               │                            │ revised draft
               │               ┌────────────▼────────────┐
               │               │   STORYTELLER (re-run)   │
               │               │   same flow, with        │
               │               │   judge_feedback injected│
               │               └────────────┬────────────┘
               │                            │ → back to JUDGE
               │
               ▼
┌─────────────────────────────────────────────────────────────┐
│                     FINAL STORY                             │
│  Printed to the user                                        │
└───────────────────────────┬─────────────────────────────────┘
                            │
                            ▼
┌─────────────────────────────────────────────────────────────┐
│                  USER REVISION LOOP                         │
│  User may request changes ("make the dragon funnier")       │
│  → apply_user_revision() sends original story + feedback    │
│    to LLM; only the requested parts change                  │
│  Loop continues until user presses Enter with no input      │
└───────────────────────────┬─────────────────────────────────┘
                            │
                            ▼
                      "Sweet dreams!"
```

## Data-flow summary

| Step | LLM call? | Temperature | Purpose |
|------|-----------|-------------|---------|
| Categoriser | Yes | 0.3 | Classify request → select strategy |
| Storyteller | Yes | 0.8 | Generate creative narrative |
| Judge | Yes | 0.2 | Score & produce structured feedback |
| Revision (auto) | Yes (Storyteller) | 0.8 | Fix judge-flagged issues (≤ 2 passes) |
| Revision (user) | Yes | 0.7 | Apply reader-requested edits |

## Key design decisions

- **Separate categoriser pass** — knowing the story type before generating lets the storyteller use a tailored strategy (e.g., "plant simple clues" for mystery vs. "consistent magical rules" for fantasy) rather than relying on the LLM to infer this from scratch.
- **Low-temperature judge** — scoring should be stable and reproducible; high temperature would cause the same story to receive wildly different scores on consecutive runs.
- **Structured JSON output from judge** — allows the revision loop to extract `revision_instructions` as a clean string and pass it back to the storyteller without any parsing ambiguity.
- **Max 2 auto-revisions** — balances quality improvement against latency and API cost.
- **User revision loop is unbounded** — the human reader is the ultimate judge; they can iterate as many times as they like.
