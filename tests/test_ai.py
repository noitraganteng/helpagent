"""AI client error handling, JSON repair and generation validation."""

from __future__ import annotations

import json
from types import SimpleNamespace

import httpx
import pytest

from app.ai.client import AIConfig, OpenAIClient, parse_json_object
from app.ai.generator import GenerationRequest, QuizGenerator
from app.core.errors import (
    AIAuthError,
    AIInvalidJSONError,
    AINetworkError,
    AIResponseError,
    ValidationError,
)

CONFIG = AIConfig(api_key="sk-test", model="gpt-4o-mini", base_url="https://api.test/v1")


def completion(content: str) -> httpx.Response:
    return httpx.Response(200, json={"choices": [{"message": {"content": content}}]})


def client(handler, **kwargs) -> OpenAIClient:
    return OpenAIClient(
        CONFIG,
        transport=httpx.MockTransport(handler),
        sleep=lambda _: None,
        **kwargs,
    )


# ------------------------------------------------------------------ parsing


def test_parse_json_object_accepts_fences_and_prose():
    assert parse_json_object('```json\n{"a": 1}\n```') == {"a": 1}
    assert parse_json_object('Here you go: {"a": 2} hope it helps') == {"a": 2}
    assert parse_json_object('{"a": 3}') == {"a": 3}


def test_parse_json_object_rejects_garbage():
    with pytest.raises(AIInvalidJSONError):
        parse_json_object("definitely not json")
    with pytest.raises(AIInvalidJSONError):
        parse_json_object("[1, 2, 3]")


# ------------------------------------------------------------------- client


def test_create_json_returns_parsed_object():
    seen = {}

    def handler(request: httpx.Request) -> httpx.Response:
        seen["body"] = request.content.decode()
        seen["auth"] = request.headers.get("authorization")
        return completion('{"title": "T"}')

    with client(handler) as api:
        assert api.create_json("system", "user") == {"title": "T"}
    assert seen["auth"] == "Bearer sk-test"
    assert '"response_format"' in seen["body"]


def test_401_is_not_retried_and_explains_the_fix():
    calls = {"n": 0}

    def handler(_request):
        calls["n"] += 1
        return httpx.Response(401, json={"error": {"message": "invalid api key"}})

    with client(handler) as api, pytest.raises(AIAuthError) as error:
        api.create_json("s", "u")
    assert calls["n"] == 1
    assert "Settings" in str(error.value)


def test_rate_limit_retries_then_succeeds():
    calls = {"n": 0}

    def handler(_request):
        calls["n"] += 1
        if calls["n"] < 3:
            return httpx.Response(429, json={"error": {"message": "slow down"}})
        return completion('{"ok": true}')

    with client(handler) as api:
        assert api.create_json("s", "u") == {"ok": True}
    assert calls["n"] == 3


def test_server_errors_retry_and_then_fail_cleanly():
    calls = {"n": 0}

    def handler(_request):
        calls["n"] += 1
        return httpx.Response(503, text="unavailable")

    with client(handler) as api, pytest.raises(AINetworkError):
        api.create_json("s", "u")
    assert calls["n"] == 3


def test_bad_json_from_provider_is_flagged():
    def handler(_request):
        return completion("I cannot do that.")

    with client(handler) as api, pytest.raises(AIInvalidJSONError):
        api.create_json("s", "u")


def test_missing_key_is_a_config_error():
    from app.core.errors import AIConfigError

    with pytest.raises(AIConfigError):
        OpenAIClient(AIConfig(api_key=""))


def test_empty_key_is_allowed_for_keyless_endpoints():
    seen = {}

    def handler(request):
        seen["auth"] = request.headers.get("authorization")
        return completion('{"ok": true}')

    config = AIConfig(
        api_key="",
        model="llama3.1",
        base_url="http://localhost:11434/v1",
        allow_empty_key=True,
        supports_json_mode=False,
    )
    with OpenAIClient(config, transport=httpx.MockTransport(handler), sleep=lambda _: None) as api:
        assert api.create_json("s", "u") == {"ok": True}
    assert seen["auth"] is None


