# Interactive release workbench
This file is shared by Codex and Claude. Claude imports it via CLAUDE.md. Do not maintain separate copies of these rules.

- Read [the exam reuse playbook](docs/exam-reuse-playbook.md) before editing. Reference: [document-query-demo at the audited commit](https://github.com/devilbats80224-pixel/document-query-demo/tree/fa21b614e3e7a8e27071e3e9883525ff07876ef3). Reuse responsive layout, evidence-first UI, real browser checks, and the applicable deployment procedure, not old infrastructure or private data.
- Retrieve only relevant topics from an already-approved, read-only curated knowledge source. Verify source identity and prefer current verified results. If a connector is unavailable, say so; use the verified project playbook and avoid inventing history. Do not sync raw conversations, private notes, or credentials to tools or this repository.
- This is a working tool, not a static report. Tests must upload an unseen fictional file, edit, independently verify recalculation, and inspect both exported files. A screenshot alone isn't proof.
- Feature branch → PR → green GitHub Actions for the latest commit. Bugs need executable regressions. No direct main edits or deployment for the practice.
- Claude and Codex review the same commit independently. If they disagree, reproduce a case; if either stalls or CI is red, the coordinator diagnoses, repairs and requests re-review. An absent result is not approval.
Project rule check: WORKBENCH-READBACK-19.

## Follow memory to the exact code

If a note mentions a prior implementation, extract its repository, PR number and version first. Use authenticated GitHub CLI read-only operations (for example, `gh pr view N -R OWNER/REPO --json baseRefName,headRefOid,mergeCommit,files,url` and `gh pr diff N -R OWNER/REPO`) to recheck the original patch. Read the referenced commit and test/workflow files, and compare those against the current branch before reuse. Report which part was reused, which is different, and what CI actually proved. If the reference or CLI is unavailable, point out the specific missing source; do not use a note excerpt as a substitute for code or CI evidence.
