# Product Requirements Document (PRD)

## Target User
A developer who already uses one or more coding-agent CLIs and wants a local check before calling an app done.

## Core Value
Block a release when the PRD is still the init template, the host test command exits non-zero, a review still has a Critical or High finding, or no real compile command exits 0.

## Out of Scope
App Factory does not launch Claude, Codex, Hermes, or other agents. It does not edit product code for them, submit builds to a store, read secret values, or retry a failed command on its own.

## Acceptance Criteria
- [x] Gate 1 fails while a required PRD section is still the init template
- [x] Gate 2 runs the host test command and fails on a non-zero exit, including a quoted command
- [x] Gate 3 reports secret-shaped tokens and unresolved Critical or High findings without printing the token
- [x] Gate 4 fails when it cannot select a compile command, and passes only when that command exits 0
