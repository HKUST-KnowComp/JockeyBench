import json
from pathlib import Path

import pytest

import jockeybench.cli as cli
from conftest import native


def run(capsys, *argv):
    code = cli.main(list(argv))
    return code, json.loads(capsys.readouterr().out)


@pytest.mark.parametrize('system', ['Darwin', 'Linux'])
def test_data_and_model_commands_refuse_hosts_without_the_marker(capsys, tmp_path, monkeypatch, system):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(cli.platform, 'system', lambda: system)
    for argv in (
        ['doctor'],
        ['run', '--run-id', 'x'],
        ['replay-audit', '--run-id', 'x'],
        ['data', 'build', '--raw', 'r', '--docs', 'd', '--database', 'db', '--start', '2024-01-01', '--end', '2024-01-02'],
    ):
        code, out = run(capsys, *argv)
        assert code == 2 and '.experiment-host' in out['reason']


def test_full_execution_refuses_unsupported_systems(capsys, tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    (tmp_path / cli.HOST_MARKER).touch()
    monkeypatch.setattr(cli.platform, 'system', lambda: 'Windows')
    code, out = run(capsys, 'doctor')
    assert code == 2 and 'macOS' in out['reason'] and 'Linux' in out['reason']


@pytest.mark.parametrize('system', ['Darwin', 'Linux'])
def test_designated_supported_host_passes_the_platform_guard(tmp_path, monkeypatch, system):
    monkeypatch.chdir(tmp_path)
    (tmp_path / cli.HOST_MARKER).touch()
    monkeypatch.setattr(cli.platform, 'system', lambda: system)
    cli.require_experiment_host()  # No database access or model call.


def test_run_names_are_validated_before_anything_runs(capsys):
    code, out = run(capsys, 'run', '--run-id', '../escape')
    assert code == 2 and out['reason'] == 'Invalid run name'


def test_layouts_need_no_data(capsys):
    code, out = run(capsys, 'data', 'layouts')
    assert code == 0 and out['SED'] == {'archive_directory': 'Sed', 'specification': 'Sed/sed_doc.txt'}


def test_a_provider_without_its_credential_sends_nothing(capsys, tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    (tmp_path / cli.HOST_MARKER).touch()
    monkeypatch.setattr(cli.platform, 'system', lambda: 'Darwin')
    monkeypatch.delenv('UNIT_KEY', raising=False)
    provider = tmp_path / 'provider.json'
    provider.write_text(json.dumps({'model': 'm', 'base_url': 'https://example.invalid', 'api_key_env': 'UNIT_KEY'}))
    with pytest.raises(cli.Rejected, match='credential is unavailable'):
        cli.make_agent(cli.build_parser().parse_args(['run', '--run-id', 'x', '--provider-config', str(provider)]))


def test_help_and_version_need_no_data(capsys):
    assert cli.main([]) == 0
    text = capsys.readouterr().out
    assert all(command in text for command in ('demo', 'code-as-policy', 'llm-as-policy', 'analyze'))
    assert cli.main(['--version']) == 0 and 'protocol 0.6.1' in capsys.readouterr().out


def test_analysis_refuses_real_data_without_the_marker(capsys, tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    for argv in (['analyze', 'baselines'], ['analyze', 'settle', '--run-id', 'x']):
        code, out = run(capsys, *argv)
        assert code == 2 and '.experiment-host' in out['reason']


def test_synthetic_archive_is_reproducible_and_exempt_from_the_marker(capsys, tmp_path, monkeypatch):
    from jockeybench.demo import prepare
    from jockeybench.synthetic import is_synthetic

    monkeypatch.chdir(tmp_path)
    prepare('demo')
    prepare('again')
    schedules = []
    for folder in ('demo', 'again'):
        assert is_synthetic(f'{folder}/synthetic.sqlite')
        code, out = run(capsys, 'code-as-policy', '--config', f'{folder}/code-as-policy.json', 'doctor')
        assert code == 0 and sum(len(day['races']) for day in out['schedule']) == 24
        schedules.append(out['schedule'])
    assert schedules[0] == schedules[1]
    assert cli.main(['llm-as-policy', '--config', 'demo/llm-as-policy.json', 'doctor']) == 0
    Path('other.sqlite').write_bytes(b'not a database')
    assert not is_synthetic('other.sqlite') and not is_synthetic('missing.sqlite')


@native
@pytest.mark.native
def test_demo_runs_the_pipeline_and_its_run_can_be_settled(capsys, tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    assert cli.main(['demo']) == 0
    text = capsys.readouterr().out
    assert '24 scores replayed, 24/24 programs re-executed identically' in text
    code, out = run(capsys, 'analyze', '--config', 'demo/code-as-policy.json', 'settle', '--run-id', 'simple-logit')
    assert code == 0 and out['runs']['simple-logit']['races'] == 24
    settle = ['analyze', '--config', 'demo/code-as-policy.json', 'settle', '--refund-scratched', '--run-id', 'simple-logit']
    code, refunded = run(capsys, *settle)
    assert code == 0 and refunded['runs']['simple-logit']['capped_kelly'] == out['runs']['simple-logit']['capped_kelly']
