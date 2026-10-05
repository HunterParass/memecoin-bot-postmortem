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
