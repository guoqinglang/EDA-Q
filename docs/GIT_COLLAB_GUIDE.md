# QEDA Git Collaboration Guide

This document defines a practical Git/GitHub collaboration workflow for the QEDA repository.

## 1. Current Repository Situation

The repository already has:

- a local Git repository initialized
- a remote `origin`
- a `main` branch
- GitHub synchronization established through SSH

This guide explains how team members should work on top of that baseline.

## 2. Collaboration Goal

The purpose of the Git workflow is to make it easy to:

- understand who is working on what
- reduce conflicts on the `main` branch
- keep QEDA in a runnable state
- review important changes before merging
- track feature progress by branch, commit, and pull request

## 3. Recommended Branch Strategy

Do **not** use `main` as the daily development branch for everyone.

Use the following convention:

- `main`
  - stable integration branch
  - should always stay runnable

- feature branches
  - one branch per feature or task

Recommended branch naming:

- `feature/sample-library`
- `feature/gds-compare`
- `feature/layout-import`
- `feature/hierarchical-export`
- `fix/window-launch`
- `docs/release-notes`

## 4. Daily Workflow

### Start of day

Pull the latest stable code:

```bash
git checkout main
git pull origin main
```

Create or switch to your work branch:

```bash
git checkout -b feature/your-task-name
```

If the branch already exists:

```bash
git checkout feature/your-task-name
git pull origin feature/your-task-name
```

### During development

Check local changes:

```bash
git status
```

Review local diffs:

```bash
git diff
```

Commit in small, meaningful units:

```bash
git add .
git commit -m "add sample library viewer actions"
```

### End of work session

Push your branch:

```bash
git push -u origin feature/your-task-name
```

## 5. Syncing With Teammates

### To see whether teammates changed `main`

```bash
git fetch origin
git log HEAD..origin/main --oneline
```

### To update your feature branch from `main`

```bash
git checkout main
git pull origin main
git checkout feature/your-task-name
git merge main
```

If your team prefers rebasing:

```bash
git checkout feature/your-task-name
git rebase main
```

## 6. Pull Request Workflow

Recommended merge flow:

1. Push feature branch to GitHub
2. Open a Pull Request into `main`
3. Add a short summary
4. Include test/verification notes
5. Merge only after review

Recommended PR content:

- what changed
- why it changed
- how it was tested
- screenshots or comparison outputs if UI/GDS-related

## 7. Commit Message Guidelines

Use concise, intent-oriented commit messages.

Recommended examples:

- `add sample design library panel`
- `implement hierarchical GDS export`
- `improve GDS comparison workflow`
- `fix window launch lifecycle on Windows`
- `add release notes and documentation index`

Prefer small commits over one giant commit containing unrelated work.

## 8. What Should Go Into Git

Should be committed:

- source code
- scripts
- docs
- configuration
- templates
- unit tests

Should generally not be committed:

- generated `dist/` artifacts
- local logs
- caches
- temporary compare exports
- local environment folders
- very large generated GDS/OASIS outputs unless explicitly intended as benchmark assets

## 9. Conflict Resolution Advice

If conflicts happen:

1. run `git status`
2. open the conflicted files
3. resolve conflict markers manually
4. run tests or at least syntax checks
5. commit the resolved state

Recommended minimum validation after conflict resolution:

```bash
python -m py_compile qeda/app.py
```

or relaunch:

```bash
python -m qeda
```

## 10. Recommended Team Rules For QEDA

For this project specifically:

- keep `main` runnable
- use one feature branch per topic
- do not mix UI, export, and unrelated docs changes in the same commit unless they are part of one feature
- attach screenshots for UI changes
- attach compare reports or GDS summaries for geometry/export changes
- update docs when a major workflow or architecture change lands

## 11. How To Know Teammate Progress

### In GitHub

Check:

- branch list
- commit history
- pull requests
- file history

### In local Git

Fetch first:

```bash
git fetch origin
```

Then inspect:

```bash
git branch -a
git log --oneline --graph --decorate --all -20
```

To see who changed a file:

```bash
git blame path/to/file.py
```

## 12. Recommended Release Rhythm

Use milestone-based integration:

- complete a feature
- validate locally
- merge via PR
- update release notes
- tag or record a release milestone

For example:

- `v7.0.0-alpha.1`
- `v7.0.0-alpha.2`
- `v7.0.0-beta.1`

## 13. Current Sync Status Interpretation

There are two different meanings of "synchronized":

### Commit history synchronized

This means:

- local `HEAD`
- remote `origin/main`

point to the same commit.

### Working tree synchronized

This means:

- there are no local modified or untracked files

Only when both conditions are true is the local repository fully in sync with GitHub.

## 14. Practical Command Set

### Create a branch

```bash
git checkout -b feature/your-task-name
```

### Update from remote

```bash
git fetch origin
git pull origin main
```

### Commit local work

```bash
git add .
git commit -m "your message"
```

### Push branch

```bash
git push -u origin feature/your-task-name
```

### Push main

```bash
git push -u origin main
```

## 15. Recommended Next Process Improvement

To make team collaboration even cleaner later, consider adding:

- branch protection for `main`
- pull request template
- issue template
- changelog discipline
- release tagging rules
