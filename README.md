# TwinRun

Gemini translates COBOL batch programs to Python. GnuCOBOL runs the original, and the outputs are diffed record by record.

> Status: early implementation. The web UI is a prototype and the verification pipeline is incomplete. See [status.md](status.md), [decisions.md](decisions.md) and [PRD.md](PRD.md).

Built by Team Quantum Pickels for CODERED'26, Track 01, PS 01: Verified AI Modernization of Legacy Code.

## What it does

1. **Analyze.** Parse the COBOL program and map its paragraphs, data and hazards without an LLM.
2. **Translate.** Gemini converts one paragraph at a time to Python.
3. **Run both.** GnuCOBOL runs the original as the oracle. The Python version runs on the same inputs.
4. **Diff.** Compare outputs record by record. Every verdict comes from this deterministic step.
5. **Review.** A human accepts, edits or rejects each function, with the evidence next to it.

Generated code is a proposal. TwinRun claims parity on tested inputs, never equivalence.

## Planned stack

- Python
- Gemini API for translation and test input generation
- GnuCOBOL as the reference runtime
- Differential testing and mutation checks

## Docs

- [PRD.md](PRD.md): product requirements, architecture, evaluation plan and timeline.

## Licence

To be decided.
