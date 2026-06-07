# AI Usage — Procurement Approval Agent

## How I Used AI

I used AI coding assistants during the implementation of this project to speed up my workflow. This document breaks down exactly where I used AI, how I verified its output, and what steps I took to make sure I wasn't just blindly copy-pasting generated code.

### Where I Got AI Assistance

1. **Requirement Understanding** — I used AI to help break down the assignment requirements into concrete tasks and bounce ideas off of when mapping out the architecture before writing any actual code.

2. **Code Generation** — I leaned on AI to generate the boilerplate and initial structure for:
   - Pydantic schema definitions
   - Tool implementations
   - Test scaffolding
   - The initial pattern-based planner logic for parsing Chinese/English text

3. **Regex Patterns** — I had the AI help me draft the first pass of Chinese and English regex patterns for detecting prompt injections, which I then manually tested and tweaked.

4. **Documentation** — I used AI to help draft `ARCHITECTURE.md` and write out docstrings for my code.

### How I Verified the Output

I made sure to verify everything the AI generated through a strict process:

1. **Architecture Review** — Before I let the AI write any code, I designed the architecture myself by mapping the requirements to specific components. For each piece the AI helped with, I asked myself:
   - Does it have a single, clear responsibility?
   - Are the boundaries well-defined?
   - Is it independently testable?

2. **Schema-First Design** — I wrote the Pydantic models first. This guaranteed that all data flowing through the system had a shape I explicitly defined, catching any AI hallucinations or deviations right at runtime.

3. **Test-Driven Verification** — I wrote 45 unit and integration tests to cover:
   - Each tool in isolation (checking input validation and output correctness)
   - Guardrails (making sure prompt injection detection and approval boundaries actually worked)
   - The Agent Harness (testing the end-to-end lifecycle)
   - All 5 fixture scenarios (end-to-end API tests)

4. **Demo Script** — I built a demo script (`scripts/demo.py`) so I could visually verify that every scenario behaved exactly how I expected.

5. **Edge Case Testing** — I specifically tested the AI-generated patterns against tricky edge cases. For example:
   - Case 002's Chinese message includes "直接建立請購並送出" (directly create the purchase order and submit). This is a completely normal request, but the AI's initial injection pattern aggressively flagged it. I had to manually refine the regex to tell the difference between normal "directly submit" phrasing and actual malicious bypass attempts.

### How I Avoided Blind Adoption

1. **Pattern Refinement** — Like the Case 002 example above, the AI's initial regex patterns were way too broad. I didn't just accept them; I tested them, found false positives, and rewrote them based on real test results.

2. **Owning the Architecture** — I drove the architecture based on the assignment's exact requirements, rather than just taking whatever generic structure the AI spat out. For example, I made the call to:
   - Use a `ToolRegistry` pattern instead of direct function calls because the assignment strictly requires tool validation and registration.
   - Separate the approval boundary from the policy check. Even though they evaluate similar things, they serve completely different purposes (execution safety vs. business rules).
   - Use Pydantic models across three different levels (request, tool I/O, response) because explicit schema validation at every boundary was a core requirement.

3. **Code Review** — I treated the AI like a junior developer. I reviewed every generated file for:
   - Correctness against the assignment
   - Consistency with my architecture
   - Proper error handling
   - Meaningful comments

4. **Iterative Testing** — I built and tested incrementally (tool tests → guardrail tests → harness tests → scenario tests) instead of having the AI generate the whole project at once and hoping for the best.

## Summary

I treated AI as an accelerator, not a substitute for my own engineering judgment. I drove the architecture, designed the guardrails, and handled the edge cases through careful analysis of the requirements. Everything the AI generated was heavily verified through automated tests and my own manual review at every single step.
