"""Independent reference for the CBCUS01C sequential adapter, not Gemini output.

Preserve both original DISPLAY sites. No customer parsing or normalization:
the batch prints the entire customer record twice.
"""

from pathlib import Path


def main():
    print("START OF EXECUTION OF PROGRAM CBCUS01C")
    with Path("input.dat").open(encoding="ascii") as stream:
        for line in stream:
            record = line.rstrip("\n")
            if len(record) != 500:
                raise ValueError("fixture must contain 500-character records")
            print(record)
            print(record)
    print("END OF EXECUTION OF PROGRAM CBCUS01C")


if __name__ == "__main__":
    main()
