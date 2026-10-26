# Canadian tax for the bot: the likely treatment, the records, and what to give an accountant (Oct 26, 2026)

**This is research, not tax advice.** It reads the Income Tax Act, the CRA's own pages and a few court decisions so
you can have a short, well-prepared conversation with a Canadian accountant. Nothing here replaces that
conversation. The questions only an accountant can settle are listed in section 5.

Each claim is marked **VERIFIED** (read in the source: the statute text itself, or the CRA page's own wording) or
**REPORTED** (from a secondary source, or a source I could only see summarized). Section 6 says how the sources were
read.

---

## 1. Plain-English conclusions

**The most likely treatment is business income, not capital gains.** The CRA decides from the facts, and its own
list of signs of a business reads like a description of this bot: many transactions, very short holding periods,
knowledge of the market, time spent on it (VERIFIED, CRA "Reporting income from crypto-asset transactions",
2025-12-02). A program that buys and sells memecoins 70-100 times a day, around the clock, holding each for minutes,
built and tuned from months of market research, is a systematic, profit-seeking trading operation. Courts use the
same kind of factors (*Vancouver Art Metal Works*, applied by the Federal Court of Appeal in 2024 FCA 108,
VERIFIED), and the Tax Court treated far less active Bitcoin buying as a business in *Amicarelli v. The King*, 2025
TCC 185 (REPORTED). It is also a full business, not an "adventure in the nature of trade" (that term is for isolated
deals outside your normal occupation), which matters for the inventory and loss rules below.

**What business treatment means for you:**

- **All of the profit is taxable** (not half), reported on form T2125. VERIFIED (CRA page above; s.9 of the Act).
- **A loss is deductible against your other income** (a job, for example), and an unused loss carries back 3
  years or forward 20. VERIFIED (s.111(1)(a)). Under capital treatment a loss could only offset capital gains.
- **CPP contributions apply** to the net profit as self-employment income: 11.9% (both halves) on earnings between
  $3,500 and $74,600 in 2026, plus 8% between $74,600 and about $85,000 (CPP2). VERIFIED for the first part (CRA
  CPP rates page); the CPP2 ceiling is REPORTED. A $5,000 profit costs about (5,000 - 3,500) x 11.9% = $179 of CPP.
- **Filing**: self-employed returns are due June 15, but any tax owing is due April 30. VERIFIED (s.150(1)(d);
  "balance-due day" in s.248(1)).
  If your tax owing passes $3,000 ($1,800 in Quebec) in this year and one of the two before, the CRA asks for
  quarterly instalments. VERIFIED (s.156.1).
- **No superficial-loss rule** (that rule is for capital property), and failed transactions' fees are ordinary
  business expenses.
- **The coins and the SOL are inventory**: at each December 31 what's still held is valued at the lower of its
  cost and its market value (or all of it at market value), and that value becomes next year's cost. VERIFIED
  (s.10(1), s.10(2), Regulation 1801; CRA "Valuing your crypto-assets").
- **GST/HST**: probably not an issue for SOL (a "virtual payment instrument": selling one is an exempt financial
  service, VERIFIED), but not settled for memecoins. See 3.9 and the accountant questions.

**Every swap is a taxable event.** Buying a coin with SOL disposes of SOL; selling the coin disposes of the coin
and acquires SOL. VERIFIED (CRA: a disposition includes trading a crypto-asset "for ... another type of
crypto-asset"). So SOL's own price movement while the bot holds it is part of the result too: the old export left
that out; the new one includes it. A profit sweep (SOL to USDC) is a disposition of SOL. Moving crypto between two
wallets you own is not. VERIFIED.

**Every leg is valued in Canadian dollars at its time**, by a reasonable method used consistently. VERIFIED (CRA:
"use it consistently from year to year and keep a record of how it was used"; one example method it gives is "an
average of high/low/open/close values across a number of high-volume exchange brokers"). A US-dollar value is
converted at the Bank of Canada's rate for that day, or the closest preceding day it published one. VERIFIED
(s.261(1) "relevant spot rate", s.261(2)(b)). The export uses Coinbase's hourly SOL/USD candles (the hour's
open/high/low/close average) times the Bank of Canada's daily USD/CAD.

**Costs are averaged.** For capital property, identical units (all your SOL, or all your units of one coin) share
one average cost. VERIFIED (s.47). For inventory, average cost is one of the accepted cost methods; LIFO is not
(REPORTED, archived bulletin IT-473R).

**If the accountant decides on capital treatment instead**, the superficial-loss rule matters a lot: the bot sells
SOL (by buying a coin) and buys SOL back (by selling it) all day, so nearly every loss on SOL would be denied and
added to the cost of the SOL still held. VERIFIED rule (s.54, s.40(2)(g)(i), s.53(1)(f)); the effect on SOL is my
analysis. Memecoin losses are usually not affected, because the bot holds none of that coin 30 days later.

**Records: keep them six years** after the end of the last tax year they relate to, electronically readable.
VERIFIED (s.230(4), (4.1); CRA "Keeping books and records of crypto-assets"). The CRA lists: units and type, date
and time, the CAD value, what each transaction was, the other party (even just an address), your wallet addresses,
and each year's opening and closing balances with their cost. VERIFIED.

**T1135 (foreign property)**: not needed at this size. It only applies when the total *cost* of specified foreign
property passes $100,000 at any time in the year. VERIFIED (s.233.3). Whether self-custody crypto is "held outside
Canada" at all is unsettled (REPORTED); property used exclusively in an active business is excluded (VERIFIED).

**Ontario**: the Ontario Securities Commission's crypto rules require *platforms* to register; nothing I found
regulates an individual trading their own money from their own wallet (VERIFIED for the platform rule; the absence
of a rule for individuals is REPORTED: I found none). The income tax rules above are federal and Ontario follows
them on the same return. **Quebec is different** (its own return, QPP instead of CPP, a $1,800 instalment
threshold): say so to the accountant if that's where you live.

### What to keep (start now, before the first real trade)

1. The journal (`data/memebot.db` or wherever `storage.db_path` points) and its nightly backups: every trade, fee,
   signature, the vault's sweeps, and (since today) every order attempt with its block time and fee.
2. Each year's `memebot tax-export` output (below), run in January.
3. The wallet's own history from a block explorer (Solscan or similar), exported each year: an independent record
   if the journal is ever lost, and the only record of deposits, withdrawals and token-account closings.
4. Where the SOL came from: the exchange statements for the SOL you bought and sent to the bot's wallet (its cost
   in CAD), and any SOL or USDC you take out.
5. Receipts for costs: RPC or API subscriptions, the computer's share, Koinly or an accountant's fees.

### What to give the accountant

- `summary_business.txt` (or `_capital`), the ledger CSV, and this document.
- The bot wallet's public address and the explorer export.
- The cost in CAD of every SOL deposit (the export asks for it with `--sol-cost`; without it, SOL first seen in a
  trade is costed at its market value then, and flagged).
- Your other crypto holdings, if any (for capital treatment the cost of SOL is averaged over all the SOL you own).
- Your other income for the year (it decides whether a business loss is worth carrying back).

### Should you use Koinly or CoinTracker?

They can help, but they're not needed and are expensive at this volume. The bot makes roughly 50,000-75,000
transactions a year (more counting failed ones and account closings). Third-party reviews put Koinly's largest
listed plan around 10,000 transactions with custom pricing above that (REPORTED; Koinly's pricing page refused to
load here), and CoinTracker prices by transaction count too (REPORTED). Koinly's Solana sync imports Jupiter swaps
and SPL tokens (VERIFIED, Koinly help, July 31, 2026); pump.fun isn't mentioned there. These tools compute capital
gains with average cost by default (REPORTED), so for business treatment the accountant would use the ledger
anyway. The export writes a `koinly.csv` in Koinly's published universal format (VERIFIED, Koinly help, June 3,
2026) if you want a second opinion from Koinly.

