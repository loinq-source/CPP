#!/usr/bin/env python3
"""Release signing placeholder. BLOCKED: the trust root / signing scheme is an open decision (R06 §24.3).

Signing keys must live outside any Agent tool context. Until a scheme is approved this script refuses to
produce a signature, so no bundle can be marked 'verified' by accident.
"""
import sys

sys.stderr.write("BLOCKED: signing scheme and trust root are not decided (R06 §9.1, §24.3). No signature produced.\n")
sys.exit(2)
