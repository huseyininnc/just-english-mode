# just-english-mode

A Claude Code plugin for people who want to get better at English while they work.

Turn it on and Claude only accepts prompts written in English. Every reply starts with your sentence rewritten in correct English and ends with three sentence patterns you can use next. You practice writing English every time you ask Claude for something, without stopping to study.

![demo](docs/demo.gif)

## What happens

You write in another language. The prompt never reaches Claude (so it costs no tokens) and you see:

```
English only, please! Write your message in English and send it again.
Try these:
  1. There is an error in ___. Please fix it.
  2. ___ does not work. Can you find the problem?
  3. I see this error: ___. What is wrong?
```

The patterns change every time. In the middle of a conversation they come from Claude's last reply, so they fit what you are doing.

You write in English, even broken English:

```
> there is a error in login page, pls fix
```

Claude does the work and replies like this:

```
Better: There is an error on the login page. Please fix it.

(the answer: easy parts in very simple English, hard parts in your language)

Try next:
1. Please test ___ again.
2. Why did ___ happen?
3. Can you show me the new ___?
```

## Install

In Claude Code:

```
/plugin marketplace add huseyininnc/just-english-mode
/plugin install just-english-mode@just-english-mode
```

Restart Claude Code. The mode is on by default. Needs `python3` on your PATH.

## Commands

| Command | What it does |
|---|---|
| `/english off` | Turn the mode off |
| `/english on` | Turn it on again |
| `/english lang Spanish` | Set your native language. Claude explains hard parts in it |
| `/english style casual` | Learn chat English: the `Better:` line is how a native types on Discord (`idk`, `tbh`, `ngl`), with a `Slang:` line that explains each abbreviation |
| `/english style standard` | Back to correct, neutral English (default) |
| `/english log` | Show your last 20 prompts next to the `Better:` line Claude gave, with a word diff (`[-removed-]` `{+added+}`; red and green when you run the script in a terminal), plus notes on mistakes you repeat. `/english log 50` shows more, `--all` also shows prompts that needed no fix |
| `/english status` | Show mode, language and style |

If you don't set a language, the plugin guesses it from the first prompt it blocks. Until then Claude answers in simple English.

## How it works

It is a `UserPromptSubmit` hook (`scripts/english_mode.py`, no dependencies). Before a prompt goes to Claude, the script checks it:

- letters outside ASCII (Turkish `ğış`, Spanish `ñ`, Cyrillic, Arabic, Chinese, Japanese, Korean and other scripts)
- frequent words of Turkish, Spanish, Portuguese, German, French, Italian, Indonesian and Dutch typed without accents (`nasil`, `puedes`, `bitte`)

Code blocks, `inline code`, file paths, URLs and pasted text are ignored, so you can paste an error message in any language.

English prompts pass with a short note for Claude that asks for the `Better:` line and the `Try next:` patterns.

A `Stop` hook reads the finished reply and writes your prompt and the `Better:` line (and `Slang:` in casual style) to `~/.claude/english-mode.log`, one JSON object per line. Blocked prompts go there too. Nothing leaves your machine; delete the file to start over.

The check is a heuristic. A short sentence in a language it has no word list for, typed without accents, can get through. Random letters like `asdasd` also pass.

State lives in `~/.claude`: `english-mode.off` (mode off), `english-mode.json` (your language and style), `english-mode.last` (patterns shown last, so they don't repeat), `english-mode.log` (your practice log).

## License

MIT

## Headless sessions and bots

The mode only applies to interactive terminal sessions. Runs started with `claude -p`, the Agent SDK, or any bot or
script that drives Claude Code are skipped, so they keep working with prompts in any language. To change this for one
process, set `JUST_ENGLISH_MODE=on` (force the mode) or `JUST_ENGLISH_MODE=off` (disable it) in its environment.
