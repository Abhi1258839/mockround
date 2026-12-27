"""The interviewer responds to the student: asides aren't graded, lines aren't repeated."""

from __future__ import annotations

from typing import Any

import pytest

from app.ai import fundamentals as fai
from app.ai.conversation import (
    AsideOut,
    asks_example,
    gives_output,
    ignores_student,
    introduces_method,
    may_be_aside,
    reply_to_aside,
)
from app.ai.interviewer import PLAIN_REPLY, Turn, check_approach, solve_reply

PROBLEM = {"title": "T", "statement": "Find it.", "examples": [{"input": "a", "output": "b"}], "constraints": "n >= 1"}


class Scripted:
    def __init__(self, *answers: dict[str, Any]) -> None:
        self.answers = list(answers)
        self.prompts: list[str] = []

    async def json(self, system: str, user: str, schema: type[Any], tier: str, temperature: float = 0.2) -> Any:
        self.prompts.append(user)
        return schema.model_validate(self.answers.pop(0))


@pytest.mark.parametrize(
    "text",
    [
        "can i ask u questions",
        "what r u saying",
        "bro are u just automated or reading my response",
        "can you repeat the question",
        "wdym",
        "I didn't understand the question",
        "is the array sorted?",
    ],
)
def test_possible_asides(text: str) -> None:
    assert may_be_aside(text)


@pytest.mark.parametrize(
    "text",
    [
        "I don't know",
        "An index is a separate structure that maps keys to rows",
        "use binary search to find that decay value and then that index is the timestamp",
        "It avoids repeated work by caching",
    ],
)
def test_plain_answers_cost_no_extra_call(text: str) -> None:
    assert not may_be_aside(text)


def test_lines_that_ignore_the_student() -> None:
    line = "Clarify what you mean by 'that index is the timestamp' and confirm if the array is non-increasing."
    assert ignores_student(line, [line])
    assert ignores_student("What specific edge cases or constraints should I account for before implementing?", [])
    assert not ignores_student("Of course, go ahead. What would you like to know?", [line])
    assert not ignores_student("Should I repeat the question?", [])


def test_interviewer_does_not_bring_up_a_method_first() -> None:
    student = "so the array will be sorted and all we have to do is use binary search"
    assert introduces_method("Can you just scan linearly instead?", student) == "linear scan"
    assert introduces_method("You plan to sort the array first?", student) == "sorting"
    assert introduces_method("What does the binary search cost, given the array is sorted?", student) is None


APPROACH = {"intent": "approach", "say": "draft"}
WORKS = {"idea": "x", "example_result": "b", "verdict": "works"}
FAILS = {"idea": "x", "example_result": 3, "verdict": "fails"}


async def test_a_correct_approach_is_not_argued_with() -> None:
    turns = chat("Walk me through it.", "the array will be sorted so binary search for the value")
    bad = {"intent": "approach", "say": "You're assuming it is sorted, but the problem states readings never increase."}
    good = {"intent": "approach", "say": "Okay, binary search. What time complexity does that give you?"}
    llm = Scripted(APPROACH, WORKS, bad, good)
    assert await solve_reply(llm, PROBLEM, "", "python", turns, 40, 0) == good["say"]
    assert "ask what time complexity" in llm.prompts[2]
    last = await solve_reply(Scripted(APPROACH, WORKS, bad, bad), PROBLEM, "", "python", turns, 40, 0)
    assert "time complexity" in last


async def test_a_wrong_approach_is_never_waved_through() -> None:
    turns = chat("Walk me through it.", "just return the last index, that is O(1)")
    wave = {"intent": "approach", "say": "Okay, go ahead and code that."}
    ask = {"intent": "approach", "say": "Take the first example. Which index would your idea return there?"}
    assert await solve_reply(Scripted(APPROACH, FAILS, wave, ask), PROBLEM, "", "python", turns, 40, 0) == ask["say"]
    last = await solve_reply(Scripted(APPROACH, FAILS, wave, wave), PROBLEM, "", "python", turns, 40, 0)
    assert last.startswith("Let's test that on the first example: a.")


async def test_approach_check_needs_the_example_to_agree() -> None:
    async def verdict(out: dict[str, Any]) -> str:
        return await check_approach(Scripted(out), PROBLEM, ["idea"])

    assert await verdict(WORKS) == "works" and await verdict(FAILS) == "fails"
    assert await verdict({**WORKS, "example_result": "zzz"}) == "unsure"
    assert await verdict({**FAILS, "example_result": "b"}) == "unsure"
    assert await verdict({**FAILS, "example_result": "?"}) == "unsure"


async def test_facts_from_the_problem_are_fine_when_asked() -> None:
    fact = {"intent": "question", "say": "The problem says n is at least 1, so no."}
    asked = chat("Go ahead.", "can the list be empty")
    assert await solve_reply(Scripted(fact), PROBLEM, "", "python", asked, 40, 0) == fact["say"]


def chat(*lines: str) -> list[Turn]:
    return [Turn(speaker="ai" if i % 2 == 0 else "user", text=t) for i, t in enumerate(lines)]


