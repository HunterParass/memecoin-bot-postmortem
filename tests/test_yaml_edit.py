"""`memebot set` and the YAML editor behind it."""

import argparse

import yaml

from memebot.utils.yaml_edit import set_value

TEXT = """# memebot settings
execution:
  router: auto                    # auto = PumpPortal for curve tokens
  priority_fee_sol: 0.0005        # bonding-curve trades

strategies:
  boost:
    enabled: true
    priority_fee_sol: 0.0002      # buys aren't a race
  swing:
    enabled: false
"""


def test_set_value_changes_nested_keys_and_keeps_comments():
    text, old = set_value(TEXT, "strategies.boost.priority_fee_sol", 0.0001)
    assert old == "0.0002" and "    priority_fee_sol: 0.0001      # buys aren't a race" in text
    text, old = set_value(text, "execution.router", "build")
    assert old == "auto" and "  router: build" in text and "# auto = PumpPortal" in text
    d = yaml.safe_load(text)
    assert d["strategies"]["boost"]["priority_fee_sol"] == 0.0001 and d["strategies"]["swing"]["enabled"] is False
    assert d["execution"]["priority_fee_sol"] == 0.0005


def test_set_value_adds_missing_keys_and_sections():
    text, old = set_value(TEXT, "strategies.boost.buy_check_s", 15.0)
    assert old is None and yaml.safe_load(text)["strategies"]["boost"]["buy_check_s"] == 15.0
    text, _ = set_value(text, "exits.boost.boost_sell_after_s", 300)
    text, _ = set_value(text, "execution.priority_fee_min_sol", 0.00005)
    d = yaml.safe_load(text)
    assert d["exits"]["boost"]["boost_sell_after_s"] == 300 and d["execution"]["priority_fee_min_sol"] == 0.00005


def test_memebot_set_writes_valid_changes_and_refuses_bad_ones(tmp_path, capsys):
    from memebot.cli import cmd_set

    cfg = tmp_path / "config.yaml"
    cfg.write_text(TEXT, encoding="utf-8")
    assert cmd_set(argparse.Namespace(config=str(cfg), pairs=["execution.router=build",
                                                               "strategies.boost.priority_fee_sol=0.0001"])) == 0
    d = yaml.safe_load(cfg.read_text())
    assert d["execution"]["router"] == "build" and d["strategies"]["boost"]["priority_fee_sol"] == 0.0001
    assert "execution.router: auto -> build" in capsys.readouterr().out
    assert cmd_set(argparse.Namespace(config=str(cfg), pairs=["execution.router=teleport"])) == 1
    assert yaml.safe_load(cfg.read_text())["execution"]["router"] == "build"     # untouched


def test_memebot_set_refuses_a_setting_the_bot_would_silently_ignore(tmp_path, capsys):
    """Oct 8: `memebot set exits.boost.boost_sell_on_agent_buy=true` saved and changed nothing (unknown keys load
    fine and are ignored; BOOST's exits are exit_overrides.boost). Now it is refused and the right path named."""
    from memebot.cli import cmd_set
    from memebot.config import setting_problem, stale_settings

    assert setting_problem("exit_overrides.boost.boost_sell_on_agent_buy") is None
    assert setting_problem("strategies.boost.sell_slippage_bps") is None
    assert setting_problem("strategies.boost.shadow_variants.anything.stop_pct") is None   # a dict: any key
    assert "exit_overrides.boost.boost_hybrid_at_s" in setting_problem("exits.boost.boost_hybrid_at_s")
    assert "not a setting" in setting_problem("exit_overrides.boost.no_such_exit")
    assert "single value" in setting_problem("execution.router.fast")
    cfg = tmp_path / "config.yaml"
    cfg.write_text(TEXT, encoding="utf-8")
    assert cmd_set(argparse.Namespace(config=str(cfg), pairs=["exits.boost.boost_sell_on_agent_buy=true"])) == 1
    assert "exit_overrides.boost.boost_sell_on_agent_buy" in capsys.readouterr().out
    assert cfg.read_text() == TEXT                                                          # untouched
    assert cmd_set(argparse.Namespace(config=str(cfg), pairs=["exit_overrides.boost.boost_sell_on_agent_buy=true"])) == 0
    from memebot.config import load_config
    assert load_config(str(cfg)).exits_for("boost").boost_sell_on_agent_buy is True
    # a section written the old way is flagged at start-up
    assert any("exits.boost section" in m for m in stale_settings({"exits": {"boost": {"boost_hybrid_at_s": 30}}}))


def test_memebot_set_catches_a_fraction_given_as_a_percent(tmp_path, capsys):
    """Smoke test, Oct 8: buy_frac=85 was accepted (BOOST would never buy), max_drawdown_pct=0.25 silently meant 0.25%."""
    from memebot.cli import cmd_set

    cfg = tmp_path / "config.yaml"
    cfg.write_text(TEXT, encoding="utf-8")
    assert cmd_set(argparse.Namespace(config=str(cfg), pairs=["strategies.boost.buy_frac=85"])) == 1
    assert "is a fraction" in capsys.readouterr().out and cfg.read_text() == TEXT
    assert cmd_set(argparse.Namespace(config=str(cfg), pairs=["strategies.boost.buy_frac=0.85"])) == 0
    assert cmd_set(argparse.Namespace(config=str(cfg), pairs=["risk.max_drawdown_pct=0.25"])) == 0
    assert "means 0.25%, not 25%" in capsys.readouterr().out
