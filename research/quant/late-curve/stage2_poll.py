"""Stage 2 around the 5-s look: combinations of what stage 1 chose on the choose weeks (registered into
search_poll.REG; counted)."""
import sys

sp = sys.modules.get("search_poll") or sys.modules["__main__"]
reg2, F, LADDERS = sp.reg2, sp.F, sp.LADDERS

N80, FAST, N4 = F["80+ trades in the last 60 s"], F["85% to the look in 15 s or less"], F["4+ trades in the last 5 s"]
reg2("entry 0.997 + 80+ trades 60 s", x=0.997, filt=N80)
reg2("entry 0.997 + climb <= 15 s", x=0.997, filt=FAST)
reg2("entry 0.997 + tp 2", x=0.997, tps=((2.0, 1.0),))
reg2("entry 0.995 + tp 2", x=0.995, tps=((2.0, 1.0),))
reg2("tp 2 + 80+ trades 60 s", tps=((2.0, 1.0),), filt=N80)
reg2("entry 0.997 + a look every 10 s", x=0.997, _period=10.0)
reg2("entry 0.997 + 4+ trades 5 s", x=0.997, filt=N4)
reg2("80+ trades 60 s + climb <= 15 s", filt=lambda f: N80(f) and FAST(f))
