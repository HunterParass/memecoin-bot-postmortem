# Wiring the read into Telegram /research (later, not in this study)

memebot/ and tests/ were off limits here. When the read is due (after Jan 30 2027 and test 3's verdict), one line in
`memebot/notify/telegram_bot.py`'s `RESEARCH` table adds `/research flowtest`:

```python
    "flowtest": [["research/quant/round9/flowtest/read_test.py", "--config", "{config}"]],
```

- It runs with the bot's own Python and config, like `/research busy`. Its output is ~9 lines, one message. Each
  candidate line and the verdict line carry "->" (a refusal "NOT READ"), so a cut output would still send them first
  (`VERDICT_LINE`). A refusal exits with code 1 and shows as "(stopped: exit code 1)", as the other tests do.
- Optional, for `/today`'s reminders: `memebot/today.py`, `RECORDS["flowtest"] = ("flowtest_verdict.json", "FLOW")`
  and `COMMANDS["flowtest"] = "/research flowtest"`.
- A test in tests/ should check the line exists and that the script refuses before 2027-01-30 (selftest.py's
  `test_read` shows how, on a fake journal).
- The read still needs `research/quant/round9/flowtest/REGISTERED` (the owner's yes) before it reads anything.
