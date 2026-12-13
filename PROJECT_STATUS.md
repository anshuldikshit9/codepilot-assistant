# CodePilot project status

Updated: 2026-12-12

## Implemented

- Browser folder and individual-file selection; upload fallback and a per-file selection checklist.
- Selected-file contents uploaded with enforced UTF-8, path, file-count and byte limits; filesystem handles stay in the browser.
- Structured AI edit proposals, colored diffs, per-file accept/reject, and separate permission-gated local saving.
- Save conflict detection against original file contents, an additional pre-write recheck, and original-file backup downloads.
- Individual updated-file downloads, source ZIP export, and deletion-patch downloads.
- Markdown tables, lists, headings, quotes, safe links, code fences and raw HTML escaping.
- Existing local-server editing mode and course CLI preserved.

## Verification

- Python suite: 64 passed, 1 skipped (Windows symlink creation privilege).
- Node suite: 14 passed; uses simulated filesystem handles to cover save, conflict, denial, create/delete, path restrictions, UTF-8 and rendering safety.
- Live Groq smoke test: real proposal generated and accepted successfully through the application API.
- Browser check in Edge: actual AI table rendered as a semantic table; proposal diff, acceptance and file-download action verified.
- Native OS folder-picker/write interaction remains unverified: automatic approval review blocked inspecting the broader Edge window because unrelated private tabs could be exposed, including after scoped user permission. This is a verification limitation, not evidence of a product failure.
- Final deployment status is recorded in the local deployment receipt under data/.

## Limits

Bounded UTF-8 code/text editing, not Claude Code parity or a general document editor. No shell/test execution, Git operations, automatic repair loop, durable proposal store or undo UI. Original backups are downloadable while the proposal remains active. Handles are memory-only and disconnect on reload. Server sessions can expire or be evicted. Writes are per file; checks do not lock out all concurrent external edits. Ordinary upload downloads do not automatically modify the original files.

Before a resume demo, personally verify native folder selection and Save to laptop in your supported browser using a disposable project. Demonstrate rejection and an external-edit conflict as well as a successful save. Retain Educosys course attribution and explain your extensions independently.