async def test_solve_reply_retries_a_repeat_then_uses_a_plain_reply() -> None:
    turns = chat("What about ties in the array?", "bro are u reading this")
    repeat = {"intent": "meta", "say": "What about ties in the array?"}
    llm = Scripted(repeat, {"intent": "meta", "say": "Yes, I'm an AI and I read every message."})
    assert (await solve_reply(llm, PROBLEM, "", "python", turns, 40, 0)).startswith("Yes, I'm an AI")
    assert "LATEST MESSAGE: bro are u reading this" in llm.prompts[0] and "n >= 1" in llm.prompts[0]
    assert "ignores the latest message" in llm.prompts[1]
    assert await solve_reply(Scripted(repeat, repeat), PROBLEM, "", "python", turns, 40, 0) == PLAIN_REPLY["meta"]


async def test_aside_reply() -> None:
    turns = chat("What is an index?", "what do you mean?")
    ok = Scripted({"kind": "aside", "say": "In a database, what does an index do for you?"})
    assert await reply_to_aside(ok, "What is an index?", turns) == "In a database, what does an index do for you?"
    leaky = {"kind": "aside", "say": "It avoids a full table scan, right?"}
    leak = Scripted(leaky, leaky)
    got = await reply_to_aside(leak, "What is an index?", turns, ["Avoids a full table scan"])
    assert got == "Sure, let me ask it again: What is an index?"
    answer = Scripted({"kind": "answer", "say": None})
    assert await reply_to_aside(answer, "Cost?", chat("Cost?", "is it O(n)?")) is None
    assert await reply_to_aside(None, "Cost?", chat("Cost?", "what?")) is None


async def test_a_question_in_round_two_is_answered_not_graded(
    app_client: Any, new_user: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    client = app_client[0]
    judged: list[str] = []

    class LLM:
        async def json(self, system: str, user: str, schema: type[Any], tier: str, temperature: float = 0.2) -> Any:
            if schema is fai.QuestionsOut:
                return schema(levels=[{"question": f"Question {i + 1}?", "nudge": "Hint."} for i in range(4)])
            if schema is AsideOut:
                return schema(kind="aside", say="Let me put it another way.")
            if schema is fai.NudgeOut:
                return schema(say="What would that help with?")
            assert schema is fai.JudgeOut
            judged.append(user)
            return schema(points=[], score=1)

    monkeypatch.setattr(client._transport.app.state, "llm", LLM(), raising=False)
    _, h = await new_user()
    s = (await client.post("/sessions", headers=h, json={"role": "sde-intern", "rounds": ["fundamentals"]})).json()

    async def talk(action: str, text: str = "") -> Any:
        r = await client.post(f"/sessions/{s['id']}/talk", headers=h, json={"action": action, "text": text})
        assert r.status_code == 200, r.text
        return r.json()["fundamentals"]

    await talk("start")
    f = await talk("answer", "what do u mean")
    assert not judged and f["level"] == 1 and f["current"] == 0
    assert [c["text"] for c in f["chat"][-2:]] == ["what do u mean", "Let me put it another way."]
    await talk("answer", "it stores things in some order")
    assert len(judged) == 1


def test_reading_the_students_answer_to_the_example() -> None:
    assert gives_output("it returns 1", "1") and gives_output("i get [0,3].", "[0, 3]")
    assert not any(gives_output(t, "1") for t in ("thats O(1)", "-1", "11", "1.5"))
    assert asks_example("What do you return for [9,7,4]?", "a = [9, 7, 4], t = 7")
    assert not asks_example("What time complexity is that?", "a = [9, 7, 4], t = 7")
    assert introduces_method("Okay, a linear scan.", "i loop from the start") is None


async def test_answering_the_example_moves_the_chat_on() -> None:
    unsure = {"idea": "x", "example_result": "?", "verdict": "unclear"}
    ask = "What does your idea return on the first example?"
    say = {"intent": "approach", "say": "Okay, b. What time complexity does that give?"}
    llm = Scripted(APPROACH, unsure, say)
    turns = chat("Walk me through it.", "binary search", ask, "it returns b")
    assert await solve_reply(llm, PROBLEM, "", "python", turns, 40, 0) == say["say"]
    assert "ask what time complexity" in llm.prompts[2]
    wrong = Scripted(APPROACH, unsure, {"intent": "approach", "say": "Does that match the output shown?"})
    await solve_reply(wrong, PROBLEM, "", "python", chat("Hi.", "scan", ask, "it returns c"), 40, 0)
    assert "compare what they got" in wrong.prompts[2]


async def test_it_does_not_nag_about_the_example() -> None:
    ask, again = "What does it return on the example?", "Which output does the example give you, step by step?"
    code_it = {"intent": "approach", "say": "Alright, go ahead and code it, then try the example."}
    llm = Scripted(APPROACH, FAILS, code_it)
    turns = chat("Hi.", "last index", ask, "c", again, "still c")
    assert await solve_reply(llm, PROBLEM, "", "python", turns, 40, 0) == code_it["say"]


async def test_the_opening_explanation_is_always_checked() -> None:
    misread = {"intent": "confused", "say": "Sorry, I meant the readings never increase."}
    ask = {"intent": "approach", "say": "You're assuming the last one is it. What does the example return then?"}
    llm = Scripted(misread, FAILS, ask)
    turns = chat("Walk me through it.", "the readings go up so i just return the last index")
    assert await solve_reply(llm, PROBLEM, "", "python", turns, 40, 0) == ask["say"]
