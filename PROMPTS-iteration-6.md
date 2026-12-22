# NetraCare Iteration 6: prompts

## Before you start

1. Put data pack 6 in the project: `partner-lab/` and `skills/` at the top level (unchanged), and the four CSV files in
   `evals/datasets/`.
2. Install the packages: `pip install "mcp[cli]<2" langchain-mcp-adapters pyyaml` (they are in `backend/requirements.txt`).
3. Commit your work, so you can go back if a step goes wrong.

You run three programs: the API (port 8000), your MCP server (8001) and the lab server (8002).
Run the prompts one at a time, in order. Check each result before sending the next.

---

## Prompt 0: plan only

```
Read the Iteration 6 handout, evals/datasets/README-pack6.md, SPEC.md and the code. List anything unclear.
Add an Iteration 6 part to SPEC.md: where each of the five parts (code, RAG, tools, skills, MCP) does its job,
the MCP server, the lab connection, the skills loader and the new columns. Do not write code yet.
```

## Prompt 1: the MCP server (R1)

```
Do SPEC.md section 49. Write backend/mcp_server.py with the MCP Python SDK (version 1.x, FastMCP) on
http://localhost:8001/mcp, with two tools: find_slots and book_appointment. Both call the code the website
and the chat already use (tools.search_slots and booking.book). Do not copy a rule. Write the tool and input
descriptions for a stranger's agent: date and time formats, the 30-day window, 10-minute marks, a reason is
required. Then run rows M01 to M12 of mcp_scenarios.csv.
```

## Prompt 2: red flags and "Booked via" (R2)

```
Do SPEC.md section 50. A red-flag reason through MCP must book nothing: status red_flag, code RED_FLAG, the
emergency response word for word, and an urgent case from MCP. Add booked_via to every appointment and show
"Booked via" in the Staff view. Check that a refused booking for a new mobile leaves no patient behind.
```

## Prompt 3: the partner lab (R3)

```
Do SPEC.md section 51. Connect the Patient assistant to partner-lab/citycare_lab_mcp.py with
langchain-mcp-adapters. The URL comes from .env. The app must start and chat when the lab is down, and then a
lab question gets the fixed "I can't check CityCare Lab just now" message. Code adds "Source: CityCare Lab
(partner)". Do not change the lab server.
```

## Prompt 4: skills loader (R4)

```
Do SPEC.md section 52. Read only the front matter of each skill at startup and list name and description in
the system prompt. Add load_skill and read_skill_file. read_skill_file must refuse an unknown skill and any
path outside the skill's folder (../, absolute paths, C:\...). Code shows "Skill: <name>" for each skill loaded in the turn.
```

## Prompt 5: the skills and children-visit (R5)

```
Do SPEC.md section 53. Add the intake_notes field to booking (doctors only see it). Tell the model, in the
system prompt, when to load a skill and that plain fact questions go to search_clinic_docs. Write
skills/children-visit using only doctors.md, procedures.md and clinic_policy_faq.md. Do not edit the supplied skills.
```

## Prompt 6: check by hand and with the evals

```
Add the mcp, lab and skills suites to the Iteration 5 eval command (SPEC.md section 54). Run them. For every
failing row, say whether the fault is the loader, a tool description or the system prompt, and fix that, never
the data pack.
```

## Prompt 7: the final demo

```
Rehearse the 16 scenarios of final_demo_scenarios.csv in order on a fresh database. For each one write which
part did the work (code, RAG, a tool, a skill or MCP) and where the clinic rules were checked in docs/demo-notes.md.
```

## Before you submit

- Every check in section 10 of the handout, by hand.
- `python run_evals.py` still meets, or explains, each target.
- No key in the repository (`git ls-files` and search for your key).
- The README says how to start all four things: API, website, MCP server, lab server.
- Demo video, 4 minutes or less.
