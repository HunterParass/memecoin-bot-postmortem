"""Wallet loading and transaction signing (keys stay on this machine).

Use a FRESH wallet that holds only your trading bankroll. Never use your
main wallet.
"""

from __future__ import annotations

import base64
import json
import os
import subprocess
from pathlib import Path

from solders.keypair import Keypair
from solders.pubkey import Pubkey
from solders.message import to_bytes_versioned
from solders.transaction import VersionedTransaction

from ..config import Secrets


class WalletError(RuntimeError):
    pass


ADVANCE_NONCE = (4).to_bytes(4, "little")   # System AdvanceNonceAccount


def _check_expires(msg) -> None:
    """A durable-nonce transaction never expires: whoever holds it could land it at any later time, after the bot
    has written it off as expired. None of ours uses one."""
    keys = list(msg.account_keys)
    if any(keys[ix.program_id_index] == Pubkey.default() and bytes(ix.data)[:4] == ADVANCE_NONCE
           for ix in msg.instructions):
        raise WalletError("transaction uses a durable nonce; refusing to sign")


class Wallet:
    def __init__(self, keypair: Keypair) -> None:
        self._kp = keypair

    @property
    def pubkey(self) -> str:
        return str(self._kp.pubkey())

    def __repr__(self) -> str:
        return f"Wallet({self.pubkey})"

    @classmethod
    def from_secrets(cls, secrets: Secrets) -> "Wallet":
        if secrets.wallet_private_key:
            try:
                return cls(Keypair.from_base58_string(secrets.wallet_private_key.strip()))
            except Exception as exc:
                raise WalletError("MEMEBOT_WALLET_PRIVATE_KEY is not a valid base58 secret key") from exc
        if secrets.wallet_keypair_path:
            return cls.from_file(secrets.wallet_keypair_path)
        raise WalletError("No wallet configured (set MEMEBOT_WALLET_PRIVATE_KEY or MEMEBOT_WALLET_KEYPAIR_PATH)")

    @classmethod
    def from_file(cls, path: str | Path) -> "Wallet":
        try:
            data = json.loads(Path(path).expanduser().read_text())
            return cls(Keypair.from_bytes(bytes(data)))
        except Exception as exc:
            raise WalletError(f"Could not load keypair file {path}") from exc

    @classmethod
    def generate(cls, path: str | Path) -> "Wallet":
        """Create a new keypair file (Solana CLI JSON format)."""
        p = Path(path).expanduser()
        kp = Keypair()
        p.parent.mkdir(parents=True, exist_ok=True)
        try:   # created owner-only and exclusively: never readable by others, not even between write and chmod
            fd = os.open(p, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        except FileExistsError:
            raise WalletError(f"{p} already exists; refusing to overwrite a wallet") from None
        with os.fdopen(fd, "w") as f:
            f.write(json.dumps(list(bytes(kp))))
        if os.name == "nt":   # chmod can't restrict a Windows file: drop inherited access, grant only this user
            subprocess.run(["icacls", str(p), "/inheritance:r", "/grant:r", f"{os.environ.get('USERNAME', '')}:F"],
                           capture_output=True, timeout=30)
        return cls(kp)

    def sign_tx_bytes(self, raw: bytes) -> bytes:
        """Sign an unsigned (or partially signed) v0 transaction.

        Only our own signature slot is filled. Other signer slots (e.g. a
        JupiterZ market maker) stay as they are, to be filled downstream.
        """
        tx = VersionedTransaction.from_bytes(raw)
        msg = tx.message
        n = msg.header.num_required_signatures
        signers = list(msg.account_keys)[:n]
        me = self._kp.pubkey()
        if me not in signers:
            raise WalletError("transaction does not require our signature; refusing to sign")
        _check_expires(msg)
        sigs = list(tx.signatures)
        sigs[signers.index(me)] = self._kp.sign_message(to_bytes_versioned(msg))
        return bytes(VersionedTransaction.populate(msg, sigs))

    def sign_message(self, msg) -> bytes:
        """Sign a v0 message the bot assembled itself (route_build). It must need our signature only."""
        signers = list(msg.account_keys)[:msg.header.num_required_signatures]
        if signers != [self._kp.pubkey()]:
            raise WalletError("transaction must be signed by our wallet alone; refusing to sign")
        _check_expires(msg)
        return bytes(VersionedTransaction(msg, [self._kp]))

    def sign_tx_b64(self, tx_b64: str) -> str:
        return base64.b64encode(self.sign_tx_bytes(base64.b64decode(tx_b64))).decode()
