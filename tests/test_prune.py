from agentdu.cli import main
from agentdu.prune import execute_prune, plan_for_home


def plan(home, **kw):
    return plan_for_home(home, platform="linux", home_overridden=True, **kw)


def test_dry_run_plan_age_rule(fake_home):
    p = plan(fake_home, days=30)
    names = {i.path.name for i in p.items}
    # old safe files only: 60d transcript, 60d cache, 90d codex transcript
    assert names == {"session.jsonl", "cache.bin", "rollout.jsonl"}
    assert p.total_bytes == 1000 + 200 + 2000
    # plan alone deletes nothing
    assert all(i.path.exists() for i in p.items)


def test_never_and_worktrees_and_models_excluded(fake_home):
    p = plan(fake_home, days=0, include_review=True)
    names = {i.path.name for i in p.items}
    assert "auth.json" not in names       # never-delete credential
    assert "settings.json" not in names   # config
    assert "main.py" not in names         # worktree — never pruned
    assert "model.bin" not in names       # model file — never pruned
    assert "recent.jsonl" in names        # days=0 includes young safe files
    assert "edit1.txt" in names           # file-history via include_review


def test_review_excluded_by_default(fake_home):
    p = plan(fake_home, days=0)
    assert "edit1.txt" not in {i.path.name for i in p.items}


def test_execute_deletes_only_planned(fake_home):
    p = plan(fake_home, days=30)
    result = execute_prune(p)
    assert result.deleted == 3 and result.deleted_bytes == 3200
    assert result.failed == []
    assert not (fake_home / ".claude/projects/p1/session.jsonl").exists()
    assert (fake_home / ".claude/projects/p1/recent.jsonl").exists()
    assert (fake_home / ".codex/auth.json").exists()
    assert (fake_home / ".codex/worktrees/wt1/main.py").exists()


def test_execute_missing_file_is_graceful(fake_home):
    p = plan(fake_home, days=30)
    p.items[0].path.unlink()  # vanish before execute
    result = execute_prune(p)
    assert result.deleted == 2
    assert len(result.failed) == 1


def test_cli_prune_dry_run_by_default(fake_home, capsys):
    rc = main(["prune", "--home", str(fake_home), "--platform", "linux"])
    out = capsys.readouterr().out
    assert rc == 0 and "dry-run" in out.lower()
    assert (fake_home / ".codex/sessions/2026/rollout.jsonl").exists()


def test_cli_prune_apply_requires_typed_delete(fake_home, capsys, monkeypatch):
    monkeypatch.setattr("builtins.input", lambda prompt="": "nope")
    rc = main(["prune", "--home", str(fake_home), "--platform", "linux", "--apply"])
    assert rc == 1
    assert (fake_home / ".codex/sessions/2026/rollout.jsonl").exists()

    monkeypatch.setattr("builtins.input", lambda prompt="": "DELETE")
    rc = main(["prune", "--home", str(fake_home), "--platform", "linux", "--apply"])
    assert rc == 0
    assert not (fake_home / ".codex/sessions/2026/rollout.jsonl").exists()
    assert (fake_home / ".codex/auth.json").exists()


def test_cli_prune_nothing_to_do(tmp_path, capsys):
    rc = main(["prune", "--home", str(tmp_path), "--platform", "linux"])
    assert rc == 0
    assert "Nothing to prune" in capsys.readouterr().out
