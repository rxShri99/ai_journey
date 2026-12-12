"""Conversational briefing. PolyAI's Chat API when configured, otherwise a scripted local stand-in."""
from __future__ import annotations

import logging
import re
import uuid

from ..models import Brief, VoiceReply
from ..providers import polyai

log = logging.getLogger("vybe.voice")
_sessions: dict[str, dict] = {}

STYLE_WORDS = {
    "neon-arcade": ("neon", "arcade", "retro", "synth", "bright"),
    "paper-archive": ("paper", "archive", "newspaper", "vintage", "print", "light"),
    "noir-editorial": ("dark", "cinematic", "noir", "documentary", "moody", "premium"),
}


def _style(text: str) -> str:
    t = text.lower()
    return next((k for k, words in STYLE_WORDS.items() if any(w in t for w in words)), "auto")


def _brief(turns: list[str]) -> Brief:
    text = " ".join(turns)
    competitive = bool(re.search(r"competit|trivia|game|quiz|guess|challenge", text, re.I))
    hard = bool(re.search(r"\bhard|difficult|expert|brutal", text, re.I))
    return Brief(
        idea=turns[0][:2000],
        style=_style(text),
        tone="competitive" if competitive else "investigative documentary",
        interaction="trivia" if competitive else "auto",
        difficulty="hard" if hard else "medium",
    )


def _scripted(session: dict, message: str) -> tuple[str, bool]:
    turns = session["turns"]
    if not turns:
        return "I'm VYBE. Tell me the idea you want people to experience.", False
    if len(turns) == 1:
        return ("Interesting. Should this feel more like an investigative documentary, "
                "or a competitive trivia experience?"), False
    if len(turns) == 2:
        return "Got it. And the look: dark and cinematic, neon arcade, or a paper archive?", False
    b = _brief(turns)
    kind = "a competitive guessing game" if b.interaction == "trivia" else "an interactive documentary"
    return f"Great. I'll set the visual direction and build {kind}. Starting now.", True


async def turn(session_id: str | None, message: str) -> VoiceReply:
    message = message.strip()
    session = _sessions.get(session_id or "")
    if session is None:
        session_id = uuid.uuid4().hex[:12]
        session = _sessions[session_id] = {"turns": [], "polyai": None, "live": polyai.live()}
        if session["live"]:
            try:
                session["polyai"], greeting = await polyai.create()
                if not message:
                    return VoiceReply(session_id=session_id, reply=greeting, provider=polyai.provider_name(), mode="live")
            except Exception as e:
                log.warning("PolyAI create failed, using the scripted briefing: %s", e)
                session["live"] = False
    if message:
        session["turns"].append(message)
    if session["live"] and message:
        try:
            reply, ended = await polyai.respond(session["polyai"], message)
            done = ended or len(session["turns"]) >= 3
            return VoiceReply(session_id=session_id, reply=reply, done=done,
                              brief=_brief(session["turns"]) if done else None, provider=polyai.provider_name(), mode="live")
        except Exception as e:
            log.warning("PolyAI respond failed, using the scripted briefing: %s", e)
            session["live"] = False
    reply, done = _scripted(session, message)
    return VoiceReply(session_id=session_id, reply=reply, done=done, brief=_brief(session["turns"]) if done else None,
                      provider="VYBE scripted briefing (PolyAI not configured)", mode="mock")
