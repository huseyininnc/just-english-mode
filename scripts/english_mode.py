#!/usr/bin/env python3
"""just-english-mode: a UserPromptSubmit hook for Claude Code.

Prompts that are not in English are blocked before they reach Claude, and the
user sees 3 English sentence patterns to try instead. English prompts pass,
with extra context that tells Claude to start the reply with a corrected
version of the user's sentence and end it with 3 patterns for the next prompt.

State lives in ~/.claude:
  english-mode.off   exists = mode off (`/english off`, `/english on`)
  english-mode.json  {"native": "<language>", "auto": bool, "style": "standard"|"casual"};
                     native is set by `/english lang <language>` or guessed from a
                     blocked prompt, style by `/english style <standard|casual>`
  english-mode.last  patterns shown last time, so the next block shows new ones

Only interactive terminal sessions are affected. Headless runs (`claude -p`, the
Agent SDK, bots and scripts that start Claude Code) report a different
CLAUDE_CODE_ENTRYPOINT and are skipped, so a bot that feeds non-English text to
Claude does not get every prompt blocked. Override per process with the
JUST_ENGLISH_MODE environment variable: "on" forces the mode, "off" disables it.
"""
import json
import os
import random
import re
import sys
import unicodedata

HOME = os.path.expanduser("~/.claude")
OFF_FLAG = os.path.join(HOME, "english-mode.off")
CONFIG_FILE = os.path.join(HOME, "english-mode.json")
LAST_FILE = os.path.join(HOME, "english-mode.last")

# Frequent words of other languages, written in plain ASCII (people often type
# without accents). Words that are also common English words are left out.
FOREIGN_WORDS = {
    "Turkish": {
        "ve", "bir", "bu", "su", "icin", "ne", "nasil", "neden", "nedir", "niye",
        "yap", "yapar", "yapalim", "yaz", "mi", "mu", "misin", "musun", "de", "da",
        "ile", "gibi", "ama", "cok", "var", "yok", "olarak", "olsun", "bana",
        "sana", "biz", "siz", "onu", "bunu", "sunu", "tamam", "evet", "hayir",
        "lutfen", "sonra", "simdi", "devam", "et", "eder", "ettim", "oldu", "olur",
        "degil", "hangi", "nerede", "kadar", "daha", "artik", "hemen", "bak",
        "gonder", "kaldir", "ekle", "sil", "calistir", "neler", "bunlar", "sey",
        "abi", "hocam", "kanka", "tesekkurler", "sagol", "merhaba", "selam",
    },
    "Spanish": {
        "el", "los", "las", "que", "de", "y", "en", "un", "una", "por", "para",
        "es", "como", "pero", "esto", "este", "hacer", "puedes", "quiero",
        "favor", "necesito", "donde", "cuando", "porque", "muy", "tambien",
        "hola", "gracias", "del", "lo", "mi", "tu", "esta", "hay", "si",
    },
    "Portuguese": {
        "os", "que", "de", "em", "um", "uma", "para", "com", "nao", "voce",
        "isso", "este", "fazer", "pode", "quero", "obrigado", "ola", "muito",
        "tambem", "porque", "onde", "quando", "mas", "do", "da", "no", "na",
        "esta", "meu", "por",
    },
    "German": {
        "der", "das", "und", "nicht", "ich", "du", "ein", "eine", "mit", "fur",
        "auf", "bitte", "kannst", "danke", "wie", "warum", "auch", "aber",
        "oder", "wir", "sie", "zu", "dem", "ist", "es", "mir", "mein", "hallo",
    },
    "French": {
        "le", "la", "les", "et", "est", "une", "des", "pour", "avec", "que",
        "qui", "je", "tu", "vous", "nous", "pas", "ce", "cette", "fais", "peux",
        "merci", "bonjour", "pourquoi", "comment", "mais", "aussi", "sur",
        "dans", "du", "un", "il", "moi",
    },
    "Italian": {
        "il", "lo", "gli", "che", "di", "un", "una", "non", "sono", "questo",
        "fare", "puoi", "grazie", "ciao", "perche", "ma", "anche", "della",
        "nel", "mi", "ho", "come", "cosa", "per",
    },
    "Indonesian": {
        "yang", "ini", "itu", "saya", "kamu", "tidak", "dengan", "untuk",
        "bisa", "apa", "tolong", "bagaimana", "kenapa", "sudah", "akan", "juga",
        "aku", "dan", "di", "ke",
    },
    "Dutch": {
        "het", "een", "en", "niet", "ik", "je", "van", "voor", "dat", "wat",
        "hoe", "waarom", "kun", "alsjeblieft", "dank", "ook", "maar", "mijn",
    },
}