---

## 2. The export: `memebot tax-export`

```
memebot tax-export --year 2026                       # business method, tax_2026/ledger_business.csv etc.
memebot tax-export --year 2026 --method capital      # the capital method, for comparison
memebot tax-export --year 2026 --out 2026.csv        # 2026.csv, 2026_koinly.csv, 2026_summary.txt
memebot tax-export --year 2026 --sol-cost 205.40     # the CAD cost of each SOL you deposited
memebot tax-export --year 2026 --tz America/Toronto  # the tax year's time zone (default: this computer's)
memebot tax-export --year 2026 --include-paper       # a dry run with paper trades, marked
memebot tax-export --year 2026 --offline             # cached rates only
memebot tax-export --year 2026 --rates fill          # the bot's own SOL/USD at each fill instead of Coinbase's
```

- **The ledger** (one row per leg): each buy is two rows (SOL disposed of, coin acquired), each sale two rows (coin
  disposed of, SOL acquired), a profit sweep two (SOL disposed of, USDC acquired), a failed order one (its fee: SOL
  disposed of for a service; an expense). Columns: local and UTC time, units, CAD value, the average cost taken
  out, the gain or loss, the denied (superficial) part, the expense, the units and cost held after, the SOL amount
  and fee, SOL/USD, USD/CAD and SOL/CAD with their source, the signature, the position and a note. Each December
  31 adds a row per asset still held, with its cost and market value (and, for a business, the write-down).