def test_response_format_is_dropped_when_the_provider_rejects_it():
    bodies: list[dict] = []

    def handler(request):
        body = json.loads(request.content)
        bodies.append(body)
        if "response_format" in body:
            return httpx.Response(
                400, json={"error": {"message": "response_format is not supported"}}
            )
        return completion('{"a": 1}')

    with client(handler) as api:
        assert api.create_json("s", "u") == {"a": 1}
    assert len(bodies) == 2
    assert "response_format" in bodies[0]
    assert "response_format" not in bodies[1]


def test_json_mode_can_be_disabled_per_provider():
    def handler(request):
        assert "response_format" not in json.loads(request.content)
        return completion('{"a": 1}')

    config = AIConfig(
        api_key="sk-test",
        base_url="https://api.test/v1",
        supports_json_mode=False,
    )
    with OpenAIClient(config, transport=httpx.MockTransport(handler), sleep=lambda _: None) as api:
        assert api.create_json("s", "u") == {"a": 1}


def test_list_models_returns_sorted_ids():
    def handler(_request):
        return httpx.Response(
            200, json={"data": [{"id": "zeta"}, {"id": "Alpha"}, {"id": "beta"}]}
        )

    with client(handler) as api:
        assert api.list_models() == ["Alpha", "beta", "zeta"]


def test_connection_handles_endpoints_without_a_model_list():
    def handler(_request):
        return httpx.Response(404, json={"error": {"message": "not found"}})

    with client(handler) as api:
        assert "does not list models" in api.test_connection()


def test_auth_error_names_the_provider():
    config = AIConfig(
        api_key="sk-test",
        base_url="https://api.groq.com/openai/v1",
        provider_name="Groq",
    )

    def handler(_request):
        return httpx.Response(401, json={"error": {"message": "invalid key"}})

    with OpenAIClient(
        config, transport=httpx.MockTransport(handler), sleep=lambda _: None
    ) as api, pytest.raises(AIAuthError) as error:
        api.create_json("s", "u")
    assert "Groq" in str(error.value)


def test_test_connection_lists_models():
    def handler(request):
        assert request.method == "GET"
        return httpx.Response(200, json={"data": [{"id": "a"}, {"id": "b"}]})

    with client(handler) as api:
        assert "2 models" in api.test_connection()


# ---------------------------------------------------------------- generation

PAYLOAD = {
    "title": "Photosynthesis",
    "description": "How plants make food",
    "questions": [
        {
            "type": "mcq",
            "prompt": "Where do light reactions occur?",
            "options": ["Thylakoid", "Stroma", "Cytosol", "Nucleus"],
            "correct_index": 0,
            "explanation": "Photosystems sit in the thylakoid membrane.",
        },
        {
            "type": "true_false",
            "prompt": "The Calvin cycle needs light directly.",
            "correct_answer": False,
            "explanation": "It uses ATP and NADPH from the light reactions.",
        },
    ],
}


class StubClient:
    def __init__(self, responses):
        self.responses = list(responses)
        self.calls = 0
        self.config = SimpleNamespace(model="stub-model")

    def create_json(self, _system, _user):
        response = self.responses[min(self.calls, len(self.responses) - 1)]
        self.calls += 1
        if isinstance(response, Exception):
            raise response
        return response


def request(count=2, types=("mcq", "true_false")) -> GenerationRequest:
    return GenerationRequest(
        topic="Photosynthesis",
        count=count,
        difficulty="medium",
        types=types,
    )