# Common English words; a prompt full of these is English even if it has a
# few foreign-looking tokens ("de" in a variable name, a Spanish place name).
ENGLISH_WORDS = set("""
a an the and or but if then so to of in on at for from with by about as into
i you he she it we they me my your our their this that these those there here
is are was were be been am do does did have has had can could will would should
may might must not no yes ok okay please thanks thank what why how when where
which who all any some more most new old good bad first next last just also
only very now again make add fix run test show tell help use change remove
write read open close find check start stop give get set want need like know
see look try work works working error bug file code page app line it's don't
can't doesn't isn't i'm let's one two three up down out
""".split()) | set("""
thx ty pls plz idk ik ig imo tbh ngl lol lmao btw rn fr u ur r ya yeah yep
nah gonna wanna gotta kinda lemme dunno bro dude omg wtf smh brb gg np yw
""".split())

SCRIPT_LANGUAGE = [
    ("CYRILLIC", "Russian"), ("ARABIC", "Arabic"), ("HEBREW", "Hebrew"),
    ("GREEK", "Greek"), ("DEVANAGARI", "Hindi"), ("THAI", "Thai"),
    ("HANGUL", "Korean"), ("HIRAGANA", "Japanese"), ("KATAKANA", "Japanese"),
    ("CJK", "Chinese"), ("BENGALI", "Bengali"), ("TAMIL", "Tamil"),
]
LATIN_HINTS = [
    ("ğışİ", "Turkish"), ("ñ¿¡", "Spanish"), ("ãõ", "Portuguese"), ("ß", "German"),
    ("œ", "French"), ("ąęłńśźż", "Polish"), ("řůěš", "Czech"), ("ăâîșț", "Romanian"),
    ("ơư", "Vietnamese"),
]

PATTERNS = {
    "fix": [
        "There is an error in ___. Please fix it.",
        "___ does not work. Can you find the problem?",
        "I see this error: ___. What is wrong?",
        "___ is broken. Please fix it.",
        "Why does ___ give an error?",
        "The page shows ___. It is wrong.",
        "Please find the bug in ___.",
        "___ stopped working today. Can you help?",
        "I get this message: ___. How can I fix it?",
        "Something is wrong with ___. Please check it.",
    ],
    "create": [
        "Please make a new ___ for ___.",
        "Add ___ to ___.",
        "Write a ___ that does ___.",
        "Can you create a ___ for me?",
        "I need a ___. It must ___.",
        "Please build a simple ___.",
        "Add a new button to ___.",
        "Make a list of ___.",
        "Write a short ___ about ___.",
        "I want a ___ like ___.",
    ],
    "explain": [
        "What is ___?",
        "Why does ___ happen?",
        "How can I ___? Please explain step by step.",
        "What does ___ do?",
        "Can you explain ___ in simple words?",
        "What is the difference between ___ and ___?",
        "When should I use ___?",
        "Is ___ a good idea?",
        "Show me an example of ___.",
        "How does ___ work?",
    ],
    "continue": [
        "Please continue.",
        "What is the next step?",
        "Go on with ___.",
        "Where did we stop?",
        "Let's continue with ___.",
        "OK, now do ___.",
        "What do we need to do now?",
        "Finish ___, please.",
        "Start the next task.",
        "Good. Now ___.",
    ],
    "change": [
        "Please change ___ to ___.",
        "Remove ___ from ___.",
        "I don't like ___. Make it ___.",
        "Make ___ bigger.",
        "Update ___ to the new version.",
        "Delete ___. We don't need it.",
        "Move ___ to ___.",
        "Rename ___ to ___.",
        "Make ___ more simple.",
        "Use ___ instead of ___.",
    ],
    "run": [
        "Run ___ and show me the result.",
        "Test ___. Does it work?",
        "Check ___ for me, please.",
        "Start ___ on my computer.",
        "Run the tests again.",
        "Try ___ and tell me what happens.",
        "Is ___ running now?",
        "Open ___ in the browser.",
        "Show me the logs of ___.",
        "Did the build pass?",
    ],
}

