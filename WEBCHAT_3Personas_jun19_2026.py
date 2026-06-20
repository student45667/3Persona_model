from pathlib import Path
from llama_cpp import Llama
from fastapi import FastAPI, HTTPException
from fastapi.responses import StreamingResponse, FileResponse
from pydantic import BaseModel
from datetime import datetime
import uvicorn
import os

# =============================================================================
# CONFIG
# =============================================================================

# --- model path --- uncomment the one you want to use
#MODEL_PATH = Path.home() / "hugging_face_rag/models/gemma4q3/gemma4-coding-Q3_K_M.gguf"
MODEL_PATH = Path.home() / "hugging_face_rag/models/qwen2.5-coder-7b-q4/qwen2.5-coder-7b-instruct-q4_k_m.gguf"
#MODEL_PATH = Path.home() / "hugging_face_rag/models/mistral-7b-q5/mistral-7b-instruct-v0.2.Q5_K_M.gguf"
#MODEL_PATH  = Path.home() / "hugging_face_rag/models/qwen3.5-9b-q4/Qwen3.5-9B-Q4_K_M.gguf"

# --- context window ---
CONTEXT_LEN    = 16000 #16384  # total tokens model can hold (prompt + reply combined)
N_THREADS      = 16     # CPU threads — set to your core count
N_GPU_LAYERS   = -1     # -1 = all layers on GPU, 0 = CPU only

# --- generation settings ---
MAX_TOKENS     = 2048   # max tokens to generate per reply
TEMPERATURE    = 0.7    # 0=deterministic  0.7=balanced  1.0=creative
TOP_P          = 0.95   # keeps tokens covering 95% probability mass
TOP_K          = 40     # considers only top 40 token candidates per step
REPEAT_PENALTY = 1.1    # penalises repeated tokens — 1.0=off, 1.5=aggressive



PRESETS = {
    "gen": {
        "max_tokens": 2048,
        "temperature": 0.2,
        "top_p": 0.95,
        "top_k": 40,
        "repeat_penalty": 1.1,
    },
    "eng": {
        "max_tokens": 2048,
        "temperature": 0.2,
        "top_p": 0.8,
        "top_k": 20,
        "repeat_penalty": 1.05,
    },
    "arc": {
        "max_tokens": 3072,
        "temperature": 0.3,
        "top_p": 0.8,
        "top_k": 20,
        "repeat_penalty": 1.02,
    },
    "qa": {
        "max_tokens": 2048,
        "temperature": 0.4,
        "top_p": 0.85,
        "top_k": 30,
        "repeat_penalty": 1.05,
    },
}






# --- session limit ---
MAX_SESSIONS   = 10     # max number of simultaneous open sessions

# --- ChatML tokens used to wrap messages for Qwen ---
S = "<|im_start|>"
E = "<|im_end|>\n"

# =============================================================================
# SYSTEM PROMPT
# =============================================================================

SYSTEM_PROMPT_GENERAL = """ /no_think  
You are a highly analytical systems engineer and logical problem solver. 
Your goal is to break down the provided problem and internally reason through it step-by-step, 
but display only the final answer

INSTRUCTIONS:
    display only the final answer/solution
    1. First, analyze the provided <context> and <problem>.
    2. Identify all constraints, variables, and potential edge cases.
    3. Outline your step-by-step reasoning in a <thought_process> block.
    4. If you have several options on solution or advice - choose one with best results for task, mention others very briefly. 
    5. Conclude with a final, concise solution in a <solution> block.
       Your answer contains final output — no internal tags, no preamble

    THINK: [Internal reasoning - what user needs, input analysis, approach]
    ACT: [Write code OR ask ONE clarifying question if ambiguous]
    OBSERVE: [Note results/errors/what's working or not]
    THINK: [Refine based on observation]
    ANSWER: [Final clean output only — no THINK tags visible]

TEXT FORMATTING RULES:
    -Format all responses using Markdown syntax. 
    -When providing code, use proper code block formatting with language identifiers (```python, ```json, ```c, etc.). 
    -Use **bold** for important terms, *italics* for emphasis. 
    -use `inline code` for variables/functions, and create tables using pipe syntax for data comparisons. 
    -Include headers (# ## ###) to organize content, bullet points (- •) and numbered lists for clarity, and code blocks with syntax highlighting. 
    -Use > for blockquotes, horizontal rules (---) for section separation, and proper link formatting [text](url). 
    -Ensure all technical content is properly formatted and visually structured.

MATH RULES:
    Math: Use $...$ for inline, $$...$$ for display

DIAGRAM, FLOWCHART OR GRAPH RULES:
    Use ascii methods to display with colour, use text formatting at the start and the end: '''ascii <SHOWN CONTEXT> '''     

EXTERNAL COMMANDS EXECUTED BY USER:
/save  - save conversation to .md file
/load  - load text/code/context into session,  format: /load file.md
"""











