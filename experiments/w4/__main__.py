"""Run or verify the matched W4 search over multi-step constructions."""

from experiments.w3.__main__ import main
from experiments.w4 import protocol

if __name__ == "__main__":
    main(protocol, protocol.with_rules)
