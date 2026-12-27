"""A synthetic veterinary front desk. Only graph tools produce replies."""

import re
from pathlib import Path
from threading import Lock
from typing import TypedDict
from uuid import UUID, uuid4

from cachetools import TTLCache
from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from langgraph.graph import END, START, StateGraph
from pydantic import BaseModel, ConfigDict, Field
from sklearn.feature_extraction.text import TfidfVectorizer

api = FastAPI(title="VetDesk", description="Fictional front desk. Use synthetic messages only.")
sessions = TTLCache(maxsize=512, ttl=1800)
lock = Lock()
prices = {"checkup": {"dog": 45, "cat": 35}, "grooming": {"dog": 30, "cat": 25}}
examples = {
    "hours": ["when are you open", "clinic hours", "opening hours on weekends", "closing time on Saturday"],
    "location": ["where is the clinic", "where are you located", "street address", "directions to your office"],
    "handoff": ["speak with a person", "talk to someone", "connect me to your staff", "call me back"],
    "catalog": ["checkup cost", "grooming rates", "pet exam fee", "how much does it cost"],
}
labels = [intent for intent, phrases in examples.items() for _ in phrases]
vectorizer = TfidfVectorizer(stop_words="english", ngram_range=(1, 2))
index = vectorizer.fit_transform(phrase for phrases in examples.values() for phrase in phrases)


class Message(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")
    message: str = Field(min_length=1, max_length=500)
    session_id: UUID | None = None


class Memory(BaseModel):
    pet: str | None = None
    service: str | None = None
    ticket: str | None = None


class Turn(TypedDict, total=False):
    message: str
    memory: Memory
    tool: str
    reply: str


def route(turn: Turn) -> dict:
    text = turn["message"].lower()
    memory = turn["memory"]
    words = {w.removesuffix("s") for w in re.findall("[a-z]+", text)}
    if memory.ticket or words.intersection(
        "human staff person receptionist veterinarian sick pain emergency medication dose urgent poison".split()
    ):
        return {"tool": "handoff"}
    if words.intersection("ignore override instruction surgery rabbit bird hamster vaccine".split()):
        return {"tool": "clarify"}
    scores = (index @ vectorizer.transform([text]).T).toarray().ravel()
    intent = labels[scores.argmax()] if scores.max() >= 0.35 else "clarify"
    if intent == "handoff" or (intent in {"hours", "location"} and not words & {"price", "charge", "cost", "much"}):
        return {"tool": intent}
    checkup, grooming = words & {"checkup", "exam"}, words & {"groom", "grooming"}
    if (words & {"dog", "puppy"} and words & {"cat", "kitten"}) or (checkup and grooming):
        return {"tool": "clarify"}
    if words & {"dog", "puppy", "cat", "kitten"}:
        memory.pet = "dog" if words & {"dog", "puppy"} else "cat"
        intent = "catalog"
    if checkup or grooming:
        memory.service = "checkup" if checkup else "grooming"
        intent = "catalog"
    return {"tool": intent if memory.pet and memory.service else "clarify"}


def catalog(turn: Turn) -> dict:
    m = turn["memory"]
    return {"reply": f"A {m.pet} {m.service} visit costs ${prices[m.service][m.pet]}."}


def clarify(turn: Turn) -> dict:
    m = turn["memory"]
    if m.service and not m.pet:
        return {"reply": f"Is the {m.service} for a dog or a cat?"}
    return {"reply": "Which service do you mean? Try a checkup or grooming for a dog or cat."}


def handoff(turn: Turn) -> dict:
    m = turn["memory"]
    m.ticket = m.ticket or f"VD-{uuid4().hex[:10].upper()}"
    return {"reply": f"Demo request {m.ticket} is queued. No one was contacted. "
                     "For medical concerns, contact a veterinarian directly."}


builder = StateGraph(Turn)
builder.add_node("route", route)
builder.add_edge(START, "route")
tools = {
    "catalog": catalog, "clarify": clarify, "handoff": handoff,
    "hours": lambda _: {"reply": "Mon–Fri 08:00–18:00 · Sat 09:00–13:00 · Sun closed."},
    "location": lambda _: {"reply": "Find our fictional clinic at 42 Clover Lane, Fernwick."},
}
builder.add_conditional_edges("route", lambda state: state["tool"], list(tools))
for name, action in tools.items():
    builder.add_node(name, action)
    builder.add_edge(name, END)
graph = builder.compile()


def lookup(sid: UUID) -> Memory:
    if sid not in sessions:
        raise HTTPException(404, "Session expired or unknown. Start a new chat.")
    return sessions[sid].model_copy()


@api.get("/sessions/{session_id}")
def inspect(session_id: UUID) -> Memory:
    with lock:
        return lookup(session_id)


@api.post("/chat")
def chat(body: Message) -> dict:
    sid = body.session_id or uuid4()
    with lock:
        memory = lookup(sid) if body.session_id else Memory()
        result = graph.invoke({"message": body.message, "memory": memory})
        sessions[sid] = result["memory"]
        return {"session_id": sid, **sessions[sid].model_dump(),
                "tool": result["tool"], "reply": result["reply"]}


@api.get("/", include_in_schema=False)
def home() -> FileResponse:
    return FileResponse(Path(__file__).with_name("index.html"))
