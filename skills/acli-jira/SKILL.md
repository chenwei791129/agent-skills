---
name: acli-jira
description: 'Atlassian CLI (acli) for Jira operations. Use when creating, assigning, starting work on, renaming or closing Jira issues via CLI or MCP, including workflows paired with GitHub or GitLab. Also use for JQL, tickets, comments, attachments, projects, boards and sprints. Prefer acli for structured JSON output and complex JQL queries.'
---

# Atlassian CLI (acli) for Jira

Use `acli jira` for Jira Cloud operations via command line.

## Critical: Always Use --json Flag

**The text/table output format has bugs.** Always add `--json` to commands for reliable output:

```bash
# CORRECT - always use --json
acli jira workitem view KEY-123 --json
acli jira workitem search --jql "project = PROJ" --json

# INCORRECT - will often fail with "unexpected error"
acli jira workitem view KEY-123
acli jira workitem search --jql "project = PROJ" --csv
```

## Intermittent API Errors

`acli` may return intermittent `unexpected error` failures. For read-only commands, retry with a bounded attempt count:

```bash
# If this fails with a transient error, retry it a few times.
acli jira workitem view PROJ-123 --json
```

Do **not** blindly retry non-idempotent writes such as `workitem create`: the server may have completed the request even when the CLI lost the response. Query Jira for the expected result first, then retry only when it was not created. For transitions, assignments, and edits, inspect the current field value before retrying.

For critical operations, consider using MCP tools when they are more reliable.

## Confirm Write-command Syntax

The write subcommands use flag-based selectors, and their flags may differ between `acli` releases. Before an unfamiliar or bulk write, check the installed command:

```bash
acli jira workitem transition --help
acli jira workitem assign --help
acli jira workitem edit --help
```

