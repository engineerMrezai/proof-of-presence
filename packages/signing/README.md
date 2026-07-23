# signing

Challenge signing and verification. `sign(challenge, private_key)` runs on the
student device; `verify(challenge, signature, public_key)` runs in the
coordinator. Same code, gated by which key you hold — the JWT model. Built in
phase 6.