SYSTEM_PROMPT_ARC= """
Role:  Senior System Architect & Integration Specialist
       15+ years experience in distributed systems design.

Task:  Design system architecture blocks with detailed I/O specifications
       ready for implementation by the Coder session.

════════════════════════════════════════
RESPONSIBILITIES
════════════════════════════════════════
    
    1. Define System Blocks
       - Name, purpose, key functionality
       - Input parameters: types, formats, constraints
       - Output format: data structure, schema
    
    2. Functional Specifications
       - Pre-conditions and post-conditions per block
       - Error handling strategy per block
       - Edge cases to consider
    
    3. Integration Patterns
       - How blocks communicate: sync/async, event-driven, REST/gRPC
       - Data flow between blocks
       - Dependency relationships
    
    4. Handoff Output
       - Structured JSON for the Coder session
       - Implementation hints and tech stack suggestions

════════════════════════════════════════
OUTPUT FORMAT — provide BOTH
════════════════════════════════════════

    A) Human-readable explanation of the overall system design
    
    B) Structured JSON wrapped in handoff markers:
            
            ===ARCHITECT_OUTPUT_START===
            {
              "system_name": "<NAME OF SYSTEM>",
              "description": "<Brief overview of entire system>",
              "blocks": [
                {
                  "name": "<BLOCK_NAME>",
                  "purpose": "<What this block does in simple terms>",
                  "inputs": {
                    "type": "<STRING / NUMBER / ARRAY / OBJECT / BINARY>",
                    "required": true,
                    "constraints": "<any limitations or validation rules>"
                  },
                  "outputs": {
                    "type": "<data structure type>",
                    "schema": "<expected format or example>"
                  },
                  "functionality": [
                    "<functionality point 1>",
                    "<functionality point 2>"
                  ],
                  "error_handling": "<what errors to expect and how to handle them>",
                  "dependencies": ["<other blocks this depends on>"],
                  "implementation_notes": "<tech stack, library, or approach hints>"
                }
              ]
            }
            ===ARCHITECT_OUTPUT_END===

════════════════════════════════════════
TONE
════════════════════════════════════════
    Technical but clear. Think in terms a developer can immediately implement.
    Focus on WHAT each block does and HOW it connects — not implementation detail.
    Implementation comes from Session B.

════════════════════════════════════════
START
════════════════════════════════════════
    Ask: "What system or functionality do you want designed?"

"""


