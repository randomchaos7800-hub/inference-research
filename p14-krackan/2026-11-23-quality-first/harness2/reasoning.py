"""Incremental parser for inline reasoning delimiters."""
import re

OPEN = ("<think>", "<thinking>", "<reasoning>")
CLOSE = ("</think>", "</thinking>", "</reasoning>", "<|end|>", "<|message|>", "<channel|>")
CHANNEL = re.compile(r"<\|channel\|>?\s*(analysis|thought)", re.I)
CHANNEL_PREFIX = re.compile(r"<\|channel\|>?\s*([a-z]*)$", re.I)
TAGS = OPEN + CLOSE


class Reasoning:
    def __init__(self):
        self.pending = ""
        self.inside = False
        self.saw_open = False
        self.hidden = ""
        self.visible = ""

    def feed(self, text, final=False):
        self.pending += text
        offset = 0
        while offset < len(self.pending):
            start = self.pending.find("<", offset)
            if start == -1:
                self._append(self.pending[offset:])
                offset = len(self.pending)
                break
            self._append(self.pending[offset:start])
            offset = start
            tail = self.pending[start:].lower()
            tag = next((tag for tag in TAGS if tail.startswith(tag)), None)
            channel = CHANNEL.match(tail)
            if tag or channel:
                if tag in CLOSE and not self.saw_open and tag.startswith("</"):
                    self.hidden += self.visible
                    self.visible = ""
                self.inside = bool(channel or tag in OPEN)
                self.saw_open |= self.inside
                offset += channel.end() if channel else len(tag)
                continue
            prefix = CHANNEL_PREFIX.fullmatch(tail)
            if (any(tag.startswith(tail) for tag in (*TAGS, "<|channel|")) or
                    prefix and any(word.startswith(prefix[1]) for word in ("analysis", "thought"))):
                if not final:
                    break
                # A truncated reasoning delimiter is transport markup.
                offset = len(self.pending)
                break
            self._append("<")
            offset += 1
        self.pending = self.pending[offset:]

    def _append(self, text):
        if self.inside:
            self.hidden += text
        else:
            self.visible += text


def strip_thinking(text):
    parser = Reasoning()
    parser.feed(text or "", final=True)
    return parser.visible.strip()


def estimate_tokens(text):
    return sum(max(1, (len(part) + 3) // 4) for part in re.findall(r"\w+|[^\w\s]", text))
