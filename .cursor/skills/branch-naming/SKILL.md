---
name: branch-naming
description: >-
  Defines Git branch names for feature development and bug fixes in
  Food-Delivery-System. Use whenever creating or renaming a branch.
---

# Food-Delivery-System Branch Naming

Follow this skill whenever creating or renaming a Git branch.

## Branch prefixes

Use these prefixes:

| Work type | Prefix     | Example                       |
| --------- | ---------- | ----------------------------- |
| Feature   | `feature/` | `feature/user-registration`   |
| Bug fix   | `bugfix/`  | `bugfix/order-total-rounding` |

Do not use prefixes such as `fix/` or `feat/` unless the repository is
explicitly changed to use another convention.

## Branch format

```text
<prefix><short-descriptive-slug>
```

Rules:

- Use lowercase letters
- Separate words with hyphens
- Keep names short but descriptive
- Describe the behavior or outcome
- Do not include spaces
- Do not include personal names
- Do not include ticket or issue numbers unless they provide useful context
- Do not include implementation-only words when a user-visible name is clearer

Good examples:

```text
feature/user-registration
feature/restaurant-menu
feature/order-tracking
bugfix/order-total-rounding
bugfix/login-session-expiry
bugfix/delivery-address-validation
```

Avoid:

```text
feature/feature1
bugfix/fix
my-branch
john-test
feature/user_registration
bugfix/Issue-123
```

## Feature branch creation

For new feature work:

1. Start from the latest `dev` branch unless the user explicitly requests
   another base.
2. Create a descriptive `feature/<slug>` branch.
3. Confirm the branch name is understood before continuing if it could be
   ambiguous.
4. Update project history with the branch name and intended feature.

Commands:

```powershell
git switch dev
git pull --ff-only origin dev
git switch -c feature/<descriptive-slug>
```

## Bug branch creation

For bug fixes:

1. Start from the latest `dev` branch unless the bug belongs in a hotfix or
   another approved branch.
2. Create `bugfix/<slug>`.
3. Describe the incorrect behavior or affected operation.
4. Update project history with the bug symptom and branch name.

Commands:

```powershell
git switch dev
git pull --ff-only origin dev
git switch -c bugfix/<descriptive-slug>
```

## Promotion flow

Use this sequence for feature and bug-fix changes:

```text
feature/<slug> or bugfix/<slug> -> dev -> main
```

- Develop the change on its feature or bugfix branch, created from the latest
  `dev`.
- Promote it to `dev` only after the applicable QA cases, tests, formatting,
  lint, build, and review checks pass.
- Promote from `dev` to `main` only after the full applicable release checks
  pass and there are no unresolved QA blockers.
- Ask the user which branch to push to before every push unless the current
  request already names the destination. Confirm the remote too if it is
  unclear. Do not infer the destination branch from the active branch or its
  upstream.
- Do not automatically push, merge, or promote a change when checks pass.
  Obtain explicit user authorization for each push and promotion.
- If any required check fails or cannot run, report that before asking to
  proceed; do not present the change as release-ready.

## Branch protection

- Never create, rename, or switch branches as an unintended side effect.
- Do not delete `main` or `dev`.
- Do not rename an existing branch unless the user explicitly requests it.
- Do not push a branch unless the user explicitly permits the exact push.
- Do not merge a feature or bug branch unless explicitly requested.

## Branch name confirmation

Before creating a branch, the agent should present:

```text
Suggested branch: feature/<descriptive-slug>
Base branch: dev
Reason: <feature or bug summary>
```

Then wait for explicit approval if the branch name could affect work across
multiple features or if the intended bug or feature is unclear.

Routine, clearly named work may proceed using repository conventions.
