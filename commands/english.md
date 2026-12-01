---
description: English practice mode - on, off, status, language, style, or your practice log
argument-hint: on | off | status | lang <language> | style <standard|casual> | log [N] [--all]
allowed-tools: Bash
---

Argument: `$ARGUMENTS`

- `off`: run `touch ~/.claude/english-mode.off`, then say that English mode is off (in the user's native language from `~/.claude/english-mode.json`, or in English if none is set).
- `on`: run `rm -f ~/.claude/english-mode.off`, then say "English mode is on. Write to me in English!"
- `lang <language>`: set `native` to "<Language>" and `auto` to false in `~/.claude/english-mode.json`, keeping other keys (capitalize the language name in English, e.g. "Turkish", "Spanish"), then say in simple English: "OK. I will explain hard parts in <Language>."
- `style <standard|casual>`: set `style` in `~/.claude/english-mode.json`, keeping other keys (create the file if missing). Then for casual say "ok, casual mode on. ill teach u how ppl actually text", for standard say "OK. Back to standard English."
- `log [N] [--all]`: run `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/english_mode.py" log $ARGUMENTS` (drop the word `log` from the arguments) and show the output as is in a code block. In the `diff:` lines `[-word-]` was removed and `{+word+}` was added; when explaining, refer to these. Then add up to 3 short notes in the user's native language about mistakes that repeat in the log (same word, same grammar point). Skip the notes if nothing repeats. This answer can be longer than one line.
- `status` or empty: run `test -f ~/.claude/english-mode.off && echo off || echo on; cat ~/.claude/english-mode.json 2>/dev/null` and report mode, native language and style (default standard) in one line.

Answer in one short line.
