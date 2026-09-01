"""Streaming ``<think … </think>`` tag splitter.

Some local models (notably DeepSeek-R1 served via Ollama) do **not** expose a
dedicated reasoning channel. Instead they emit reasoning inline inside
``<think … </think>`` markers within the token stream. ``StreamingThinkExtractor``
is a small character-level state machine that reconstructs complete thought
blocks even when a tag is split across several incremental tokens, and yields
``(is_thought, text)`` segments that the Ollama provider translates into
``EventKind.THOUGHT`` / ``EventKind.CONTENT``.

The splitter is allocation-light: it buffers only the current segment and
whatever it is mid-way through matching a tag, and it only *emits* a chunk of
content once it is certain that chunk cannot be the start of a new tag. This
means the last few characters of each feed are held back until the next chunk
confirms (or refutes) a tag — guaranteeing tags split across token boundaries
are never mangled, at the cost of a tiny (sub-10-char) emit latency.
"""
from __future__ import annotations

_OPEN = "<think"
_CLOSE = "</think"


class _Segment:
    __slots__ = ("is_thought", "text")

    def __init__(self, is_thought: bool, text: str):
        self.is_thought = is_thought
        self.text = text


class StreamingThinkExtractor:
    """Reconstruct <think>…</think> thought blocks from a token stream.

    States:
      * ``text``        — emitting normal content
      * ``open_probe``  — saw ``<`` and is deciding whether it is ``<think>``
      * ``thinking``    — inside a thought block
      * ``close_probe`` — saw ``<`` while thinking, deciding on ``</think>``
    """

    HOLD = 7

    def __init__(self) -> None:
        self._out: list[_Segment] = []
        self._acc = ""
        self._acc_is_thought = False
        self._state = "text"
        self._probe = ""

    def feed(self, chunk: str) -> list[tuple[bool, str]]:
        self._acc += chunk
        self._drain(emit_incomplete=False)
        emitted = self._out
        self._out = []
        return [(s.is_thought, s.text) for s in emitted]

    def flush(self) -> list[tuple[bool, str]]:
        self._acc_is_thought = self._state == "thinking"
        self._drain(emit_incomplete=True)
        self._state = "text"
        self._acc = ""
        self._acc_is_thought = False
        emitted = self._out
        self._out = []
        return [(s.is_thought, s.text) for s in emitted]

    def _emit(self, text: str, is_thought: bool) -> None:
        if text:
            self._out.append(_Segment(is_thought, text))

    def _drain(self, emit_incomplete: bool) -> None:
        while self._acc:
            c = self._acc[0]
            if self._state == "text":
                if c == "<":
                    nl = self._acc.find("\n")
                    tag_pos = self._acc.find("<think")
                    if tag_pos == 0:
                        self._probe = "<"
                        self._acc = self._acc[1:]
                        self._state = "open_probe"
                        continue
                    if nl == 0:
                        self._emit("\n", False)
                        self._acc = self._acc[1:]
                        continue
                    boundary = min(k for k in (tag_pos, nl) if k != -1)
                    self._emit(self._acc[:boundary], False)
                    self._acc = self._acc[boundary:]
                else:
                    tag_pos = self._acc.find("<think")
                    if tag_pos == -1:
                        hold_from = max(0, len(self._acc) - self.HOLD)
                        self._emit(self._acc[:hold_from], False)
                        self._acc = self._acc[hold_from:]
                    else:
                        self._emit(self._acc[:tag_pos], False)
                        self._acc = self._acc[tag_pos:]

            elif self._state == "open_probe":
                self._probe += c
                self._acc = self._acc[1:]
                low = self._probe.lower()
                if _OPEN.startswith(low):
                    if low == _OPEN:
                        self._commit_open()
                elif self._probe == "<":
                    pass
                else:
                    self._flush_probe(False)
                    self._state = "text"

            elif self._state == "thinking":
                close_pos = self._acc.find("</think")
                if close_pos == 0:
                    self._flush_acc(True)
                    self._probe = "<"
                    self._acc = self._acc[1:]
                    self._state = "close_probe"
                elif close_pos == -1:
                    hold_from = max(0, len(self._acc) - self.HOLD)
                    self._flush_acc(True) if False else None
                    self._emit(self._acc[:hold_from], True)
                    self._acc = self._acc[hold_from:]
                else:
                    self._emit(self._acc[:close_pos], True)
                    self._acc = self._acc[close_pos:]

            elif self._state == "close_probe":
                self._probe += c
                self._acc = self._acc[1:]
                low = self._probe.lower()
                if _CLOSE.startswith(low):
                    if low == _CLOSE:
                        self._commit_close()
                else:
                    self._flush_probe(True)
                    self._state = "thinking"
            break

        if emit_incomplete and self._acc:
            self._emit(self._acc, self._acc_is_thought)
            self._acc = ""

    def _flush_acc(self, _: bool) -> None:
        pass

    def _commit_open(self) -> None:
        self._flush_acc(True)
        self._acc = ""
        self._acc_is_thought = True
        self._probe = ""
        self._state = "thinking"

    def _commit_close(self) -> None:
        self._flush_acc(False) if False else None
        self._acc = ""
        self._acc_is_thought = False
        self._probe = ""
        self._state = "text"

    def _flush_probe(self, as_thought: bool) -> None:
        if self._probe:
            self._emit(self._probe, as_thought)
            self._probe = ""
