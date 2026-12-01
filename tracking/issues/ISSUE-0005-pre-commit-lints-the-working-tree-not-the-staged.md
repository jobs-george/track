---
id: ISSUE-0005
title: pre-commit lints the working tree, not the staged content
type: debt
status: open
severity: low
campaign:
waiting_on:
opened: 2026-12-01
closed:
aliases: []
---

# ISSUE-0005: pre-commit lints the working tree, not the staged content

## Problem

The pre-commit hook runs `track lint` on the working tree. A commit that stages only part of the tracking changes can pass while the committed state is inconsistent, or fail because of unstaged changes. Low impact because agents stage everything; a fix would lint a temporary checkout of the index.

## Evidence

File:line references, commands run, output. Facts only; mark anything unverified "(unverified)".

## Repro

## Fix / acceptance

## Log

- 2026-12-01: opened.
