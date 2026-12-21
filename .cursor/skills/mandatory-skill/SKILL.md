---
name: mandatory-skill
description: >-
  Applies repository safety and project skill routing for every coding, PR,
  review-comment, commit, and push task. Use for all implementation and Git
  workflow work in Food-Delivery-System.
---

# Food-Delivery-System Repository Workflow

Follow this skill whenever working on code, pull request comments, commits,
tests, or pushes for **Food-Delivery-System**.

## Mandatory skill routing

Before writing code or changing a repository, inspect the available project
skills in `.cursor/skills/` and determine which skills apply.

Use only skills that are relevant to the current task. Do not load, invoke, or
apply unrelated skills just because they are available. If the task scope
changes, reassess which skills are relevant.

Examples:

- Working on Food-Delivery-System requirements or implementation: use `project-context`
- Developing a feature or fixing a bug: use `project-context`,
  `qa-validation`, and `project-change-log`
- Reviewing a PR, diff, or branch: use `pr-review`
- Architecture, requirements, feature, library, UX, or trade-off decisions: use `decision-brainstorming`
- Creating or changing a Git branch: use `branch-naming`
- Every implementation or repository change: use `project-change-log`
- Pull request comment resolution: use `pr-review` and `mandatory-skill`;
  also use `qa-validation` if code behavior changes
- Git operations: use `mandatory-skill`

Rules:

1. Read and follow every relevant skill, checklist, and standards file.
2. Do not silently replace a project skill with generic instructions.
3. Apply stricter project requirements before general preferences.
4. If a requested task conflicts with a skill, stop and ask before proceeding.
5. Re-read project skills after the task scope changes.

## Permission gate

Never commit or push to GitHub or any remote repository without the user's
explicit permission, except for the standing feature PR authorization below.

### Standing authorization for future feature PRs

The user has authorized the following workflow for **future completed
features**, after applicable required checks pass and the final diff is
reviewed:

1. Create a focused commit on the feature branch.
2. Push that feature branch to `origin`.
3. Open a pull request targeting `dev`.

This authorization does not apply to the already active
`feature/flask-backend-foundation` work; it was given "from next time."
If a relevant required check fails or cannot run, stop and ask the user how to
proceed before committing, pushing, or opening the PR.

This authorization covers only the feature-branch commit, push to `origin`,
and PR creation targeting `dev`. It does not authorize direct pushes to
`dev` or `main`, merging, force-pushing, changing settings, posting or
resolving review comments, approving PRs, or unrelated GitHub actions.

Permission is required separately for:

- Creating a commit
- Pushing a branch
- Pushing to an existing branch
- Force-pushing
- Creating or updating a pull request
- Changing repository settings or protections
- Posting or resolving review comments
- Approving or merging a pull request

The standing authorization for future completed feature PRs is the only
exception to asking separately for a feature-branch commit, push to `origin`,
and PR creation targeting `dev`.

Read-only Git operations do not require this gate:

- `git status`
- `git diff`
- `git log`
- `git fetch`
- `git branch --list`
- `git remote -v`

Do not use indirect or implied permission. A general request to "fix the
issue" is not permission to commit or push.

For pushes outside the standing feature PR workflow, ask the user which
branch they want as the destination unless the current request names it. Use
the ask-user tool when the branch is unspecified. Confirm the remote as well
if it is not unambiguous; never infer the destination branch from the
checked-out branch, upstream, or default branch.

Before a Git action, state:

```text
This will create a commit on <branch> / push <local> to <remote>/<branch>.
```

Wait for explicit approval unless the user has clearly authorized the exact
action in the current request or the standing feature PR authorization above
applies.

## Safe coding workflow

1. Inspect the repository, project skills, and current branch.
2. Identify relevant existing patterns, tests, and documentation.
3. Make a complete, surgical change.
4. Add or update focused tests.
5. Run the smallest relevant validation commands.
6. Review the final diff for secrets, unrelated changes, and generated files.
7. Report what changed and validation performed.

Do not commit as a side effect of implementing or fixing code, except when
completing a future feature under the standing feature PR authorization above.

## Pull request comment workflow

When solving PR comments:

1. Read the PR comment and its existing thread.
2. Identify whether the comment is valid, in progress, or needs clarification.
3. Apply all relevant project standards.
4. Change the smallest correct set of files.
5. Add or update tests for the changed behavior.
6. Validate the fix.
7. Summarize the addressed comments.
8. Do not post a resolution or new comment unless explicitly requested.
9. Do not commit or push unless explicitly requested.

When a comment conflicts with repository architecture or behavior, explain the
conflict and ask for a decision instead of guessing.

## Commit rules

Only create a commit after:

1. The user explicitly permits the commit or the standing feature PR
   authorization applies.
2. The relevant project skills have been followed.
3. Tests and validation have been run or limitations are clearly reported.
4. The diff has been reviewed.
5. No secrets or generated credential files will be committed.

Use a focused commit message that describes the change.

## Push rules

Only push after:

1. The user explicitly permits pushing or the standing feature PR
   authorization applies.
2. The user has confirmed the destination and remote, or the standing feature
   PR authorization specifies feature branch to `origin`.
3. The commit is complete and validated.
4. The repository has no unexpected user changes that would be overwritten.

Never force-push unless the user explicitly requests force-push and confirms
the target branch.

## Branch promotion flow

For feature and bug-fix work, follow this sequence:

1. Create and work on `feature/<slug>` or `bugfix/<slug>`, based on the latest
   `dev` branch.
2. Promote the completed change to `dev` only after the relevant QA test cases,
   automated checks, formatting, lint, build, and review requirements pass.
3. Promote from `dev` to `main` only after the complete applicable release
   checks pass, QA has no unresolved blockers, and the change is ready for
   release.

For future completed features, follow the standing authorization to push the
feature branch to `origin` and open a PR targeting `dev` after checks and
review pass. Do not automatically merge, push directly to `dev`, or push to
`main`. For any other push or promotion, ask the user to confirm the
destination. If a required check cannot run or fails, disclose it and get the
user's direction before promotion.

## Conflict and ambiguity

Stop and ask before proceeding if:

- Git permissions are unclear
- Branch or remote targets are ambiguous
- Existing user changes conflict with the requested implementation
- A relevant project skill conflicts with the repository state
- A requested action could overwrite commits or delete repository history

## Final response

For coding tasks, report:

- Files changed
- Behavior implemented
- Tests or validation run
- Any limitation or remaining risk

For Git tasks, explicitly state whether no commit or push was performed.
