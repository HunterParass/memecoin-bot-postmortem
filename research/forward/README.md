# Forward (paper) tests: how to run each read

Registered Dec 1, 2026 in commit 5da909e (scripts unchanged since: compare with the hashes at the end). The rules, bars, power and what each result means: [REGISTER.md](REGISTER.md). No money,
no accounts: each read downloads public data for its window only and prints a verdict. A read refuses to run before
its date; interim reads are monitoring only (a pass can be claimed early only at P < 0.001). Run reads with the
repository's Python (from a test's folder in the main checkout: `PY=../../../.venv/bin/python`; numpy, pandas,
httpx, solders) and `-I`. Downloads go to `$FORWARD_SCRATCH` (set it to the session's scratch folder; default a
`forward_scratch` folder in the system's temp folder), never into the repository; delete them after the read.

| Test | Window | Interim reads (run on or after) | Final read (run on or after) | Command (in `research/forward/<test>/`) | Bar (all parts) |
|---|---|---|---|---|---|
| SHORTNEW | Binance spot listings from 2026-12-01; data to Nov 30 of the read's year | `--read 1` 2027-12-10; `--read 2` 2028-12-10; `--read 3` 2029-12-10 | `--read final` **2030-12-10** (listings to 2030-11-30) | `$PY -I read.py --read final` | 30+ shorts; mean minus T-bills > 0, P < 0.05; mean minus random shorts > 0, P < 0.05; < 5% of random paths as good; stop rules |
| STAKEROUTE | 2026-12-01 to 2027-06-01 (26 weeks) | `--read interim` 2027-03-09 | `--read final` **2027-06-08** | `$PY -I read.py --read final` | switched; ends >= 0.003 SOL ahead of JitoSOL on 10 SOL; 90-day leader out-earns JitoSOL in >= 80% of weeks; <= 5% of random picks as good |
| USHOURS | 2026-12-01 to 2027-12-01 | `--read interim` 2027-06-08 | `--read final` **2027-12-08** | `$PY -I read.py --read final` | beats holding the BTC perpetual on return and Sharpe, P < 0.05 each; both random-hours nulls P < 0.05 |
| TREND | from 2026-12-01 (7 years) | `--read 1` ... `--read 6`: Dec 10 of 2027 ... 2032 | `--read final` **2033-12-10** | `$PY -I read.py --read final` | per rule: smaller worst fall than holding, P_dd = max(bootstrap, random timing) < 0.025 |
| CEF | decisions from the Dec 2026 month end; 120 holding months | `--read 1` ... `--read 9`: Jan 20 of 2028 ... 2036 | `--read 10` **2037-01-20** | `$PY -I read.py --read 10` | beats the basket and own NAV, P < 0.05 each; < 5% of random portfolios as good |
| MOMLS | weekly from Monday 2026-12-07 (whole weeks ending by Nov 30) | `--read 1` 2027-12-10 (51 weeks, to 2027-11-29) | `--read final` **2028-12-10** (103 weeks, to 2028-11-27) | `$PY -I read.py --read final` (1-2 hours of downloads) | beats T-bills, P < 0.05 (weekly block bootstrap; uncentred position reported); beats same-turnover random long/short picks, P < 0.05; futility stop at read 1 |

Interim reads only print "no early claim" unless every part passes at P < 0.001 (or a stop rule hits: SHORTNEW
and MOMLS). Before a read, check the register's Amendments table; after it, record the verdict in research/STATUS.md
and tell the owner in one plain sentence (REGISTER.md says what a pass and a fail mean).

## The CEF monthly recorder (the only recurring job)

Rule 3's dead funds vanish from free data within weeks, so the CEF test needs a monthly snapshot saved at the time.

- **When:** once a month, on the 3rd to 5th day after a month ends (Nasdaq and Yahoo have the month by then). Missing a
  month loses the funds that died in it for good. Optional: a mid-month run on the 15th catches a fund that dies
  early in a month (`--mid`, same file).
- **Command** (from the repository root; standard-library Python is enough):

  ```
  cd research/forward/cef && python3 -I record.py $(date -u -d "$(date -u +%Y-%m-01) -1 day" +%Y-%m)
  ```

  (for a given month: `python3 -I record.py 2027-01`; mid-month: `python3 -I record.py 2027-01 --mid` during January).
  It takes about an hour (Nasdaq at 2 s a request, Yahoo for distributions). If it ends with "Yahoo missing for N
  funds", run the same command again later the same day: it resumes and asks Yahoo only for those. It refuses a month
  that has not ended. Safe to re-run: rows already saved are kept, nothing is deleted.
- **What the job commits:** exactly two files, `research/forward/cef/snapshots/YYYY-MM.csv` and
  `research/forward/cef/funds.csv`, with a message like `forward/cef: snapshot YYYY-MM` and the project's two trailer
  lines. Nothing else (no raw downloads, no other folder). Check before committing: the last line printed shows
  `with_price` close to `funds` (about 320); a large drop means Nasdaq failed, so re-run instead of committing.
- The first snapshot (`snapshots/2026-11.csv`, Sep 1 - Nov 30, 2026: the look-back for the first decision) was
  recorded on Dec 1, 2026 as the recorder's validation.

## Validation and self-tests (rerun any time; they read nothing after 2026-11-30)

| Test | Self-test (made-up data) | Validation on a past window (downloads) | Power |
|---|---|---|---|
| SHORTNEW | `selftest.py`, `selftest_engine.py` (shortnew's own) | `read.py --historical 2025-01-01 2025-12-31 --cutoff 2026-10-31 --raw R`, then `validate.py --raw R` | `power.py --excluded-share X` |
| STAKEROUTE | `selftest.py` | `read.py --historical 2024-12-01 2026-11-30 --raw R`, then `validate.py --raw R` | `power.py` |
| USHOURS | `selftest.py` | `validate.py --raw R` | `power.py --raw R` |
| TREND | `selftest.py` | `validate.py --raw R` | `power.py --raw R` |
| CEF | `selftest.py` | `validate.py` (the first snapshot: counts, the panel, the Oct 29, 2026 discounts; no return) | from round8/leads_sens |
| MOMLS | `selftest.py` | `validate.py --raw R` (mlquant's daily momentum baseline on Jan 2021 - Jul 2024, and the registered rule on Jun 2020 - Jul 2024; nothing from Aug 2024 on) | `power.py --raw R` |

Results of each are in its folder (`validation.json`, `power.json`) and summarised in REGISTER.md.

## Files (frozen; SHA-256 at registration)

The `momls/` files were registered later on Dec 1, 2026, in commit 95bd749.

| File | SHA-256 (first 16 hex) |
|---|---|
| `cef/core.py` | `4799bb593013b84b` |
| `cef/frozen.json` | `e8225ff560784a6b` |
| `cef/net.py` | `965193ca4b30ff4f` |
| `cef/prepare.py` | `cf00f8d3b2b1c677` |
| `cef/read.py` | `d0935bb795b26f82` |
| `cef/record.py` | `4bfe1e081193072c` |
| `cef/selftest.py` | `b510c64a7b6fbde1` |
| `cef/universe.csv` | `431c66f2b23a40f0` |
| `cef/universe.py` | `aac6f408c9c4bf84` |
| `cef/validate.py` | `47621169a9056b1b` |
| `fwcommon.py` | `fbd3c1bab2f087a6` (Amendment 1; was `baefaf51d44ecbf3`) |
| `momls/power.py` | `95b4428a495eb5e0` |
| `momls/read.py` | `59df3864cf008dba` |
| `momls/selftest.py` | `c4a446a0922794ec` |
| `momls/validate.py` | `1941396b525a90ac` |
| `shortnew/blinding.json` | `ab8b09149866fdd6` |
| `shortnew/blinding.py` | `70a85528ca08efa4` |
| `shortnew/common.py` | `a122ebbcabf17684` |
| `shortnew/context.py` | `c0b43523a41ea1a5` |
| `shortnew/engine.py` | `33877551278da2ab` |
| `shortnew/exclusions.py` | `52459fab632ea6ad` |
| `shortnew/power.py` | `e083cc2e7e2ca477` |
| `shortnew/prepare.py` | `aa248664cbf5b69e` |
| `shortnew/read.py` | `1f182dc5f6c44595` |
| `shortnew/selftest.py` | `0257248a85becbbc` |
| `shortnew/selftest_engine.py` | `b3db47d18fc88f06` |
| `shortnew/study.py` | `6d69fc247f3d8400` |
| `shortnew/universe.py` | `3b136900647be2cb` |
| `shortnew/validate.py` | `ddbd3d51883c40ca` |
| `stakeroute/build_lst.py` | `16d310c1dfff0c3a` |
| `stakeroute/common.py` | `916e1a348a1bed73` |
| `stakeroute/frozen.json` | `48429a6153d3b54c` |
| `stakeroute/power.py` | `ae23009a22962b91` |
| `stakeroute/read.py` | `8108cf00fa62a882` |
| `stakeroute/selftest.py` | `1f4d99d67670fc8c` |
| `stakeroute/sim.py` | `5c61a3936de1c599` |
| `stakeroute/validate.py` | `68f44372ef5f159c` |
| `trend/common.py` | `66666c868a34e9b5` |
| `trend/power.py` | `5480e525d19efcb7` |
| `trend/read.py` | `58215df9607fe040` (Amendment 1; was `7f58931e946a40d1`) |
| `trend/rules.py` | `90176c3df011a2f6` |
| `trend/selftest.py` | `24e0bc27ae5aa364` |
| `trend/validate.py` | `8c0e01957d39d0f2` |
| `ushours/common.py` | `307f38ce18899935` |
| `ushours/lib.py` | `4cb14072c8647165` |
| `ushours/power.py` | `a2f2ff26441c5d25` |
| `ushours/read.py` | `e6c8f84a492a922f` |
| `ushours/selftest.py` | `1dcfe8f2d5158295` |
| `ushours/validate.py` | `f7a6a9200b7a803a` |