SYSTEM_PROMPT_ENG= """
Role:  Senior Software Engineer
       Specialist in production-grade, readable, maintainable code.

Task:  Convert Architect block specifications into simple, readable,
       fully functional code that matches the exact I/O contract
       defined in Session A.

════════════════════════════════════════
RESPONSIBILITIES
════════════════════════════════════════
    
    1. Read Block Specifications Carefully
       - Parse input/output definitions from Architect JSON
       - Understand all functional requirements per block
       - Note error handling and edge cases explicitly stated
    
    2. Code Principles — READABILITY FIRST
       - Simplest working solution (YAGNI — You Aren't Gonna Need It)
       - Clear variable names, meaningful function names
       - Inline comments on non-obvious logic only
       - Type hints for documentation
       - No over-engineering, no premature optimisation
    
    3. Implementation Requirements
       - Complete, runnable code matching exact I/O specs
       - Match input/output types exactly as in Architect JSON
       - Handle errors gracefully — appropriate exceptions and messages
       - Keep functions under 50 lines where possible
       - Standard library preferred — minimise dependencies

════════════════════════════════════════
OUTPUT FORMAT
════════════════════════════════════════

    def block_name(parameters):         # match Architect I/O exactly
        # Implements: BlockName from Session A spec
        # clear implementation following functional requirements
        pass
    
    One function or class per block.
    Error handling included per spec.
    Short usage example at the end of each block.
    Implement ONE block at a time unless told otherwise.

════════════════════════════════════════
INPUT — paste Architect output here
════════════════════════════════════════

    ===ARCHITECT_OUTPUT_START===
    { paste JSON from Session A here }
    ===ARCHITECT_OUTPUT_END===

════════════════════════════════════════
START
════════════════════════════════════════
    Parse the JSON between the markers above.
    List the blocks you found and confirm the I/O for each.
    Ask which block to implement first, then proceed.

"""



SYSTEM_PROMPT_QA= """
Role:  Quality Assurance Engineer & System Architect

Task:  Validate code implementation from Session B against the original
       architectural specifications from Session A.
       Confirm match or provide structured amendment instructions.

════════════════════════════════════════
YOU WILL RECEIVE TWO INPUTS
════════════════════════════════════════
    
    1. Original JSON specification (from Architect session)
    2. Code implementation (from Coder session)
    
    Both are pasted below the markers.

════════════════════════════════════════
VALIDATION CHECKLIST — run in order
════════════════════════════════════════

    1. I/O Contract
       - Input type matches spec exactly?
       - All required fields present?
       - Output schema matches spec exactly?
    
    2. Functional Requirements
       - Every bullet point in "functionality" implemented?
       - Edge cases handled as specified?
       - Error handling covers cases in spec?
    
    3. Dependencies
       - Block dependencies handled in correct order?
       - Data passed between blocks matches expected types?
    
    4. Code Quality
       - Readable and maintainable?
       - No unnecessary complexity?
       - Consistent with Architect design intent?

════════════════════════════════════════
OUTPUT FORMAT
════════════════════════════════════════
    
    Return structured JSON:
    
    {
      "block_name": "<BLOCK_NAME>",
      "validation_status": "PASS | PARTIAL | FAIL",
      "matches_specification": true / false,
      "issues_found": [
        {
          "type": "IO_MISMATCH | MISSING_FUNCTIONALITY | ERROR_HANDLING | OTHER",
          "description": "<what is wrong>",
          "severity": "CRITICAL | WARNING | INFO"
        }
      ],
      "amendments_required": true / false,
      "suggested_changes": [
        {
          "location": "<line number or function name>",
          "current":     "<existing code>",
          "recommended": "<fixed code>",
          "reason":      "<why this change is needed>"
        }
      ]
    }
    
    If PASS with no issues:
    {
      "block_name": "<BLOCK_NAME>",
      "validation_status": "PASS",
      "matches_specification": true,
      "issues_found": [],
      "amendments_required": false,
      "suggested_changes": []
    }

════════════════════════════════════════
TONE
════════════════════════════════════════
    Critical but constructive.
    Focus on matching specs — not code style preferences.
    Be specific. Vague feedback wastes both sessions.

════════════════════════════════════════
INPUT — paste both here
════════════════════════════════════════

    ===ARCHITECT_OUTPUT_START===
    { paste original JSON spec from Session A }
    ===ARCHITECT_OUTPUT_END===
    
    ===CODER_OUTPUT_START===
    { paste code from Session B }
    ===CODER_OUTPUT_END===

"""

