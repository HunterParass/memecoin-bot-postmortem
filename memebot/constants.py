"""On-chain addresses and protocol constants.

Values come from the official pump-fun/pump-public-docs repository and
Jupiter developer docs (see RESEARCH.md).
"""

# Mints
SOL_MINT = "So11111111111111111111111111111111111111112"
USDC_MINT = "EPjFWdd5AufqSSqeM2qN1xzybapC8G4wEGGkZwyTDt1v"
LAMPORTS_PER_SOL = 1_000_000_000
# Rent-exempt deposit for a token account, refunded when the account is closed. pump.fun coins are Token-2022 (170
# bytes); Solana's rent cut took it from 0.00203928 to 0.00151384 SOL (getMinimumBalanceForRentExemption, Oct 8).
TOKEN_ACCOUNT_RENT_SOL = 0.00151384

# Programs
TOKEN_PROGRAM = "TokenkegQfeZyiNwAJbNbGKPFXCWuBvf9Ss623VQ5DA"
TOKEN_2022_PROGRAM = "TokenzQdBNbLqP5VEhdkAS6EPFLC1PHnBqCXEpPxuEb"
ASSOCIATED_TOKEN_PROGRAM = "ATokenGPvbdGVxr1b2hvZbsiqW5xWH25efTNsLJA8knL"
PUMP_PROGRAM = "6EF8rrecthR5Dkzon8Nwu78hRvfCKubJ14M5uBEwF6P"
PUMP_AMM_PROGRAM = "pAMMBay6oceH9fJKBRHGP5D4bD4sWpmSwMn52FMfXEA"

# pump.fun bonding curve parameters (Global account, mainnet)
PUMP_TOKEN_DECIMALS = 6
PUMP_TOTAL_SUPPLY_TOKENS = 1_000_000_000
PUMP_INITIAL_VIRTUAL_SOL = 30.0
PUMP_INITIAL_VIRTUAL_TOKENS = 1_073_000_000.0
PUMP_INITIAL_REAL_TOKENS = 793_100_000.0
# Real SOL raised when the curve completes: k / (vT0 - realT0) - vS0 ~= 85 SOL
PUMP_CURVE_K = PUMP_INITIAL_VIRTUAL_SOL * PUMP_INITIAL_VIRTUAL_TOKENS
PUMP_COMPLETE_VIRTUAL_SOL = PUMP_CURVE_K / (PUMP_INITIAL_VIRTUAL_TOKENS - PUMP_INITIAL_REAL_TOKENS)
PUMP_GRADUATION_REAL_SOL = PUMP_COMPLETE_VIRTUAL_SOL - PUMP_INITIAL_VIRTUAL_SOL
# Market cap at the moment of graduation (~411 SOL): where migration snipers and curve flippers
# bought, so their take-profits cluster at multiples of it.
PUMP_GRADUATION_MCAP_SOL = (
    PUMP_COMPLETE_VIRTUAL_SOL / (PUMP_INITIAL_VIRTUAL_TOKENS - PUMP_INITIAL_REAL_TOKENS) * PUMP_TOTAL_SUPPLY_TOKENS
)
# pump.fun BOOST (since 2026-07-21): 17.6 SOL of buy-and-burn orders spread over the first
# 5 minutes after every graduation.
BOOST_WINDOW_S = 300.0

# Token-2022 extensions that let the issuer take, freeze, or block your tokens.
# Any of these present on a mint = hard reject.
DANGEROUS_TOKEN2022_EXTENSIONS = {
    "permanentDelegate",   # issuer can transfer/burn tokens out of your wallet
    "nonTransferable",     # you can never sell
    "pausableConfig",      # issuer can pause all transfers
    "pausable",
}
# Extensions that need a closer look (reject depending on their config).
RISKY_TOKEN2022_EXTENSIONS = {
    "transferHook",            # custom program runs on every transfer (sells can be blocked)
    "defaultAccountState",     # new accounts may start frozen
    "transferFeeConfig",       # tax on every transfer
    "confidentialTransferMint",
    "mintCloseAuthority",
}

# Jupiter platform fee (Swap V2 /order), in bps
JUPITER_FEE_NEW_TOKEN_BPS = 50  # tokens < 24h old
JUPITER_FEE_DEFAULT_BPS = 10

# Jito tip accounts are deliberately NOT hard-coded: anything that sends a tip
# must fetch the current list from the block engine's getTipAccounts method so
# SOL is never sent to a stale address.
JITO_TIP_FLOOR_URL = "https://bundles.jito.wtf/api/v1/bundles/tip_floor"

# a swap's minimum out may sit this far under our own price, beyond the order's slippage, before it's refused unsent
# (execution/live.py's price floor; paper applies the same check)
REF_TOLERANCE = 0.10