- **The summary**: the year's totals (business income, or net and taxable capital gain), every year's totals,
  how the values were made, and what's missing or flagged.
- **koinly.csv**: one row per transaction in Koinly's universal format, gross amounts with the fee apart, the CAD
  value given (so Koinly needs no price for a memecoin), coins named `SYMBOL:MINT` (as Koinly asks for tokens with
  no ticker or a shared one).
- **Rates**: Coinbase Exchange's public hourly SOL-USD candles (no API key) and the Bank of Canada's Valet API, both
  reachable from a home PC and cached in the journal, so a later run works offline and gives the same numbers.
  Binance's API refuses Canada (checked); Kraken has a SOL/CAD market but only serves its last 720 candles, so it
  can't reach back a year at hourly detail (checked). Another source can be added in `memebot/portfolio/tax_rates.py`.
- **How fees and rent are booked**: a buy's SOL includes its network and priority fees (a cost of acquiring the
  coin); a sale's is what it brought after them (the fee is an outlay of the sale). The token account's rent is a
  refundable deposit that stays in an account your wallet controls and comes back when the bot closes it, so it is
  not booked as a disposition; the close's own fee is part of the buy's cost. A failed transaction's fee is an
  expense (business) or a non-deductible cost (capital); the SOL it used is still a disposal.
- **Speed**: a synthetic year at 100 round trips a day (150,000 ledger rows) takes about 6 seconds and 400 MB.

**What it can't know**: SOL or USDC moved into or out of the wallet (deposits, withdrawals, the vault's USDC sent
elsewhere), your other wallets, and coins still held at December 31 whose market value isn't in the journal (an
open position is valued at cost and flagged; tokens left over after the bot closed a position are valued at nil).

---

## 3. The details, with sources

### 3.1 Business income or capital gain

