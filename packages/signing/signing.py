from __future__ import annotations

from eth_account import Account
from eth_account.messages import encode_defunct


def _message(challenge):
    if isinstance(challenge, (bytes, bytearray)):
        return encode_defunct(primitive=bytes(challenge))
    return encode_defunct(hexstr=challenge)


def sign(challenge, private_key: str) -> str:
    """Client half — needs the private key. Signs the challenge (EIP-191)."""
    signed = Account.sign_message(_message(challenge), private_key)
    return "0x" + signed.signature.hex().removeprefix("0x")


def verify(challenge, signature: str, address: str) -> bool:
    """Coordinator half — needs only the public address. Recovers the signer
    from the signature and checks it matches the expected student."""
    try:
        recovered = Account.recover_message(_message(challenge), signature=signature)
    except Exception:
        return False
    return recovered.lower() == address.lower()
