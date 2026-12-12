"""Independently written reference fixture, NOT a Gemini translation.

Deliberately uses local Decimal formatting rather than the runtime under test.
This is a test aid, not evidence of an AI translation or generated-code policy
compliance. Execute through twinrun.runner.Sandbox.
"""

from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path


def statement(record: str) -> str:
    if len(record) != 39:
        raise ValueError("expected a 39-character account record")
    account = record[:6]
    balance = Decimal(record[7:14]) / 100
    if record[6] == "-":
        balance = -balance
    rate = Decimal(record[14:19]) / 10000
    date = int(record[19:27])
    name = record[27:39][:8]
    status = "A"
    interest = (balance * rate).quantize(Decimal(".01"), rounding=ROUND_HALF_UP)
    if abs(interest) >= 1000:
        interest = Decimal(0)
        status = "O"
    new_balance = balance + interest
    if abs(new_balance) >= 100000:
        new_balance = balance
        status = "B"
    if not 19000101 <= date <= 20991231:
        status = "D"
    # COBOL numeric editing does not print negative zero.
    interest = interest or Decimal(0)
    new_balance = new_balance or Decimal(0)
    return (
        f"{account}{name}{status}{interest:+07.2f}{new_balance:+09.2f}"
        f"{int(abs(interest) * 100):05d}{(date + 1) % 100000000:08d}"
    )


def main():
    records = Path("input.dat").read_text(encoding="ascii").splitlines()
    Path("output.dat").write_text(
        "".join(statement(record) + "\n" for record in records), encoding="ascii"
    )


if __name__ == "__main__":
    main()