Current syntax uses `--key`/`--jql` plus `--status` for transitions; it does not use a positional key with `--transition`. See [references/commands.md](references/commands.md#write-operations-use-with-caution).

## Verify ownership at implementation start and closure

Revisit the linked Jira task when the user starts implementation or requests closure, even if it was created during planning or in another session. Sprint membership does not imply assignment.

- At implementation start, before making code changes, check the assignee and immediately assign any unassigned task to the authenticated Jira user (`@me`) unless the user or project specifies otherwise. Verify the assignment before proceeding. Do not wait until closure. Never silently replace a different assignee; ask if ownership is unclear. Do not auto-assign planning-only tickets.
- At implementation start, also check the active sprint and In Progress status per project instructions. At closure, check ownership again before Done. If already Done, correct a missing assignment without reopening.
- Confirm the active site and user with `acli jira auth status`. For the self-assignment example below, set `EXPECTED_ACCOUNT_ID` from the same authenticated Jira identity (e.g. `GET /rest/api/3/myself`). For a designated user, use their verified account ID both as the expected ID and instead of `@me`. Never match by display name.
- Stop if a read, JSON check or write fails. Only an explicit null assignee permits assignment. If the owner differs, ask before proceeding. The read and write are not atomic. After the final transition, repeat the read-only verification and check the intended status.

```bash
(
  set -eo pipefail
  : "${KEY:?Missing issue key}" "${EXPECTED_ACCOUNT_ID:?Verify the account first}"

  read_issue() {
    acli jira workitem view "$KEY" --json |
      jq -es 'select(length == 1) | .[0].fields | select(has("assignee"))'
  }

  issue=$(read_issue)
  if jq -e '.assignee == null' <<< "$issue" >/dev/null; then
    acli jira workitem assign --key "$KEY" --assignee '@me' --yes --json
    issue=$(read_issue)
  fi
  jq -e --arg expected "$EXPECTED_ACCOUNT_ID" '
    if .assignee.accountId == $expected then
      {accountId: .assignee.accountId, status: .status.name}
    else error("Unexpected owner; stop and confirm assignment") end
  ' <<< "$issue"
)
```

## Link paired issues and record delivery before closure

Identify the hosting platform from the repository remote or issue URL. Use the matching terminology and tools:

| Platform | CLI | Code review | CI evidence |
| --- | --- | --- | --- |
| GitHub | `gh` | Pull request (PR) | Actions workflow run and jobs |
| GitLab | `glab` | Merge request (MR) | Pipeline and jobs |

Apply the following steps to Jira and any paired repository issue within the authorized scope. Check visibility first. Never expose private Jira links, identifiers or internal evidence on a public issue. If a backlink cannot be shared, record the limitation privately in Jira.

1. **As soon as both issues exist**, link the repository issue from Jira and, where permitted, link Jira back from the repository issue. Preserve existing content. Read back each permitted link and verify its destination.
2. **Before closing either issue**, recheck ownership and applicable links. Inspect existing comments to avoid duplicates. Add a concise closing comment to each applicable tracker with:
   - **Code:** verified URLs for the relevant commits and PR or MR, when present. For a direct push, link the commits and state that no PR or MR was used.
   - **Delivery:** CI run or pipeline URL, deployment job URLs and observed outcome per applicable environment, including DR where relevant. Distinguish a successful build from a verified rollout.
   - **Acceptance:** tests and checks actually performed, their results, and any skipped, failed or pending checks. Distinguish staging login verification from production health checks. Omit credentials, tokens and personal data.
3. Use Jira ADF link marks and Markdown on the repository host. Read back each applicable comment and check the saved URLs and outcomes before closing. If required evidence is missing or a write fails, report the gap rather than claiming completion. After closure, verify final states and Jira assignee.

For work without code or deployment, mark those items not applicable. For already closed issues, backfill only missing evidence when authorized, without reopening. Do not create, publish, deploy or close anything solely to satisfy this checklist.

## Jira Issue Titles

When creating or retitling an issue or subtask via CLI or MCP, use `[scope][type] summary`. Follow the project's existing service or repository spelling for the scope. Use a lowercase Conventional Commits type: `feat` for new functionality, `fix` for bug fixes, or e.g. `docs`, `refactor`, `test`, `ci`, `chore` as appropriate. Choose by the change, not the Jira issue type or whether the work is already done.

Example: `[gateway][feat] Support caller-selected authentication modes`.

Check both bracketed prefixes before writing and verify the saved summary afterward. Do not rename existing issues during unrelated updates such as status transitions.

## Rich Text: Write ADF, Not Plain Text or Markdown

Descriptions and comments sent as plain text or Markdown are stored as literal text: URLs are not clickable, and backticks, lists and code fences render as-is. Write an ADF (Atlassian Document Format) JSON document to a file and pass it with `--description-file` (create/edit) or `--body-file` (comment):

```json
{"type": "doc", "version": 1, "content": [
  {"type": "paragraph", "content": [
    {"type": "text", "text": "Delivered in "},
    {"type": "text", "text": "Commit abc1234", "marks": [{"type": "link", "attrs": {"href": "https://git.example.com/example/repo/commit/abc1234"}}]},
    {"type": "text", "text": "; see "},
    {"type": "text", "text": "config.yaml", "marks": [{"type": "code"}]}
  ]},
  {"type": "bulletList", "content": [
    {"type": "listItem", "content": [{"type": "paragraph", "content": [{"type": "text", "text": "First point"}]}]}
  ]},
  {"type": "codeBlock", "attrs": {"language": "json"}, "content": [{"type": "text", "text": "{\"status\": \"ok\"}"}]}
]}
```

```bash
acli jira workitem create --project PROJ --type Task --summary "[gateway][feat] Support caller-selected authentication modes" --description-file desc.adf.json --json
acli jira workitem edit --key PROJ-123 --description-file desc.adf.json --yes --json
acli jira workitem comment create --key PROJ-123 --body-file comment.adf.json --json
```

- Links use a `link` mark with `attrs.href`; identifiers use a `code` mark; JSON, logs and commands use a `codeBlock` node.
- Generate the document with a script (`json.dump`) rather than hand-escaping JSON in the shell.
- Read the work item back and confirm the expected `link` and `codeBlock` nodes exist:

```bash
acli jira workitem view PROJ-123 --json \
  | jq '{links: [.. | objects | select(.type=="link")] | length, codeBlocks: [.. | objects | select(.type=="codeBlock")] | length}'
```

## Resolve fields for the target project

Use standard Jira fields by default. Only look up additional fields when the task or project requires them. Use the target site's field metadata and the project's create or edit metadata for the relevant issue type. Confirm the field's ID, type, allowed values and whether it is writable for that operation.

Never reuse field IDs across sites or infer a field from its display name alone. If multiple fields match or metadata is unavailable, ask for clarification before writing. Request only the fields needed and read back the saved values.

## Common Operations

### View a Ticket

```bash
acli jira workitem view PROJ-123 --json
```

Default fields: `key,issuetype,summary,status,assignee,description`

For additional fields, see [Resolve fields for the target project](#resolve-fields-for-the-target-project).

### Search with JQL

```bash
# Basic project search
acli jira workitem search --jql "project = PROJ" --limit 10 --json

# With pagination for large results
acli jira workitem search --jql "project = PROJ" --paginate --json
```

**JQL Limitations:** Some JQL queries fail. If `key = PROJ-123` fails, use `workitem view` instead:

```bash
# This may fail
acli jira workitem search --jql "key = PROJ-123" --json

# Use this instead
acli jira workitem view PROJ-123 --json
```

### Comments, Attachments, Links

```bash
acli jira workitem comment list --key PROJ-123 --json
acli jira workitem attachment list --key PROJ-123 --json
acli jira workitem link list --key PROJ-123 --json
```

### Projects and Boards

```bash
acli jira project view --key PROJ --json
acli jira board search --limit 10 --json
acli jira board list-sprints --id 123 --json
```

## Command Reference

See [references/commands.md](references/commands.md) for full command list and parameters.

## When to Use acli vs MCP

| Use Case | Recommended Tool |
|----------|------------------|
| View basic ticket info | `acli jira workitem view` |
| Search with simple JQL | `acli jira workitem search` |
| List projects/boards/sprints | `acli` commands |
| Complex JQL with filters | MCP tool |

## Authentication

Check status: `acli jira auth status`

Authentication is configured outside this skill. If auth fails, verify API token configuration.
