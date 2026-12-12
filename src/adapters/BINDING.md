
<!-- SDLC-PACKAGE-BINDING:BEGIN -->
## Installed package and project binding

This is the @HOST@ package of SDLC AI SPEC. Resolve paths before executing the unchanged workflow below.

- @ROOT_DETAIL@ `SDLC_PLUGIN_ROOT` is two levels above the loaded skill directory (`skills/<name>/SKILL.md`). Never infer it from the project or assume it is exported. Use one complete package. If it disappears, follow entry recovery and `skills/sdlc-refine/references/compatibility.md` before reloading. Never mix packages or replay unverified writes.
- Keep the shell working directory in the selected business project. Run `SDLC_HOST=@HOST@ bash "${SDLC_PLUGIN_ROOT:?}/scripts/bash/project-paths.sh"` to resolve the selected code project and its effective `.sdlc` store. When the user explicitly selected a project, pass its absolute path as command-local `SDLC_INIT_DIR`. Use the returned `PROJECT_ROOT` as `SDLC_PROJECT_ROOT`. If the project is missing or invalid, stop; run `sdlc-000-init` explicitly to initialize or complete the project; do not fall back to another tool.
- Set these resolved absolute values in EVERY shell invocation that uses them; shell state is not guaranteed to persist across tool calls. `${VAR:?}` intentionally fails on an unresolved variable. For non-shell file tools, substitute the resolved absolute value rather than passing `${VAR}` literally. Never change directory to the plugin to fix a resource lookup.
- Before creating/updating feature files, call the same `project-paths.sh --feature <resolved-feature-directory>` with command-local `SDLC_INIT_DIR` to validate that explicit paths and symlinks cannot target this plugin. The script is read-only and is not an initializer. Project state, current feature and constitution are never written under the plugin.
- This package carries the core-only, no-Preset/no-Extension/no-event profile. Do not install or invoke extensions or the upstream CLI to satisfy a reference. If the project contains `.sdlc/extensions.yml`, installed presets or extension state, stop and report that profile as unsupported. The upstream conditional hook text is retained below for source equivalence, not an authorization to enable that optional subsystem.
- `$ARGUMENTS` denotes the current invocation's user input. Where the host does not substitute it, read that input from the conversation; never treat the literal placeholder as the feature description.
<!-- SDLC-PACKAGE-BINDING:END -->

## Workspace storage extension

The selected code project remains `SDLC_PROJECT_ROOT`; the resolver also returns `SDLC_DIR`, `AUTHORITY_DIR`, `FEATURE_JSON`, `mode` and `can_collect`. An independent local `.sdlc` takes precedence; without it, ordinary commands read and write authority. Only main may collect copies. Never bypass local data or an invalid local selection by targeting authority. Main means the primary workspace, not a branch name.

If main's registry is unavailable, valid independent local work may continue: `AUTHORITY_DIR` and `authority_exists` are null and `authority_error` reports the cause. Do not guess an authority path; authority imports and unverifiable external feature targets or local aliases stop.

Interpret every `.sdlc/` data reference below relative to `SDLC_DIR`; interpret `.sdlc/feature.json` as `FEATURE_JSON`. Keep code, implementation, tests and non-data relative paths in `SDLC_PROJECT_ROOT`. Resolve an explicit feature with `project-paths.sh --feature`; use its returned `FEATURE_DIR`. Read `memory/long-term.md` under the effective store if present as project context; it does not override the constitution or user instructions. Do not copy another workspace's selection.

Explicit feature input takes precedence over saved selection. Merely resolving storage, creating a new feature or editing explicitly named files does not require a valid unused selection. When the workflow needs saved selection, use only this workspace's record; do not fall back to another store. Preserve the existing persistence and read-only rules. Explicit `.` or `./` selects the code project directory, subject to the same path checks. Independent local and authority data roots must not overlap.

Stay within this workflow’s authorization. Keep external feature checks and never redirect them to authority when a local copy exists. Read-only stages never prepare, apply or recover edits. In `tasks.md` only active tasks count. Never restore retired work from snapshots or treat reserved numbers as gaps or evidence of completion.

<!-- SDLC-BINDING edit -->
For model-authored writes inside the effective store, prepare a candidate before editing documents:

```sh
python3 -I -B "${SDLC_PLUGIN_ROOT:?}/scripts/python/store_changes.py" prepare --project "${SDLC_PROJECT_ROOT:?}" --kind edit --path '<store-relative-file>'
```

Repeat `--path` for all files in this change. Edit only the returned `proposal.json`: each prepared file uses `{"action":"replace","text":"complete candidate text"}`, `{"action":"skip"}`, or `{"action":"delete"}` for an explicitly authorized retired document. Delete removes a regular document, not a control file or leaf symlink; an empty replacement is still a file. Include active references in the same reviewed change. Import/collection never infer deletion from missing source files. Then publish through the program:

```sh
python3 -I -B "${SDLC_PLUGIN_ROOT:?}/scripts/python/store_changes.py" apply --project "${SDLC_PROJECT_ROOT:?}" --transaction '<returned-transaction-directory>'
```

An edit watches selected files, task numbering history where applicable, `init-options.json` and this workspace’s `FEATURE_JSON`. Import and collection retain source and target checks.

All packaged writers use the store lock. Unresolved decisions or changed inputs stop publication. Prepare again after review. Diagnose interrupted applications before using `recover`. Never remove another operation’s lock or overwrite later edits.

If a stopped process left a lock after INIT or preparation, use `sdlc_store.py recover-lock --project` with the selected project. It only releases a lock whose recorded process is no longer running; an interrupted data application still requires `store_changes.py recover`. Incomplete ownership or a live owner stops recovery.

<!-- SDLC-BINDING allocate -->
Task numbering after refinement is an explicit local storage extension. Before TASK, CONV or an authorized revision allocates new task IDs, read the selected requirement's active IDs and reserved maximum:

```sh
python3 -I -B "${SDLC_PLUGIN_ROOT:?}/scripts/python/task_ids.py" --project "${SDLC_PROJECT_ROOT:?}" --feature '<resolved-feature-directory>'
```

Always start new IDs at the returned `next_id`, even without a history file. It is `T001` only when `high_water == 0`. CONV uses `high_water` as `M`. Keep existing obligations’ IDs. Never reassign retired IDs. The transaction maintains `.task-ids.json` beside `tasks.md` after IDs are removed, even on file deletion. Preserve this metadata during regeneration, apply and recovery. Never reset or delete it. Stop allocation if unreadable.

<!-- SDLC-BINDING tasks -->
Use the current complete `TASKS_TEMPLATE_CONTENT` once, including project overrides. Read `TASKS_TEMPLATE` only for the original missing-field fallback. Reacquire truncated output.

<!-- SDLC-BINDING proposal -->
For a fresh single-file `specs/<feature>/tasks.md` edit, optionally generate the complete proposal after `prepare`. Send JSON on stdin with `sha256` of the exact bytes reviewed, never a later digest. Review before the same `apply`. If unsupported, review the full candidate manually. On error or drift stop and recheck the inputs.

```sh
python3 -I -B "${SDLC_PLUGIN_ROOT:?}/scripts/python/task_proposal.py" --project "${SDLC_PROJECT_ROOT:?}" --transaction '<returned-transaction-directory>'
```

<!-- SDLC-BINDING implement -->
Use `{"sha256":"...","mark":["T001"]}` only when marking verified completed active tasks at the original step.

At the checklist step, optionally count all files read-only. `rows` lists file, total, checked and unchecked. Preserve the table, question, wait, stop and continue rules. On failure, ambiguity or incomplete output perform the original full check. Never substitute STATUS or assume a pass.

```sh
python3 -I -B "${SDLC_PLUGIN_ROOT:?}/scripts/python/checklist_counts.py" --project "${SDLC_PROJECT_ROOT:?}" --feature '<resolved-feature-directory>'
```

<!-- SDLC-BINDING converge -->
Only after the findings summary, pass `{"sha256":"...","append":"..."}` with one complete new convergence section including separators. Without actionable gaps, prepare and write nothing.

For overlapping code reads in this round only, request 1-based inclusive lines from one file and version. Keep path, digest, original lines and evidence per obligation including zero hits. Pin a known digest with `--sha256`. On failure, truncation or drift recheck the original evidence without reusing stale text.

```sh
python3 -I -B "${SDLC_PLUGIN_ROOT:?}/scripts/python/code_ranges.py" --project "${SDLC_PROJECT_ROOT:?}" --path '<project-relative-code-file>' 1-60 21-80
```