- **CRA's factors** (VERIFIED, "Reporting income from crypto-asset transactions", page date 2025-12-02): six
  headings: frequency of transactions ("a history of extensive buying and selling"), period of ownership ("hold
  ... for a short period of time"), knowledge of crypto-asset markets, time spent ("a substantial part of your time
  studying crypto-asset markets"), financing (debt), advertising. It also says "an isolated crypto-asset
  transaction could be determined to be on account of business income", and that a transaction not on income
  account "would be considered capital in nature". Intention isn't a heading, but the page refers to acquiring
  "with that object in view" and, in an example, to intending "to profit from the fluctuations".
- **The Act**: business income is the profit from a business (s.9(1), VERIFIED); "business" includes "an
  undertaking of any kind whatever" and an adventure or concern in the nature of trade (s.248(1), VERIFIED).
- **Courts**: the Federal Court of Appeal, in *Canadian Western Trust Company (Ahamed TFSA) v. The King*, 2024 FCA
  108 (June 11, 2024), accepted that the factors in *Vancouver Art Metal Works Ltd. v. Canada*, [1993] 2 F.C. 179
  (C.A.) decide whether buying and selling securities is carrying on a business, and upheld the Tax Court (2023 TCC
  17) that a TFSA trading frequently was carrying on a business (VERIFIED, read the FCA decision). Those factors
  (as commonly summarized: frequency, holding period, knowledge, time spent, financing, the nature of what's
  traded) are REPORTED. *Amicarelli v. The King*, 2025 TCC 185 (Sorensen J.): an Air Canada employee's 2017
  Bitcoin buying through QuadrigaCX was "more then [sic] dabbling and ... more akin to activities of a trader or
  dealer", bought "with a view to profit", so her loss when the exchange collapsed was on income account and deductible
  against her other income (REPORTED: taxinterpretations.com summary, Dec 17, 2025, and Rotfleisch's commentary,
  Jan 19, 2026; I couldn't open the decision). *Hawa v. The Queen*, 2006 TCC 612 (quick resales of shares: business
  losses) and *Baird v. Canada*, 2010 FCA 35 (losses claimed as business after the fact: "opportunistic tax
  planning", not accepted) are REPORTED.
- **Applied to the bot** (analysis): frequency (tens of thousands a year), holding period (minutes), knowledge
  (a strategy built on months of measured research, in this repository), time spent (building, testing and
  running the bot), and an organized, systematic method all point to a business. Automation doesn't help the
  capital argument: the bot is the owner's trading method. Nothing points the other way except that the amounts
  are small. Financing and advertising are absent, but the CRA lists them as signs, not requirements.
- **Not a choice**: characterization follows the facts, and picking capital in a profitable year and business in a
  losing one is exactly what *Baird* warns about. The s.39(4) election to treat gains as capital applies only to
  "Canadian securities" (shares, bonds, mutual fund units) and never to traders (s.39(4)-(6), VERIFIED): it doesn't
  cover crypto.

### 3.2 Consequences

- **Taxable share**: business, 100% of the profit (s.9, VERIFIED); capital, 1/2 of the net capital gain (s.38(a),
  VERIFIED; the Act as current to 2026-09-30).
- **A loss**: business, deducted from any income, carried back 3 years or forward 20 (s.111(1)(a), VERIFIED);
  capital, half of it deducted only from taxable capital gains, carried back 3 years or forward indefinitely
  (s.111(1)(b), VERIFIED; CRA income page).
- **Form**: business, T2125; capital, Schedule 3.
- **CPP**: business, yes, on the net profit (Schedule 8): 2026 YMPE $74,600, basic exemption $3,500, 5.95% twice
  for the self-employed, at most $8,460.90 (VERIFIED, CRA CPP rates page, 2025-10-31), plus CPP2 at 8% up to the
  YAMPE (about $85,000, REPORTED); capital, none.
- **Superficial-loss rule**: business, no (s.54 is for capital property; s.18(14) covers only inventory of an
  *adventure*, VERIFIED); capital, yes.
- **Failed transactions' fees**: business, an expense; capital, not deductible.
- **Holdings at December 31**: business, valued at the lower of cost and market, or all at market (s.10(1),
  Reg. 1801); capital, no effect.
- **The inclusion rate is still one half.** The June 2024 proposal to raise it to two thirds above $250,000 was
  deferred to January 1, 2026 (CRA, January 31, 2025: it "has reverted to administering the currently enacted
  capital gains inclusion rate of one-half", VERIFIED) and then cancelled by the Prime Minister on March 21, 2025
  (REPORTED, press reports); s.38 still reads "½" (VERIFIED).
- **Filing and paying**: June 15 filing for a self-employed individual (s.150(1)(d)(ii), VERIFIED), payment by
  April 30 (the "balance-due day", s.248(1), VERIFIED); instalments when net tax owing exceeds $3,000 ($1,800 in
  Quebec) (s.156.1, VERIFIED).

### 3.3 Dispositions and fair market value

- **Dispositions** (VERIFIED, CRA income page): selling, trading for government currency "or another type of
  crypto-asset", gifting, and using crypto to buy goods or services (a barter transaction). "Some transactions do
  not result in a taxable disposition, such as transfer of crypto-assets between wallets that you own." The CRA's
  crypto-for-crypto example values the proceeds at the fair market value of what was given up.
- **Valuation** (VERIFIED, "Valuing your crypto-assets", 2025-11-10): the CRA "will accept a crypto-asset's fair
  market value"; "you must use a reasonable method"; examples: "an average of high/low/open/close values across a
  number of high-volume exchange brokers" or "an exchange rate taken from the same exchange broker you are using";
  "use it consistently from year to year and keep a record of how it was used to calculate a value". The page
  doesn't mention the Bank of Canada.
- **Currency conversion** (VERIFIED): s.261(2)(b) converts an amount in another currency at the "relevant spot
  rate" for the day it arose: the Bank of Canada's rate that day, or the closest preceding day it quoted one, "or
  another rate of exchange that is acceptable to the Minister" (s.261(1)). The Bank's Valet series FXUSDCAD is its
  "daily average exchange rate" (VERIFIED, the API's own description).
- **Choice made in the export**: SOL/USD from one deep public market (Coinbase SOL-USD, the hour's OHLC average,
  matching the CRA's example) times the Bank's daily USD/CAD for the local day. Each swap is valued from its SOL
  side (the side with a reliable price), so a memecoin's value is the SOL it was swapped for. The bot's own
  recorded price (Jupiter's) is available with `--rates fill`; when Coinbase has no candle for an hour the row
  falls back to it and says so. Whichever is used, keep using it every year.
- **Time zone**: the Act doesn't say which clock decides a transaction's day; the export uses your local time
  (Eastern for Ontario) for the year and the Bank of Canada day. Ask the accountant if trades around midnight on
  December 31 matter.

### 3.4 Adjusted cost base and inventory

- **Capital property** (VERIFIED, s.47(1)): when you buy more of an identical property, the cost of all of it is
  averaged. Identical properties "are properties which are the same in all material respects" (VERIFIED,
  archived IT-387R2): every SOL is identical to every other SOL you own, wherever it's held, so for capital
  treatment the SOL cost must include SOL outside the bot's wallet. Each memecoin mint is its own property.
- **Inventory** (VERIFIED, s.10(1)): for a business that is not an adventure, inventory is valued at the end of
  the year at "the cost at which the taxpayer acquired the property or its fair market value at the end of the
  year, whichever is lower, or in a prescribed manner"; Regulation 1801 prescribes "all the property described in
  all the inventories of the business may be valued at its fair market value"; s.10(2) makes the opening value the
  previous closing value; s.10(2.1) requires the same method next year unless the Minister agrees to a change; an
  adventure must use cost (s.10(1.01)). The CRA page says the same, adds that "each type is considered to be a
  separate asset and must be valued separately for inventory purposes", and that cost is "the original cost ...
  plus all reasonable costs incurred to buy each crypto-asset" (VERIFIED).
- **Cost method**: average cost, FIFO or specific identification are accepted; LIFO is not (REPORTED, archived
  IT-473R, 1998). The export uses a moving average per asset for both methods.

### 3.5 Fees, priority fees, rent and failed transactions

- The CRA defines the adjusted cost base as "usually the cost of a crypto-asset, plus expenses to acquire it", and
  a gain as proceeds minus that cost minus "the outlays and expenses incurred to make the disposition" (VERIFIED).
  So a buy's network and priority fees are part of the coin's cost, and a sale's reduce its proceeds. The CRA pages
  don't mention gas or priority fees by name (VERIFIED absence); treating them as above is the ordinary reading.
- **Failed transactions** (analysis): a transaction that lands with an error still pays its fee. For a business
  that's an expense of earning income (s.9; s.18(1)(a) bars an outlay "except to the extent that it was made or
  incurred ... for the purpose of gaining or producing income from the business", VERIFIED). For capital
  property nothing was acquired or disposed of, so the fee isn't part of any cost: a non-deductible personal
  cost. In both cases paying it with SOL is itself a disposal of that SOL (a payment for a service: the barter
  rule above).
- **Token-account rent** (analysis): each new coin needs a token account holding a rent deposit (0.00151384 SOL
  since Solana's October 2026 rent cut, `memebot/constants.py`) that the bot gets back when it closes the account
  after the sale (`engine.reclaim_accounts`). The SOL stays in an account your wallet controls, so the export
  treats it as not a disposition, and books the close's fee (0.00001 SOL) in the buy's cost. If an accountant
  prefers to treat the deposit and refund as a disposal and re-acquisition, the amounts are a fraction of a cent.
- **Priority fees and tips** are part of the transaction's fee in the wallet's SOL change, so they're inside the
  buy's cost or the sale's net proceeds.

### 3.6 The superficial-loss rule

- **Rule** (VERIFIED, s.54 "superficial loss"): a loss on a disposition where, in the period from 30 days before
  to 30 days after, you (or an affiliated person: your spouse, a corporation you control, ...) acquire the same or
  an identical property, and at the end of that period you still own it. Such a loss is nil (s.40(2)(g)(i)) and is
  added to the cost of the substituted property (s.53(1)(f)). The CRA's "Capital losses" page (2026-02-05) says
  the same (VERIFIED). When fewer units are bought back than were sold, the loss is denied in proportion (the
  lesser of units sold, bought and held, over units sold): the archived bulletin IT-456R (July 9, 1990), para. 12,
  sells 20 of 50 identical properties at a loss and buys back 15, and "the superficial loss will be limited to the
  15 properties considered to be reacquired" (VERIFIED, archived: the CRA no longer updates it). s.54 itself has no
  formula.
- **For business income**: it doesn't apply. s.54 concerns capital property; the inventory version, s.18(14)-(15),
  applies only to property "described in an inventory of a business that is an adventure or concern in the nature
  of trade" (and s.18(13) to money lenders) (VERIFIED).
- **For capital property with this bot** (analysis, computed by the export): SOL is sold by every buy and bought
  back by every sale, and the wallet always holds some, so almost every loss on SOL is denied and moves into the
  cost of the SOL held (it comes back when SOL is finally sold at a gain or loss outside the window). A memecoin
  loss is usually allowed: the bot rarely holds any of that coin 30 days later. Buying the same coin again and
  still holding it 30 days after a loss would deny part of it. A loss less than 30 days old at export time can't
  be final (the summary says how many).

### 3.7 Records

- **The Act** (VERIFIED): everyone carrying on business keeps records "in such form and containing such
  information as will enable the taxes payable ... to be determined" (s.230(1)), for six years from the end of the
  last taxation year they relate to (s.230(4)(b)), in electronically readable form if kept electronically
  (s.230(4.1)); if a return is filed late, six years from the day it's filed (s.230(5)).
- **The CRA's list for crypto** (VERIFIED, "Keeping books and records of crypto-assets", 2025-11-10): units and
  type, date and time, value in Canadian dollars, a description of each transaction, the other party (even just an
  address), the wallet addresses used, each year's beginning and ending wallet balances and their costs, receipts
  for accounting, legal and software costs, and exchange and transfer ledgers; keep everything "for at least six
  years after the end of the last taxation year they relate to"; export exchange histories regularly in case a
  platform closes.

### 3.8 T1135 foreign property

- **Threshold** (VERIFIED, s.233.3(1)): a "specified Canadian entity" reports when the total cost amount of its
  specified foreign property exceeds $100,000 at any time in the year; specified foreign property includes "funds
  or intangible property ... situated, deposited or held outside Canada" but not "property that is used or held
  exclusively in the course of carrying on an active business". The CRA's T1135 Q&A (2026-10-19) confirms the cost
  basis and the active-business exclusion and doesn't mention crypto (VERIFIED).
- **Crypto**: the CRA has treated crypto as "funds or intangible property" since a 2015 technical interpretation,
  making it specified foreign property to the extent it's held outside Canada; crypto on a Canadian-registered
  platform isn't; for self-custody wallets the CRA has given no definitive guidance (all REPORTED, tax-firm
  commentary 2021-2025).
- **For the bot**: a bankroll of a few SOL is far below $100,000 of cost, so the question doesn't arise. If it ever
  approaches that, ask.

### 3.9 GST/HST

- **SOL** is almost certainly (analysis) a "virtual payment instrument" (a digital representation of value that
  functions as a medium of exchange and exists only at a digital address of a public ledger, ETA s.123(1),
  VERIFIED); selling one "is an exempt supply of a financial service" (VERIFIED, CRA GST/HST page, 2025-11-10,
  which names Bitcoin, ether and litecoin as examples).
- **Memecoins and USDC are less clear.** A token is excluded from that definition if it confers a right to be
  redeemed for money (USDC arguably does) or is primarily for use within a platform (ETA s.123(1), VERIFIED). For a
  crypto-asset that isn't a VPI, the CRA says "the sale is likely a taxable sale of intangible personal property"
  and "the person has to collect GST/HST on the sale" (VERIFIED). Registration is required once taxable supplies
  pass $30,000 over four calendar quarters (ETA s.148, VERIFIED), which the bot's turnover would pass quickly. How
  this applies to swaps against an anonymous liquidity pool (who the recipient is, whether the supply is made in
  Canada) I couldn't find addressed anywhere. Most likely it's a non-issue in practice, but it is a real question
  for the accountant, not something to assume away.

### 3.10 Provincial angle

- **Ontario Securities Commission** (VERIFIED, OSC "Crypto businesses" page and its investor site
  GetSmarterAboutMoney, updated 2025-09-08): "In Canada, crypto asset trading platforms must be registered. This
  includes platforms that provide custody of crypto assets (i.e., they do not immediately deliver the crypto
  assets to a wallet solely controlled by you) or trade in crypto assets that are themselves securities." The OSC
  lists registered platforms (Kraken, Coinbase Canada, Wealthsimple, Newton, Coinsquare/Bitbuy, NDAX and others)
  and warns about unregistered ones. These are obligations on platforms. I found nothing requiring an individual
  who trades their own money from a self-custody wallet to register (REPORTED: an absence; securities registration
  turns on being "in the business" of trading, and I couldn't read the current Companion Policy 31-103CP on how
  that applies to trading only for yourself: a question for a securities lawyer if it ever matters). Jupiter and
  pump.fun aren't registered platforms; using them is a risk question (no investor protection), not, as far as I
  found, a breach by you. Check pump.fun's and Jupiter's own terms for restrictions on Canadian users.
- **Income tax**: Ontario computes its tax on the federal taxable income (form ON428, REPORTED), so everything
  above applies.
- **Quebec** has its own return and rules (Revenu Québec), the QPP instead of the CPP, and a $1,800 instalment
  threshold (s.156.1, VERIFIED): the analysis needs a Quebec accountant.

### 3.11 Reporting coming from platforms (CARF)

- Canada is adopting the OECD's Crypto-Asset Reporting Framework: Canadian crypto platforms will report their
  users' transactions to the CRA. Budget 2024 planned it for 2026; Budget 2025 (November 4, 2025) deferred it to
  January 1, 2027, and the Spring Economic Update 2026 repeats that date (VERIFIED, budget.canada.ca). The
  implementing bill (C-31) was before the House in June 2026 (REPORTED). It covers platforms, not a self-custody
  wallet, but the exchange where you buy SOL and send it to the bot will report those transfers from 2027.

### 3.12 Tools

- **Koinly's CSV format** (VERIFIED, Koinly help "How to create a custom CSV file with your data", updated June 3,
  2026): required Date, Sent Amount, Sent Currency, Received Amount, Received Currency; optional Fee Amount, Fee
  Currency, Net Worth Amount, Net Worth Currency, Tag, Description, TxHash; dates `YYYY-MM-DD HH:mm:ss`; amounts
  "gross (fee is not deducted)"; a token with no ticker or a shared one as `SYMBOL:CONTRACT_ADDRESS:BLOCKCHAIN`;
  standalone fees as a sent amount tagged `cost`. The export follows this (UTC dates, the blockchain part left
  out as it's optional).
- **Koinly and Solana** (VERIFIED, Koinly help "Common issues with Solana", July 31, 2026): SPL tokens import
  automatically and "All trades (swaps) done on jupiter are imported"; pump.fun isn't mentioned; missing prices
  block some merges.
- **Pricing at this volume** (REPORTED, third-party reviews, conflicting): Koinly's plans run to about 3,000
  (Trader) and 10,000 transactions, custom above; CoinTracker prices by the number of transactions in the year.
  The bot needs a plan for 50,000+.
- **CoinTracker's CSV** (REPORTED, its help pages via search): Date (MM/DD/YYYY HH:MM:SS, UTC), Received Quantity,
  Received Currency, Sent Quantity, Sent Currency, Fee Amount, Fee Currency, Tag. Not written by the export; easy
  to add if needed.

---

## 4. What changed in 2025-2026

- **The CRA's crypto guide was restructured** into separate pages (page dates 2025-10-29 to 2025-12-02); the
  business factors now have six headings.
- **Capital gains inclusion stays at one half**: the two-thirds increase was deferred (January 31, 2025) and then
  cancelled (March 21, 2025).
- **CARF was deferred** to January 1, 2027 (Budget 2025).
- **The first Tax Court decision on crypto as business or capital**, *Amicarelli*, 2025 TCC 185 (REPORTED), found
  ordinary Bitcoin buying with daily monitoring to be a business.
- **CPP 2026**: YMPE $74,600, maximum self-employed base contribution $8,460.90.
- **Solana's rent cut** (October 2026) made each token account's refundable deposit 0.00151384 SOL.

## 5. Questions for a Canadian accountant

1. Business or capital, given the bot's facts (section 3.1)? If business, from which date (the first real trade)?
2. Is the SOL in the bot's wallet inventory of the business, and the USDC in the profit vault? How is SOL moved
   into the wallet from personal holdings valued when it enters the business (its cost, or its market value then:
   the archived IT-102R2 on conversions to inventory)? The export costs it at `--sol-cost`, or at market value.
3. Inventory valuation: lower of cost and market (default) or all at market (Reg. 1801)? The choice binds later
   years (s.10(2.1)).
4. Is the moving average cost per asset acceptable, and the hourly Coinbase x Bank of Canada valuation?
5. Failed transactions' fees as business expenses; refundable token-account rent as not a disposition.
6. GST/HST on memecoin and USDC swaps (section 3.9).
7. The local-time year boundary and the Bank of Canada day.
8. If capital: the superficial-loss proration, and SOL held outside the bot's wallet in the average cost.
9. CPP, instalments and the June 15 / April 30 dates for the owner's situation; any other expenses (RPC
   subscriptions, the computer, internet) as business expenses.
10. Quebec, if that's the province.

## 6. How the sources were read

- **Income Tax Act and Regulations**: read in full from the Justice Laws site (laws-lois.justice.gc.ca), "current
  to 2026-09-30 and last amended on 2026-06-18": ss. 9, 10, 18, 38, 39, 40, 47, 53, 54, 111, 150, 156.1, 230,
  233.3, 248, 261; Regulation 1801. Excise Tax Act ss. 123, 148.
- **CRA pages** (canada.ca refused direct downloads from here): read through a fetch tool that returns short
  quotes and summaries; claims marked VERIFIED rest on quoted wording. Page dates are the pages' own "Page details".
- **Court decisions**: 2024 FCA 108 read in full (PDF from the Federal Court of Appeal's site). *Amicarelli*,
  *Hawa*, *Baird*: secondary summaries only (REPORTED).
- **Budget documents**: Budget 2025 and the Spring Economic Update 2026 tax-measure pages read in full
  (budget.canada.ca).
- **Rate sources**: checked from here on Oct 26, 2026: Coinbase Exchange candles (SOL-USD, hourly, any range, 300
  a request) and Bank of Canada Valet work without a key; Kraken's SOLCAD works but serves only its last 720
  candles; Coinbase has no SOL-CAD market; Binance's API refuses the location.