KEYWORDS = [
    ("fix", r"hata|düzelt|duzelt|bug|çalışmıyor|calismiyor|sorun|patl"),
    ("explain", r"nedir|açıkla|acikla|neden|niye|nasıl|nasil|ne işe|anlat"),
    ("continue", r"devam|sonra|sıradaki|siradaki|kaldığ|kaldig"),
    ("change", r"değiştir|degistir|güncelle|guncelle|sil|kaldır|kaldir"),
    ("run", r"çalıştır|calistir|test|dene|kontrol"),
    ("create", r"yap|oluştur|olustur|ekle|yaz|kur|üret|uret"),
]


def from_history(transcript_path: str) -> list:
    """3 'Try next:' patterns from Claude's last reply in this conversation."""
    if not transcript_path:
        return []
    try:
        with open(transcript_path, "rb") as f:
            f.seek(0, 2)
            f.seek(max(0, f.tell() - 500_000))
            lines = f.read().decode("utf-8", "ignore").splitlines()
    except OSError:
        return []
    for line in reversed(lines):
        try:
            d = json.loads(line)
        except ValueError:
            continue
        if d.get("type") != "assistant":
            continue
        content = (d.get("message") or {}).get("content") or []
        text = "\n".join(c.get("text", "") for c in content if isinstance(c, dict))
        if "Try next:" not in text:
            continue
        tail = text.rsplit("Try next:", 1)[1]
        items = re.findall(r"^\s*(?:\d+[.)]|[-*])\s+(.+?)\s*$", tail, flags=re.M)
        items = [i.strip("*` ") for i in items if i.strip()]
        if items:
            return items[:3]
    return []


def strip_non_prose(text: str) -> str:
    text = re.sub(r"<pasted_content[^>]*>.*?</pasted_content[^>]*>", " ", text, flags=re.S)
    text = re.sub(r"```.*?```", " ", text, flags=re.S)
    text = re.sub(r"`[^`]*`", " ", text)
    text = re.sub(r"https?://\S+", " ", text)
    text = re.sub(r"(?:~|\.{1,2})?/\S+", " ", text)  # paths
    text = re.sub(r"\S+\.\w{1,5}\b", " ", text)      # file names
    return text


def load_config() -> dict:
    try:
        with open(CONFIG_FILE, encoding="utf-8") as f:
            data = json.load(f)
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def save_config(cfg: dict) -> None:
    try:
        with open(CONFIG_FILE, "w", encoding="utf-8") as f:
            json.dump(cfg, f, ensure_ascii=False)
    except OSError:
        pass  # the hook must never break the user's prompt over a state file


def detect(text: str):
    """Return (is_english, language_guess). language_guess may be None."""
    prose = strip_non_prose(text)
    letters = [c for c in prose if c.isalpha()]
    if not letters:
        return True, None

    non_ascii = [c for c in letters if ord(c) > 127]
    if len(non_ascii) >= 2 or len(non_ascii) / len(letters) > 0.05:
        guess = None
        for chars, lang in LATIN_HINTS:
            if any(c in chars for c in non_ascii):
                guess = lang
                break
        if guess is None:
            for c in non_ascii:
                name = unicodedata.name(c, "")
                guess = next((lang for key, lang in SCRIPT_LANGUAGE if key in name), None)
                if guess:
                    break
        if guess is None or guess in FOREIGN_WORDS:
            guess = best_word_match(prose) or guess
        return False, guess

    words = re.findall(r"[a-z']+", prose.lower())
    if not words:
        return True, None
    english = sum(1 for w in words if w in ENGLISH_WORDS)
    lang = best_word_match(prose)
    foreign = sum(1 for w in words if lang and w in FOREIGN_WORDS[lang] and w not in ENGLISH_WORDS)
    if foreign >= 2 and foreign >= english:
        return False, lang
    if len(words) <= 4 and foreign >= 1 and english == 0:
        return False, lang
    return True, None


def best_word_match(prose: str):
    words = re.findall(r"[a-z]+", strip_accents(prose.lower()))
    scores = {
        lang: sum(1 for w in words if w in vocab and w not in ENGLISH_WORDS)
        for lang, vocab in FOREIGN_WORDS.items()
    }
    lang, score = max(scores.items(), key=lambda kv: kv[1])
    return lang if score > 0 else None


def strip_accents(text: str) -> str:
    text = text.replace("ı", "i").replace("İ", "i")
    return "".join(
        c for c in unicodedata.normalize("NFD", text) if unicodedata.category(c) != "Mn"
    )


