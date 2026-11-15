"""Stage 2: combinations of what stage 1 chose on the choose weeks (registered into search.REG; counted)."""
import sys

search = sys.modules.get("search") or sys.modules["__main__"]
reg2, F, LADDERS = search.reg2, search.F, search.LADDERS

BUSY, FAST, SOL20 = F["8+ trades in the last 5 s"], F["85% to 99% in 15 s or less"], F["20+ SOL of buys in the last 60 s"]
reg2("entry 0.995 + 8+ trades 5 s", x=0.995, filt=BUSY)
reg2("entry 0.997 + 8+ trades 5 s", x=0.997, filt=BUSY)
reg2("entry 0.997 + climb <= 15 s", x=0.997, filt=FAST)
reg2("entry 0.995 + climb <= 15 s", x=0.995, filt=FAST)
reg2("entry 0.99 + 8+ trades 5 s + climb <= 15 s", filt=lambda f: BUSY(f) and FAST(f))
reg2("entry 0.997 + 20+ SOL buys 60 s", x=0.997, filt=SOL20)
reg2("entry 0.997 + no curve stop", x=0.997, curve_drop=None)
reg2("entry 0.997 + 1 position", cap=1, x=0.997)
reg2("entry 0.997 + night too", x=0.997, night=True)
reg2("entry 0.997 + 8+ trades 5 s + climb <= 15 s", x=0.997, filt=lambda f: BUSY(f) and FAST(f))