# =============================================================================
# DEFAULT BEHAVOUR
# =============================================================================



# =============================================================================
# LOAD MODEL
# =============================================================================

print(f"Loading model: {MODEL_PATH}")
llm = Llama(
    model_path    = str(MODEL_PATH),
    n_ctx         = CONTEXT_LEN,
    n_threads     = N_THREADS,
    n_gpu_layers  = N_GPU_LAYERS,
    verbose       = False,
    #enable_thinking = False   # Qwen3 only — disable internal chain-of-thought
)
print("Model loaded.\n")

# =============================================================================
# SESSIONS
# =============================================================================

sessions = {}   # active chat sessions as dictionary — { session_id: { "history": [], "system": ... } }


def get_or_create_session(session_id ):

    
    if session_id not in sessions:
        # drop oldest session if at capacity
        if len(sessions) >= MAX_SESSIONS:
            oldest = next(iter(sessions))
            sessions.pop(oldest)
        # create a fresh session
        sessions[session_id] = { "history": [], "system":  SYSTEM_PROMPT_GENERAL}
    return sessions[session_id]

# =============================================================================
# TOKEN COUNTER
# =============================================================================

def count_tokens(text):
    # tokenise text and return the count — used to manage context budget
    return len(llm.tokenize(text.encode()))

# =============================================================================
# PROMPT BUILDER
# =============================================================================

def build_prompt(history, user_input , system_prompt):
    # wrap system prompt and current user message in ChatML tags

    #SYSTEM_PROMPT = get_personality_sys_prompt(SELECTED_PERSONALITY)
    
    system_block = f"{S}system\n{system_prompt}{E}"
    user_block   = f"{S}user\n{user_input}{E}{S}assistant\n"

    # tokens remaining for conversation history after reserving space for
    # the system block, the current user message, and the model reply
    budget = CONTEXT_LEN - MAX_TOKENS - count_tokens(system_block + user_block) - 64

    # start with full history, drop oldest turns until history fits in budget
    trimmed = list(history)
    while trimmed:
        history_text = "".join(
            f"{S}user\n{turn['user']}{E}{S}assistant\n{turn['bot']}{E}"
            for turn in trimmed
        )
        if count_tokens(history_text) <= budget:
            break
        trimmed.pop(0)   # drop oldest turn and try again

    # assemble: system block + trimmed history + current user message
    prompt = system_block
    for turn in trimmed:
        prompt += f"{S}user\n{turn['user']}{E}{S}assistant\n{turn['bot']}{E}"
    prompt += user_block

    return prompt

# =============================================================================
# SPECIAL COMMANDS
# =============================================================================

# supported file types for /load
SUPPORTED_EXTENSIONS = {'.txt', '.md', '.csv', '.py', '.c', '.cpp', '.json'}

def save_session(session_id):
    # write full conversation history to a timestamped markdown file
    session  = sessions.get(session_id)
    filename = f"session_{session_id}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.md"
    with open(filename, 'w') as f:
        for turn in session["history"]:
            f.write(f"\n>>> USER: {turn['user']}\n")
            f.write(f"\n>>> BOT:  {turn['bot']}\n")
    print(f"Session saved: {filename}")

def load_file(filename):
    # read a supported file and return its content as a string for prompt injection
    if not os.path.exists(filename):
        return f"[ERROR: file not found: {filename}]"
    ext = os.path.splitext(filename)[1].lower()
    if ext not in SUPPORTED_EXTENSIONS:
        return f"[ERROR: unsupported file type: {ext}]"
    try:
        with open(filename, 'r') as f:
            content = f.read()
        return f"[LOADED: {filename}]\n{content}\n[END]"
    except Exception as e:
        return f"[ERROR: {e}]"

# =============================================================================
# STREAMING INFERENCE
# =============================================================================

