"""``prompts/`` holds the text the paper's agents read; the shipped code must still render it."""

import json
from pathlib import Path
from types import SimpleNamespace

import pytest

import jockeybench.protocol.specification as specification
from jockeybench.agents import compatible
from jockeybench.config import Config
from jockeybench.protocol.tools import tool_specs
from jockeybench.research.aligned.model import FINALIZATION_INSTRUCTION
from jockeybench.research.finegrained_v3 import policy_builder, warmup
from jockeybench.research.finegrained_v3.policy_contract import CONTRACT
from jockeybench.research.policy_amortized.predictor import PROMPT
from test_specification import ENVIRONMENT, revert

PROMPTS = Path(__file__).parents[1] / 'prompts'


def test_code_as_policy_prompt_is_the_0_6_0_contract(monkeypatch):
    monkeypatch.setattr(specification, 'environment', lambda service: ENVIRONMENT)
    message = revert(specification.system_message(SimpleNamespace(config=Config(), state={})))
    recorded = (PROMPTS / 'code-as-policy' / 'system.txt').read_text()
    lines = [(a, b) for a, b in zip(message.strip().splitlines(), recorded.strip().splitlines(), strict=True) if a != b]
    assert all('"python_version"' in a and '"python_version"' in b for a, b in lines) and len(lines) <= 1  # the host description
    assert json.loads((PROMPTS / 'code-as-policy' / 'tools.json').read_text()) == revert(tool_specs(Config().limits.page_size))
    tasks = json.loads((PROMPTS / 'code-as-policy' / 'tasks.json').read_text())
    assert tasks == {'initial': compatible.WARMUP_TASK, 'revision': compatible.REFLECT_TASK, 'repair': revert(compatible.REPAIR_TASK)}


@pytest.mark.parametrize(
    'name,text',
    [
        ('system.txt', PROMPT),
        ('repair-system.txt', PROMPT + FINALIZATION_INSTRUCTION),
        ('warmup-system.txt', warmup.PROMPT + CONTRACT),
    ],
)
def test_llm_as_policy_prompts_are_unchanged(name, text):
    assert (PROMPTS / 'llm-as-policy' / name).read_text() == text


def test_llm_as_policy_updater_prompt_is_unchanged():
    recorded = (PROMPTS / 'llm-as-policy' / 'updater-system.txt').read_text()
    head, tail = recorded.split(CONTRACT)
    source = Path(policy_builder.__file__).read_text()
    assert f"'{head}'" in source and tail.replace('\n', '\\n') in source