def suggest(text: str) -> list:
    try:
        with open(LAST_FILE, encoding="utf-8") as f:
            last = set(f.read().splitlines())
    except OSError:
        last = set()
    low = text.lower()
    pool = None
    for key, rx in KEYWORDS:
        if re.search(rx, low):
            pool = PATTERNS[key]
            break
    if pool is None:
        pool = [t for ts in PATTERNS.values() for t in ts]
    fresh = [t for t in pool if t not in last]
    picks = random.sample(fresh if len(fresh) >= 3 else pool, 3)
    try:
        with open(LAST_FILE, "w", encoding="utf-8") as f:
            f.write("\n".join(picks))
    except OSError:
        pass
    return picks


def block_suggestions(prompt: str, transcript_path: str) -> str:
    hist = from_history(transcript_path)
    if hist:
        head = "From our chat, you can say:"
        items = hist + [t for t in suggest(prompt) if t not in hist][: 3 - len(hist)]
    else:
        head = "Try these:"
        items = suggest(prompt)
    return head + "\n" + "\n".join(f"  {i}. {t}" for i, t in enumerate(items, 1))


def reply_rules(native, style="standard") -> str:
    if native:
        lang_rule = (
            f"The user's native language is {native}. Reply in {native}; explain easy "
            "parts with very simple English words and short sentences, complex parts in "
            f"{native}."
        )
    else:
        lang_rule = (
            "Reply in simple English (A2 level, short sentences). The user can set a "
            "native language with `/english lang <language>`."
        )
    if style == "casual":
        gloss = f" in {native}" if native else ""
        style_rule = (
            "STYLE = CASUAL: the user wants to learn everyday online chat English, the "
            "way teens and young people text on Discord. START the reply with one line "
            "'Better: <the user's message rewritten as a native speaker would type it in "
            "a casual chat>': mostly lowercase, short, light punctuation, common "
            "abbreviations where a native would really use them (idk, tbh, ngl, btw, rn, "
            "fr, imo, thx, lol, u, gonna, wanna). Keep the meaning; fix real mistakes "
            "(wrong word, wrong order) but do not make it formal. Do not stuff in slang "
            "that sounds forced. On the next line write 'Slang: ' and explain each "
            f"abbreviation or slang word used in the Better line or in the user's message"
            f"{gloss} (e.g. 'idk = I don't know'); skip this line if there is none. END "
            "the reply with 'Try next:' and 3 short casual chat-style patterns (use ___ "
            "for blanks) the user can use for their likely next prompt."
        )
    else:
        style_rule = (
            "START the reply with one line 'Better: <the user's message rewritten in "
            "correct, natural English>' with no explanation (if it is already perfect, "
            "repeat it as is). END the reply with 'Try next:' and 3 short A2-level "
            "English sentence patterns (use ___ for blanks) that the user can use for "
            "their likely next prompt."
        )
    return (
        "ENGLISH PRACTICE MODE ON (just-english-mode plugin): the user writes in English "
        f"to practice. {lang_rule} {style_rule}"
    )


def active_here() -> bool:
    """True when this Claude Code process should get the English-only rules."""
    override = os.environ.get("JUST_ENGLISH_MODE", "").strip().lower()
    if override in ("off", "0", "false", "no"):
        return False
    if override in ("on", "1", "true", "yes"):
        return True
    # Interactive terminal sessions use "cli"; -p / SDK / bots use other values.
    return os.environ.get("CLAUDE_CODE_ENTRYPOINT", "cli") == "cli"


def main() -> None:
    if os.path.exists(OFF_FLAG) or not active_here():
        return
    try:
        data = json.load(sys.stdin)
    except ValueError:
        return
    prompt = (data.get("prompt") or "").strip()
    if not prompt or re.match(r"^/\S*english\b", prompt):
        return

    cfg = load_config()
    is_english, guess = detect(prompt)
    if not is_english:
        if guess and (not cfg.get("native") or cfg.get("auto")):
            cfg.update(native=guess, auto=True)
            save_config(cfg)
        print(json.dumps({
            "decision": "block",
            "reason": (
                "English only, please! Write your message in English and send it again.\n"
                + block_suggestions(prompt, data.get("transcript_path", ""))
            ),
        }, ensure_ascii=False))
        return

    print(json.dumps({
        "hookSpecificOutput": {
            "hookEventName": "UserPromptSubmit",
            "additionalContext": reply_rules(cfg.get("native"), cfg.get("style", "standard")),
        }
    }))


if __name__ == "__main__":
    main()
