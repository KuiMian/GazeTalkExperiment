# GazeTalk.AI — Prototype
Multimodal AAC and aphasia rehabilitation platform
DTU Management · NNF Distinguished Innovator Grant
PI: Prof. John Paulin Hansen · Postdoc: Ekky Tammarar Alfian

## Overview

GazeTalk.AI is a single-file browser prototype for aphasia conversation support and rehabilitation. It combines:

- **Conversation AI** — BCwA-grounded conversation support with 6-rule clinical masterprompt (Beeke et al. 2011/2015, Barnes et al. 2013)
- **Naming Exercise** — confrontation naming with a 5-level cue hierarchy, personalized to the patient's own target vocabulary
- **Script Training** — clinician-approved conversational scripts with difficulty-level and cue-level progression
- **Semantic Exercise (SFA)** — Semantic Feature Analysis (Boyle & Coelho 1995, Boyle 2010)
- **Simulate Conversation** — practice conversation with a synthetic version of the patient (Connie), grounded in her documented Broca's aphasia profile and BCwA coaching feedback in real time
- **Supporter AI Advisor** — a chat assistant in the Supporter view for family/carers to ask twin-informed communication advice, grounded in the patient's documented strategies and error patterns
- **Clinician Dashboard** — session metrics, exercise-specific detail panels (accuracy trends, cue dependency, response-level detail), AI-generated session narrative, import/export

> **Note:** Phonological Exercise (PCA) and Verb Exercise (VNeST) are present in the codebase but are **not currently active for use** — they have not yet received the same testing and clinical-review pass as the exercises above. Treat them as work-in-progress, not demo-ready.

## Live Demo

A hosted version is available for testing without any local setup:

- **URL:** `https://gazetalkaitest.netlify.app/gazetalk.html`
- **Passcode:** ask Ekky or Prof. Hansen for current access

The frontend (Netlify) and backend (Render) are hosted separately — the app automatically detects whether it's running locally or online and points to the right backend accordingly (see `gazetalk.html` → `GZ_API_BASE`). The passcode gate exists purely to prevent unrestricted public use of the API key behind the demo; it is not intended as strong security.

## Files

```
gazetalk-prototype/
├── gazetalk.html       # Full frontend — React via CDN Babel, no build step
├── server.py           # Python 3 backend — serves gazetalk.html + API proxy
├── start_gazetalk.bat  # Windows one-click launcher
├── requirements.txt    # Python dependencies (none — stdlib only)
└── README.md
```

## Setup

### Prerequisites
- Python 3.8+
- An Anthropic API key (console.anthropic.com) — **not included in this repo**; each user needs their own

### Running locally

**Option A — Windows (recommended)**
1. Open `start_gazetalk.bat` in Notepad
2. Replace `YOUR_KEY_HERE` with your own Anthropic API key
3. Double-click `start_gazetalk.bat`
4. Browser opens automatically at `http://localhost:3000`

**Option B — Command line (any OS)**
```bash
export ANTHROPIC_API_KEY=sk-ant-...   # Linux/Mac
set ANTHROPIC_API_KEY=sk-ant-...       # Windows

python server.py
# Open http://localhost:3000 in browser
```

## Architecture

```
Browser (gazetalk.html)
    │
    ├── POST /api/chat     →  server.py  →  Claude Haiku   (conversation AI)
    └── POST /api/proxy    →  server.py  →  Claude Sonnet  (exercise modules)
```

All API calls are proxied through `server.py` so the API key never touches the browser.

## Switching to a local model (student project)

The `/api/chat` and `/api/proxy` endpoints in `server.py` can be redirected to a local model endpoint instead of the Anthropic API. The frontend sends standard `{ messages, system, max_tokens }` payloads — any OpenAI-compatible or Ollama-compatible endpoint can substitute.

See `server.py` → `BACKEND` flag:
```python
BACKEND = "claude"   # → Anthropic API (default)
BACKEND = "ollama"   # → local Ollama instance at localhost:11434
```

For DTU HPC A100 inference, use the SSH tunnel approach documented in the project wiki.

## Student Project — Local LLM Integration

This repository is the base for a student project (start: Aug/Sep 2026) to replace the cloud Claude API with a locally-running language model, motivated by:

- **GDPR compliance** — patient conversation data cannot leave the hospital network
- **Offline resilience** — Danish rehab clinics may have unreliable internet
- **Latency** — aphasia patients need 2–3s response time; cloud round-trips are unpredictable
- **Cost at scale** — zero marginal cost at 100+ patients

### Known Mistral-Nemo 12B failures (from May 2026 self-trials)
- **Hallucination** — invents content the patient never said (e.g. "Is it nice to hike on sunny days?" when patient only said "it is sunny")
- **Topic looping** — drifts back to earlier keywords rather than following the patient's topic thread
- **Drops closing question** — ends replies with a statement, leaving gaze/head-tracking users unsure it's their turn
- **Unnatural responses** — formally correct but clinically hollow; ignores key patient details

### Target behaviour
Match the clinical conversation quality of Claude — specifically the 6-rule masterprompt (see `gazetalk.html` → `sendMessage` → system prompt construction).

The conversation AI follows Beeke et al. (2011/2015) Conversation Analysis (CA) principles:

1. **Topic Persistence** — never abandon a topic immediately after patient-signalled word-finding trouble
2. **Cued Guessing** — one candidate guess at a time, framed as a question, max 3 attempts
3. **No Test Questions** — hard constraint; never ask a question you already have the answer to
4. **Carry On If Understood** — tolerance threshold for minor gaps (unretrieved proper nouns etc.)
5. **Stepwise Topic Transition** — follow the patient's thread; only shift when patient signals it
6. **Reflection Over Retrieval** — at emotionally significant moments, prefer reflection questions

## Key References

- Beeke, S. et al. (2011). Shorter in structure and in content: Agrammatic aphasic conversation. *Brain and Language*
- Beeke, S. et al. (2015). Conversation focused aphasia therapy. *Aphasiology*
- Barnes, S. et al. (2013). Topic initiation in conversation. *Aphasiology*
- Beeke, S., Wilkinson, R. & Maxim, J. (2003). Exploring aphasic grammar 1: a single case analysis of conversation. *Clinical Linguistics & Phonetics*
- Beeke, S., Wilkinson, R. & Maxim, J. (2003). Exploring aphasic grammar 2: do language testing and conversation tell a similar story? *Clinical Linguistics & Phonetics*
- Boyle, M. & Coelho, C. (1995). Application of semantic feature analysis. *American Journal of Speech-Language Pathology*
- Boyle, M. (2010). Semantic feature analysis treatment. *American Journal of Speech-Language Pathology*
- Leonard, C. et al. (2008). Phonological components analysis. *Aphasiology*
- Edmonds, L. (2014). Verb network strengthening treatment. *Aphasiology*

## License

Research prototype — DTU Management. Not for clinical use without regulatory approval. EU MDR Class IIa certification required before clinical deployment.