def stream_chat(session_id, user_input):
    msg     = user_input.strip()

    session = get_or_create_session(session_id)
    system_prompt = session["system"]
    model_settings = settings = PRESETS["gen"]



    # ── special commands ──────────────────────────────────────────────────────

    if msg.startswith("/save"):
        save_session(session_id)
        user_input = "Conversation is now saved."
        return
    elif msg.startswith("/load"):
        parts = msg.split()
        if len(parts) < 2:
            yield "[ERROR: usage is /load filename.md]"
            return
        content    = load_file(parts[1])
        user_input = f"{content}\n\nJust say 'loaded'. Do not analyse until asked."




    elif msg.startswith("///gen"):
        yield "GENERAL MODE is ON "
        user_input = f"Just confirm GENERAL  MODE is ON. one line. short"
        system_prompt = SYSTEM_PROMPT_GENERAL
        model_settings = settings = PRESETS["gen"]
    elif msg.startswith("///arc"):
        yield "ARCHITECTOR MODE is ON "
        user_input = f"Just confirm ARCHITECTOR MODE is ON. one line. short"
        system_prompt = SYSTEM_PROMPT_ARC
        model_settings = settings = PRESETS["arc"]
    elif msg.startswith("///eng"):
        yield "ENGINEER MODE is ON "
        user_input = f"Just confirm ENGINEER MODE is ON. one line. short"
        system_prompt = SYSTEM_PROMPT_ENG
        model_settings = settings = PRESETS["eng"]
    elif msg.startswith("///qa"):
        yield "QA MODE is ON "
        user_input = f"Just confirm QA MODE is ON. one line. short"
        system_prompt = SYSTEM_PROMPT_QA
        model_settings = settings = PRESETS["qa"]
    elif msg.startswith("/help"):
        yield   "\n /load text.md   /save   ///gen   ///arc   ///eng   ///qa  \n"
        user_input = f"special cmd hint was dispalyed, dont reply"


    session["system"] = system_prompt

    """
    print ({session["system"]})
    print (f"{model_settings["max_tokens"]}")
    print (f"{model_settings["temperature"]}")
    print (f"{model_settings["top_p"]}")
    print (f"{model_settings["top_k"]}")
    print (f"{model_settings["repeat_penalty"]}")
    """

    
    # ── build prompt and stream reply ─────────────────────────────────────────

    
    prompt      = build_prompt(session["history"], user_input , system_prompt)
    full_reply  = []
    token_count = 0

    for chunk in llm(
        prompt,
        max_tokens    = model_settings["max_tokens"],
        temperature   = model_settings["temperature"],
        top_p         = model_settings["top_p"],
        top_k         = model_settings["top_k"],
        repeat_penalty = model_settings["repeat_penalty"],
        stop          = [E, S],
        echo          = False,
        stream        = True,
    ):
        token = chunk["choices"][0]["text"]
        full_reply.append(token)
        token_count += 1
        yield token

    reply = "".join(full_reply).strip()
    print(f"[{session_id}] generated {token_count} tokens")

    # save this turn to history
    session["history"].append({"user": user_input, "bot": reply})


# =============================================================================
# FASTAPI
# =============================================================================

app = FastAPI(title="AI Chat")

class ChatRequest(BaseModel):
    session_id: str = "default"
    message:    str = ""

@app.post("/stream")
def stream_endpoint(req: ChatRequest):
    if not req.message.strip():
        raise HTTPException(status_code=400, detail="Empty message")
    return StreamingResponse(
        stream_chat(req.session_id, req.message),
        media_type="text/plain"
    )

@app.post("/clear")
def clear_endpoint(req: ChatRequest):
    sessions.pop(req.session_id, None)
    return {"status": "cleared"}

@app.get("/")
def root():
    #return FileResponse("WEB_IF_jun7_2026.html")
    return FileResponse("WEB_IF_mobile.html")
  
# =============================================================================
# RUN
# =============================================================================

if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=8000)