def test_generator_builds_valid_draft_and_reports_model():
    stub = StubClient([PAYLOAD])
    outcome = QuizGenerator(stub).generate(request())
    assert len(outcome.draft.questions) == 2
    assert outcome.draft.title == "Photosynthesis"
    assert outcome.model == "stub-model"
    assert outcome.issues == ()
    assert outcome.draft.questions[1].options[1].is_correct is True


def test_generator_retries_once_on_invalid_json():
    stub = StubClient([AIInvalidJSONError("nope"), PAYLOAD])
    outcome = QuizGenerator(stub).generate(request())
    assert stub.calls == 2
    assert len(outcome.draft.questions) == 2


def test_generator_gives_up_after_two_invalid_replies():
    stub = StubClient([AIInvalidJSONError("nope"), AIInvalidJSONError("nope")])
    with pytest.raises(AIResponseError):
        QuizGenerator(stub).generate(request())


def test_malformed_questions_are_dropped_with_reasons():
    payload = {
        "title": "Mixed",
        "questions": [
            {
                "type": "mcq",
                "prompt": "Good question one?",
                "options": ["A", "B", "C", "D"],
                "correct_index": 1,
            },
            {
                "type": "mcq",
                "prompt": "Two correct flags?",
                "options": [
                    {"text": "A", "is_correct": True},
                    {"text": "B", "is_correct": True},
                    {"text": "C"},
                    {"text": "D"},
                ],
            },
            {
                "type": "mcq",
                "prompt": "Duplicate prompt?",
                "options": ["A", "B", "C", "D"],
                "correct_index": 0,
            },
            {
                "type": "true_false",
                "prompt": "Duplicate prompt?",
                "correct_answer": True,
            },
            {"type": "mcq", "prompt": "", "options": ["A", "B"], "correct_index": 0},
        ],
    }
    outcome = QuizGenerator(StubClient([payload])).generate(request(count=5))
    prompts = [question.prompt for question in outcome.draft.questions]
    assert prompts == ["Good question one?", "Duplicate prompt?"]
    assert any("more than one option" in issue for issue in outcome.issues)
    assert any("duplicate" in issue.lower() for issue in outcome.issues)
    assert any("prompt was empty" in issue for issue in outcome.issues)


def test_one_based_correct_index_is_tolerated():
    payload = {
        "title": "One based",
        "questions": [
            {
                "type": "mcq",
                "prompt": "Pick the third option.",
                "options": ["A", "B", "C"],
                "correct_index": 3,
            }
        ],
    }
    outcome = QuizGenerator(StubClient([payload])).generate(request(count=1, types=("mcq",)))
    question = outcome.draft.questions[0]
    assert question.correct_index() == 2


def test_true_false_text_answer_is_normalised():
    payload = {
        "title": "TF",
        "questions": [
            {"type": "true_false", "prompt": "Water boils at 100C at sea level.", "correct_answer": "true"}
        ],
    }
    outcome = QuizGenerator(StubClient([payload])).generate(
        request(count=1, types=("true_false",))
    )
    question = outcome.draft.questions[0]
    assert [option.text for option in question.options] == ["True", "False"]
    assert question.options[0].is_correct is True


def test_unrequested_type_is_skipped():
    outcome = QuizGenerator(StubClient([PAYLOAD])).generate(
        request(count=2, types=("mcq",))
    )
    assert len(outcome.draft.questions) == 1
    assert all(question.type == "mcq" for question in outcome.draft.questions)
    assert any("not requested" in issue for issue in outcome.issues)


def test_empty_payload_raises():
    with pytest.raises(AIResponseError):
        QuizGenerator(StubClient([{"title": "Empty", "questions": []}])).generate(request())


def test_request_validation():
    with pytest.raises(ValidationError):
        GenerationRequest(topic="  ").normalised()
    with pytest.raises(ValidationError):
        GenerationRequest(topic="Valid topic", types=()).normalised()
    normalised = GenerationRequest(topic="  A   topic  ", count=99).normalised()
    assert normalised.count == 30
    assert normalised.topic == "A topic"
