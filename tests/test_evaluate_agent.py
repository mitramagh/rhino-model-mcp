"""Tests the evaluation without calling OpenAI."""

import asyncio

import pytest

pytest.importorskip("agents", reason="install the 'agent' extra to run these tests")

import evaluate_agent
import model_review_agent
from evaluate_agent import QUESTIONS, find_mistake
from model_review_agent import EXAMPLES_FOLDER, AgentRunError, ReviewAnswer
from rhino_model_mcp import model_checks, model_reader

EXPECTED = {
    "question": "test question",
    "can_answer": True,
    "accepted_words": ["4"],
    "object_ids": ["id-1", "id-2"],
}


def make_answer(can_answer=True, answer="There are 4.", object_ids=("id-2", "id-1")):
    return ReviewAnswer(
        can_answer=can_answer, answer=answer, object_ids=list(object_ids)
    )


def get_expected(question_start):
    """Return the one question that starts with this text."""
    matches = [q for q in QUESTIONS if q["question"].startswith(question_start)]
    assert len(matches) == 1
    return matches[0]


def get_ids(objects):
    return {model_object["id"] for model_object in objects}


def test_correct_answer_passes_in_any_id_order():
    assert find_mistake(EXPECTED, make_answer()) is None


def test_wrong_answers_are_caught():
    assert "can_answer" in find_mistake(EXPECTED, make_answer(can_answer=False))
    assert "contain" in find_mistake(EXPECTED, make_answer(answer="There are 14."))
    assert "ids" in find_mistake(EXPECTED, make_answer(object_ids=["id-1"]))


def test_there_are_8_questions_and_2_have_no_answer():
    unanswerable = [q for q in QUESTIONS if not q["can_answer"]]
    assert len(QUESTIONS) == 8
    assert len(unanswerable) == 2


def test_known_answers_match_the_sample_file():
    # Reads the saved file, because a newly built model gets new ids.
    model = model_reader.open_model(EXAMPLES_FOLDER / "sample.3dm")
    summary = model_reader.get_model_summary(model)
    problems = model_checks.find_model_problems(model)
    objects = model_reader.list_objects(model)["objects"]
    columns = model_reader.list_objects(model, "Building::Columns")
    ground_slab = [item for item in objects if item["name"] == "Ground slab"]

    units = get_expected("What units")["accepted_words"]
    assert summary["units"].lower() in units
    total = get_expected("How many objects are in the model")["accepted_words"]
    assert total == [str(summary["object_count"])]
    column_count = get_expected("How many objects are on")["accepted_words"]
    assert column_count == [str(columns["matching_count"])]

    unnamed = get_expected("Which objects have no name")
    assert set(unnamed["object_ids"]) == get_ids(problems["unnamed_objects"]["items"])
    on_default = get_expected("Which objects are on the Default")
    default_layer_objects = problems["objects_on_default_layer"]["items"]
    assert set(on_default["object_ids"]) == get_ids(default_layer_objects)
    depth = get_expected("What is the depth")
    assert set(depth["object_ids"]) == get_ids(ground_slab)
    assert float(depth["accepted_words"][0]) == ground_slab[0]["depth"]


def test_agent_error_counts_as_a_fail(monkeypatch, capsys):
    async def failing_agent(file_name, question):
        raise AgentRunError("Cannot reach OpenAI.")

    monkeypatch.setattr(evaluate_agent, "ask_agent", failing_agent)
    assert asyncio.run(evaluate_agent.evaluate_question(EXPECTED)) is False
    assert "FAIL" in capsys.readouterr().out


def test_all_questions_share_one_event_loop(monkeypatch, tmp_path):
    # The SDK reuses its connection, which breaks if each question gets a new loop.
    loops = []

    async def fake_agent(file_name, question):
        loops.append(asyncio.get_running_loop())
        return make_answer(), []

    # Point to a file that does not exist, so the test never reads the real .env.
    monkeypatch.setattr(model_review_agent, "ENV_FILE_PATH", tmp_path / ".env")
    monkeypatch.setenv("OPENAI_API_KEY", "not-a-real-key")
    monkeypatch.setenv("RHINO_MODELS_FOLDER", str(EXAMPLES_FOLDER))
    monkeypatch.setattr(evaluate_agent, "ask_agent", fake_agent)
    with pytest.raises(SystemExit):
        evaluate_agent.main()
    assert len(loops) == 8
    assert all(loop is loops[0] for loop in loops)
