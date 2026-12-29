"""Which model is asked, and what happens when it does not answer."""

import pytest

from conftest import PLAN
from src.llm.router import ModelError
from src.schemas import Plan


async def test_planning_uses_the_fast_model_and_code_the_strong_one(model):
    fake = model(EXECUTE=[PLAN])
    router = fake.router()
    await router.ask("PLAN", "x", Plan)
    await router.ask("EXECUTE", "x", Plan)
    assert [body["model"] for _, body in fake.requests] == ["deepseek-flash", "deepseek-v4-pro"]


@pytest.mark.parametrize("profile, wanted", [("fast", "deepseek-flash"), ("quality", "deepseek-v4-pro")])
async def test_a_profile_uses_one_model_for_everything(model, profile, wanted):
    fake = model(EXECUTE=[PLAN])
    router = fake.router(profile)
    for step in ("PLAN", "EXECUTE"):
        await router.ask(step, "x", Plan)
    assert {body["model"] for _, body in fake.requests} == {wanted}


async def test_the_other_provider_is_asked_when_the_first_fails(model):
    fake = model(PLAN=[500, PLAN])
    plan = await fake.router(kimi_api_key="test").ask("PLAN", "x", Plan)
    assert plan.title == "Add subtract"
    assert [body["url"].split("/")[2] for _, body in fake.requests] == ["api.deepseek.com", "api.moonshot.ai"]


async def test_one_key_of_either_kind_is_enough(model):
    fake = model()
    await fake.router(deepseek_api_key="", kimi_api_key="test").ask("PLAN", "x", Plan)
    assert fake.requests[0][1]["model"] == "kimi-k3.2-flash"


async def test_without_a_key_it_says_what_to_do(model):
    with pytest.raises(ModelError, match="DEEPSEEK_API_KEY or KIMI_API_KEY"):
        await model().router(deepseek_api_key="").ask("PLAN", "x", Plan)


async def test_a_malformed_answer_is_asked_for_again(model):
    fake = model(PLAN=["Sure! Here is the plan.", "```json\n" + Plan(**PLAN).model_dump_json() + "\n```"])
    assert (await fake.router().ask("PLAN", "x", Plan)).title == "Add subtract"
    assert "not valid" in fake.requests[1][1]["messages"][-1]["content"]


async def test_the_key_is_not_in_the_error(model):
    with pytest.raises(ModelError) as error:
        await model(PLAN=[401]).router(deepseek_api_key="sk-secret").ask("PLAN", "x", Plan)
    assert "sk-secret" not in str(error.value) and "401" in str(error.value)
