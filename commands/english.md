---
description: English practice mode - on, off, status, or set your native language
argument-hint: on | off | status | lang <language> | style <standard|casual>
allowed-tools: Bash
---

Argument: `$ARGUMENTS`

- `off`: run `touch ~/.claude/english-mode.off`, then say that English mode is off (in the user's native language from `~/.claude/english-mode.json`, or in English if none is set).
- `on`: run `rm -f ~/.claude/english-mode.off`, then say "English mode is on. Write to me in English!"
- `lang <language>`: set `native` to "<Language>" and `auto` to false in `~/.claude/english-mode.json`, keeping other keys (capitalize the language name in English, e.g. "Turkish", "Spanish"), then say in simple English: "OK. I will explain hard parts in <Language>."
- `style <standard|casual>`: set `style` in `~/.claude/english-mode.json`, keeping other keys (create the file if missing). Then for casual say "ok, casual mode on. ill teach u how ppl actually text", for standard say "OK. Back to standard English."
- `status` or empty: run `test -f ~/.claude/english-mode.off && echo off || echo on; cat ~/.claude/english-mode.json 2>/dev/null` and report mode, native language and style (default standard) in one line.

Answer in one short line.
