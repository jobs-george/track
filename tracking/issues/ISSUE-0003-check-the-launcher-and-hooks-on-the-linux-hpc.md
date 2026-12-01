---
id: ISSUE-0003
title: Check the launcher and hooks on the Linux HPC
type: task
status: open
severity: medium
campaign: CAMP-01/P8
waiting_on: user
opened: 2026-12-01
closed:
aliases: []
---

# ISSUE-0003: Check the launcher and hooks on the Linux HPC

## Problem

The sh launcher picks the first Python >= 3.11 among python3.13/3.12/3.11/python/python3/py. On HPC, `python` may be 2.7 and Python 3.11 may need `module load`. Check `tracking/bin/track status` and the commit-msg hook there, and that the executable bits survive a clone (status warns if not).

## Evidence

File:line references, commands run, output. Facts only; mark anything unverified "(unverified)".

## Repro

## Fix / acceptance

## Log

- 2026-12-01: opened.
