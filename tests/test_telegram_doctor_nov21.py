"""Nov 21, the owner: "every time you tell me to do a remote telegram command and then a PC only command an angel
cries". /doctor runs `memebot doctor` on the PC, as /research runs a test, and sends its output to the phone: one
fixed command line, nothing from the message reaches it, one run at a time, secrets masked, long output split."""

import asyncio

from .test_engine import make_engine
from .test_telegram_security import FakeTelegram


async def test_doctor_runs_memebot_doctor_and_sends_its_output(monkeypatch, tmp_path):
    import memebot.notify.telegram_bot as tb

    monkeypatch.setenv("HELIUS_API_KEY", "abcd1234-secret-value-xyz")
    ran = []

    def fake_run(argv, timeout_s=tb.RESEARCH_TIMEOUT_S):
        ran.append(argv)
        return 0, ("Settings\nOK   mode: paper\nFIX  something to fix\n"
                   "rpc https://mainnet.helius-rpc.com/?api-key=abcd1234-secret-value-xyz\n" + "x" * 5000)
    monkeypatch.setattr(tb, "run_research", fake_run)
    eng, _, _ = make_engine()
    eng.cfg.storage.log_dir = str(tmp_path)
    fake = FakeTelegram([])
    tg = fake.commander(eng)
    assert "Running memebot doctor" in await tg.handle("/doctor rm -rf /")
    assert "already running" in await tg.handle("/doctor")
    await asyncio.gather(*list(eng._bg_tasks))
    cfg = str((tb.Path("config.yaml")).resolve())
    assert ran == [[tb.sys.executable, "-m", "memebot", "--config", cfg, "doctor"]]
    assert fake.sent[0].startswith("/doctor\nSettings\nOK   mode: paper\nFIX  something to fix")
    assert all("abcd1234-secret-value-xyz" not in m for m in fake.sent)
    assert len(fake.sent) >= 2 and all(len(m) <= 4000 for m in fake.sent)
    assert list((tmp_path / "research").glob("doctor_*.txt"))       # the whole output is kept on the PC too
    assert "/doctor" in tb.HELP
    # /research still names its tests, and doctor isn't one of them
    assert "doctor" not in tb.RESEARCH and "/research" in (await tg.handle("/research doctor"))
