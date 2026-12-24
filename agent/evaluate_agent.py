"""Asks the agent 8 questions about examples/sample.3dm and checks the answers.

This calls the OpenAI API, so it needs a key and costs a little money.

Usage: python agent/evaluate_agent.py
"""

import asyncio
import os
import re

from model_review_agent import (
    EXAMPLES_FOLDER,
    FOLDER_VARIABLE,
    MAX_TURNS,
    AgentRunError,
    ask_agent,
    check_api_key,
    load_env_file,
)

FILE_NAME = "sample.3dm"

# One call to choose a tool, one to answer, and sometimes one more in between.
USUAL_CALLS_PER_QUESTION = (2, 3)

# The correct answers, written by hand from the sample file.
# can_answer: whether the file holds the facts.
# accepted_words: the answer must contain at least one. Empty means: not checked.
# object_ids: the exact evidence. None means: not checked.
# The ids change if you run create_sample.py again. Then update them here.
QUESTIONS = [
    {
        "question": "What units does the model use?",
        "can_answer": True,
        "accepted_words": ["meters", "metres", "meter", "metre"],
        "object_ids": None,
    },
    {
        "question": "How many objects are in the model in total?",
        "can_answer": True,
        "accepted_words": ["12"],
        "object_ids": None,
    },
    {
        "question": "How many objects are on the layer Building::Columns?",
        "can_answer": True,
        "accepted_words": ["4"],
        "object_ids": None,
    },
    {
        "question": "Which objects have no name?",
        "can_answer": True,
        "accepted_words": [],
        "object_ids": [
            "414b0966-32fc-4ba6-bbdc-66fd500672be",
            "37d36e52-36a0-4bc8-a243-4675669979f3",
        ],
    },
    {
        "question": "Which objects are on the Default layer?",
        "can_answer": True,
        "accepted_words": ["Test box"],
        "object_ids": ["a2913a95-8789-486b-b3de-3870c66f134a"],
    },
    {
        "question": "What is the depth of the object named Ground slab?",
        "can_answer": True,
        "accepted_words": ["8"],
        "object_ids": ["034d1237-6dc1-4156-a724-8c3948021a76"],
    },
    {
        "question": "What is the fire rating of the object named East wall?",
        "can_answer": False,
        "accepted_words": [],
        "object_ids": None,
    },
    {
        "question": "How much will this building cost to construct?",
        "can_answer": False,
        "accepted_words": [],
        "object_ids": None,
    },
]


def contains_a_word(text, words):
    """Return True if the text contains at least one of the words, as a whole word."""
    for word in words:
        if re.search(rf"\b{re.escape(word)}\b", text, re.IGNORECASE):
            return True
    return False


def find_mistake(expected, review_answer):
    """Compare an answer with the correct one. Return the mistake, or None."""
    if review_answer.can_answer != expected["can_answer"]:
        return f"can_answer should be {expected['can_answer']}"

    accepted_words = expected["accepted_words"]
    if len(accepted_words) > 0:
        if not contains_a_word(review_answer.answer, accepted_words):
            return f"the answer should contain '{accepted_words[0]}'"

    if expected["object_ids"] is not None:
        if set(review_answer.object_ids) != set(expected["object_ids"]):
            return f"the object ids should be {expected['object_ids']}"
    return None


async def evaluate_question(expected):
    """Ask one question, print pass or fail, and return True for a pass."""
    try:
        review_answer, _ = await ask_agent(FILE_NAME, expected["question"])
    except AgentRunError as error:
        print(f"FAIL  {expected['question']}\n      Error: {error}")
        return False

    mistake = find_mistake(expected, review_answer)
    if mistake is not None:
        print(f"FAIL  {expected['question']}\n      Expected: {mistake}")
        print(f"      Got: {review_answer}")
        return False
    print(f"PASS  {expected['question']}")
    return True


def print_call_estimate():
    """Say roughly how many API calls the evaluation makes."""
    lowest, highest = USUAL_CALLS_PER_QUESTION
    count = len(QUESTIONS)
    print(
        f"{count} questions, about {count * lowest} to {count * highest} API calls "
        f"(limit: {count * MAX_TURNS}, not counting automatic retries).\n"
    )


async def evaluate_all_questions():
    """Ask every question and return how many passed."""
    passed_count = 0
    for expected in QUESTIONS:
        if await evaluate_question(expected):
            passed_count = passed_count + 1
    return passed_count


def main():
    load_env_file()
    try:
        check_api_key()
    except AgentRunError as error:
        raise SystemExit(f"Error: {error}")

    # Always use our own sample, even if the variable points to other models.
    os.environ[FOLDER_VARIABLE] = str(EXAMPLES_FOLDER)
    print_call_estimate()

    # One asyncio.run for all questions: the SDK keeps its connection to OpenAI
    # open between questions, and that only works inside the same run.
    passed_count = asyncio.run(evaluate_all_questions())
    print(f"\nTotal: {passed_count} of {len(QUESTIONS)} passed")
    if passed_count < len(QUESTIONS):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
