---
description: English practice mode - on, off, status, or set your native language
argument-hint: on | off | status | lang <language>
allowed-tools: Bash
---

Argument: `$ARGUMENTS`

- `off`: run `touch ~/.claude/english-mode.off`, then say that English mode is off (in the user's native language from `~/.claude/english-mode.json`, or in English if none is set).
- `on`: run `rm -f ~/.claude/english-mode.off`, then say "English mode is on. Write to me in English!"
- `lang <language>`: write `{"native": "<Language>", "auto": false}` to `~/.claude/english-mode.json` (capitalize the language name in English, e.g. "Turkish", "Spanish"), then say in simple English: "OK. I will explain hard parts in <Language>."
- `status` or empty: run `test -f ~/.claude/english-mode.off && echo off || echo on; cat ~/.claude/english-mode.json 2>/dev/null` and report mode and native language in one line.

Answer in one short line.
