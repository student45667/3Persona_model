
# Three AI Personas — Design · Build · Validate

🌐 **[View interactive version](https://htmlpreview.github.io/?https://github.com/student45667/3Persona_model/blob/main/ai_three_personas.html)**

copy this link to display interactive html in other platforms:
https://htmlpreview.github.io/?https://github.com/student45667/3Persona_model/blob/main/ai_three_personas.html

> A structured three-session AI workflow for software projects.
> One AI designs. One AI builds. One AI validates the build matches the design.

---

![Workflow Overview](1.png)

![Session Flow](2.png)

![Prompts and Handoff](3.png)

---

## The Problem With One AI Session

When you ask a single AI session to both design a system and implement it, something breaks. The model oscillates between thinking like an architect and thinking like a coder. Architectural decisions bleed into code. Implementation details corrupt the design. History accumulates and the context window fills with irrelevant turns. By the time you ask for a third block of code, the model has lost track of the first block's spec.

This is not a model failure — it is a workflow failure. The fix is separation of concerns, applied to AI sessions the same way it is applied to software.

---

## The Solution — Three Focused Sessions

Each session has one role, one input contract, one output format. No overlap.

| Session | Persona | Input | Output |
|---|---|---|---|
| **A** | Senior System Architect | Plain English description | Structured JSON spec |
| **B** | Senior Software Engineer | JSON spec from Session A | Working code per block |
| **C** | QA Engineer + Architect | JSON spec + Coder's code | PASS or amendment JSON |

The sessions never share history. Each one is loaded fresh with its own system prompt. Data flows between them as structured text — not conversation.

---

## Why Separate Sessions Work

**Persona drift is real.** A model asked to design and then immediately implement starts skipping the design. It hallucinates structure rather than deriving it from stated requirements. Separate sessions prevent this — the Architect cannot write code, the Coder cannot change the spec.

**Context pollution degrades quality.** Coding tokens crowd out architectural reasoning. The longer a mixed session runs, the worse both outputs get. Separate sessions keep each context window clean and focused.

**Structured handoff enforces accountability.** The JSON block passing from Architect to Coder is a contract. The Coder cannot hallucinate fields that were not specified. The Reviewer compares code against the same JSON mechanically. Every deviation is visible.

---

## The Workflow

```
YOUR PROJECT IDEA  (plain English)
        │
        ▼
SESSION A — ARCHITECT
  Defines system blocks, I/O specs, dependencies, error handling
  Output: JSON spec wrapped in ===ARCHITECT_OUTPUT_START=== markers
        │
        ▼
SESSION B — CODER
  Reads JSON spec, implements one block at a time
  Readability first — simplest working solution, type hints, inline comments
  Output: production-ready code per block
        │
        ▼
SESSION C — REVIEWER
  Receives original JSON spec + Coder's code
  Validates: I/O match, functionality coverage, error handling, dependencies
  Output: PASS  or  amendment JSON with specific fix instructions
        │
   ┌────┴────┐
 PASS      FAIL
   │          │
Next block   SESSION B re-implements
             SESSION C reviews again
```

The loop continues block by block until every component passes the Reviewer's checklist. Only then does the workflow move to the next block.

---

## The Handoff Protocol — JSON Markers

Every data transfer between sessions uses the same marker convention:

```
===ARCHITECT_OUTPUT_START===
{
  "system_name": "YourSystem",
  "blocks": [
    {
      "name": "BlockName",
      "purpose": "what this block does",
      "inputs":  { "type": "object", "required": true, "constraints": "..." },
      "outputs": { "type": "object", "schema": "{ result: bool, data: ... }" },
      "functionality": [ "point 1", "point 2" ],
      "error_handling": "raise ValueError with message on invalid input",
      "dependencies": ["OtherBlock"],
      "implementation_notes": "use standard library, no external deps"
    }
  ]
}
===ARCHITECT_OUTPUT_END===
```

**Why JSON?** All LLMs parse it natively. It enforces structure — the Coder cannot invent fields. The Reviewer compares against it programmatically. It is version-controllable, diff-friendly, and can feed automated code generators downstream.

The Coder's output is similarly wrapped:

```
===CODER_OUTPUT_START===
def block_name(data: dict) -> dict:
    """Implements: BlockName from Session A spec"""
    ...
===CODER_OUTPUT_END===
```

The Reviewer receives both blocks and compares them against the checklist.

---

## The Three Prompts

Each prompt is a single text block — paste it into a fresh AI session to activate that persona.

### Session A — Architect Prompt

The Architect is instructed to think in terms of blocks, not code. It must output both a human-readable explanation and the structured JSON. It is explicitly told: *implementation comes from Session B*. This prevents the model from jumping ahead.

Key output requirements enforced by the prompt:
- Every block must have named inputs with types and constraints
- Every block must have a named output schema
- Functionality is expressed as bullet points, not code
- Error handling is described in plain English
- Dependencies between blocks are explicitly listed

### Session B — Coder Prompt

The Coder receives the JSON and is told to implement one block at a time. The prompt enforces readability rules: functions under 50 lines, no classes unless essential, no premature optimisation, descriptive naming. It is told to confirm the I/O of each block before writing a line of code.

Key principles enforced:
- Simplest working solution first (YAGNI)
- Match I/O types exactly as specified in JSON
- Inline comments on non-obvious logic only
- Standard library preferred — minimise dependencies
- Include a short usage example after each block

### Session C — Reviewer Prompt

The Reviewer is the quality gate. It receives both the original spec and the implementation, runs a structured checklist, and returns a verdict as JSON. The output format is fixed — `PASS | PARTIAL | FAIL` with an array of issues and an array of specific suggested changes including line numbers and replacement code.

The Reviewer is explicitly told: *focus on matching specs, not code style preferences. Be specific. Vague feedback wastes both sessions.*

---

## Quality Assurance Checklist

The Reviewer runs these checks in order for every block:

| Checkpoint | What is verified | Pass criteria |
|---|---|---|
| I/O types | Input and output types match JSON spec | All types and constraints correct |
| Required fields | No missing required parameters | All `required: true` fields present |
| Functionality | Every bullet point is implemented | No skipped requirements |
| Error handling | Edge cases covered per spec | Appropriate exceptions raised |
| Dependencies | Block dependencies handled correctly | Correct order, data passed correctly |
| Readability | Code is simple and clear | No unnecessary complexity |

A block that passes all six checkpoints is done. A block that fails any checkpoint gets amendment JSON sent back to the Coder — specific, actionable, no ambiguity.

---

## Using With a Local AI Backend

If you are running a local LLM via llama.cpp or similar, save each prompt as a `.md` file and load it into your session:

```bash
/load architect_prompt.md
/load coder_prompt.md
/load reviewer_prompt.md
```

The `/load` command injects the file content into the system context. The model behaves as that persona for the duration of the session. Start a new session for each role — do not reuse sessions across personas.

---

## Recommended File Structure

```
project/
├── architect_prompt.md       ← /load for Session A
├── coder_prompt.md           ← /load for Session B
├── reviewer_prompt.md        ← /load for Session C
├── specs/
│   └── system_spec.json      ← save Architect JSON output
├── code/
│   ├── block_1.py            ← Coder output per block
│   └── block_2.py
└── reviews/
    └── block_1_review.json   ← Reviewer output per block
```

Keep specs, code, and reviews as separate files. This gives you a complete audit trail — you can see exactly what was specified, what was implemented, and what the Reviewer found at every iteration.

---

## Files in This Repo

| File | Purpose |
|---|---|
| `ai_three_personas.html` | Full interactive documentation page with all three prompts and copy buttons |
| `ai_three_personas_workflow.md` | Same content as markdown — load into any AI session for reference |
| `1.png` `2.png` `3.png` | Illustration assets |
| `git_push.sh` | Push helper script |

---

## Key Takeaways

Treating AI sessions like software components — with defined inputs, defined outputs, and no shared mutable state — produces dramatically better results than one long conversation trying to do everything.

The Architect cannot drift into implementation. The Coder cannot redefine the spec. The Reviewer cannot be lenient — it is comparing JSON to code, not judging style. Each persona is constrained to exactly what it is good at.

This is the same principle that makes microservices work, that makes pure functions testable, that makes contracts between teams reliable. It applies equally well to AI workflows.
=======
Three AI Personas
Design · Build · Validate
A structured three-session AI workflow: 
    One AI designs. 
    One AI builds. 
    One AI validates.
Clean handoffs via structured JSON.

