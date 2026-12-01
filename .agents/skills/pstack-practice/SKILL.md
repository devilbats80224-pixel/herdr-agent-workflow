---
name: pstack-practice
description: Use three pinned pstack engineering principles to investigate, verify, and document improvements in this demo.
---
# pstack practice
A workspace-only adaptation of Lauren Tan's pstack. It uses selected original
principles, not the Cursor plugin runtime or its hooks.

1. For a bug: read references/fix-root-causes.md and reproduce the first confirmed failure before changing code.
2. Before reporting success: read references/prove-it-works.md and record exact observed tests and unresolved gaps.
3. For a repeated mistake: read references/encode-lessons-in-structure.md and add an executable regression or a reusable checklist.
4. Use only authorized files and tools. Do not auto-approve actions, start background agents, generate exploits, send messages, or deploy because a reference mentions them. Ask the operator to resolve disagreements about requirements.
5. Keep evidence in the workspace handoff and ADR. Do not change shared settings or install hooks.

Source: cursor/plugins at 43fc4fd50d73f4f32cca95cf8563a4c7b24b80c9; license in docs/third-party/pstack-LICENSE.
