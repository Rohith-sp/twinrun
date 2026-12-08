export type Status = "match" | "mismatch" | "pending" | "accepted" | "rejected";
export type Trust = "high" | "medium" | "low";
export interface Diff { rec: number; field: string; cobol: string; python: string; note: string }
export interface Paragraph {
  id: string; name: string; status: Status; trust: Trust;
  records: { total: number; matched: number; mismatched: number };
  mutants: { killed: number; total: number };
  cobol: string; python: string; diffs: Diff[];
}
export interface Mock {
  program: { name: string; records: number; runs: number; gnucobol: string; model: string };
  paragraphs: Paragraph[];
  trustLabels: Record<Trust, string>;
  claim: string;
}

/* Illustrative only: no real run was executed. */
export const MOCK: Mock = {
  "program": {
    "name": "PAYROLL-CALC.cbl",
    "records": 1200,
    "runs": 3,
    "gnucobol": "3.2",
    "model": "gemini (mock)"
  },
  "paragraphs": [
    {
      "id": "p1",
      "name": "READ-EMPLOYEE",
      "status": "accepted",
      "trust": "high",
      "records": {
        "total": 1200,
        "matched": 1200,
        "mismatched": 0
      },
      "mutants": {
        "killed": 9,
        "total": 9
      },
      "cobol": "READ-EMPLOYEE.\n    READ EMP-FILE INTO EMP-REC\n        AT END MOVE 'Y' TO WS-EOF\n    END-READ.",
      "python": "def read_employee(state, emp_file):\n    rec = emp_file.read_record()\n    if rec is None:\n        state.eof = True\n    else:\n        state.emp_rec = rec",
      "diffs": []
    },
    {
      "id": "p2",
      "name": "CALC-GROSS-PAY",
      "status": "match",
      "trust": "high",
      "records": {
        "total": 1200,
        "matched": 1200,
        "mismatched": 0
      },
      "mutants": {
        "killed": 14,
        "total": 15
      },
      "cobol": "CALC-GROSS-PAY.\n    COMPUTE WS-GROSS = EMP-RATE * EMP-HOURS\n    IF EMP-HOURS > 40\n        COMPUTE WS-GROSS = WS-GROSS +\n            (EMP-HOURS - 40) * EMP-RATE * 0.5\n    END-IF.",
      "python": "def calc_gross_pay(s):\n    s.gross = fixed(s.rate * s.hours, '9(7)V99')\n    if s.hours > 40:\n        s.gross = fixed(\n            s.gross + (s.hours - 40) * s.rate * D('0.5'),\n            '9(7)V99')",
      "diffs": []
    },
    {
      "id": "p3",
      "name": "CALC-TAX",
      "status": "mismatch",
      "trust": "low",
      "records": {
        "total": 1200,
        "matched": 1187,
        "mismatched": 13
      },
      "mutants": {
        "killed": 7,
        "total": 12
      },
      "cobol": "CALC-TAX.\n    COMPUTE WS-TAX ROUNDED = WS-GROSS * 0.0725.",
      "python": "def calc_tax(s):\n    s.tax = round(s.gross * D('0.0725'), 2)",
      "diffs": [
        {
          "rec": 112,
          "field": "WS-TAX",
          "cobol": "00217.50",
          "python": "217.5",
          "note": "Python round() uses banker's rounding; COBOL ROUNDED rounds half up."
        },
        {
          "rec": 388,
          "field": "WS-TAX",
          "cobol": "00093.35",
          "python": "93.34",
          "note": "Same cause: tie at the third decimal."
        },
        {
          "rec": 904,
          "field": "WS-TAX",
          "cobol": "00041.25",
          "python": "41.24",
          "note": "Same cause: tie at the third decimal."
        }
      ]
    },
    {
      "id": "p4",
      "name": "CALC-NET-PAY",
      "status": "pending",
      "trust": "medium",
      "records": {
        "total": 1200,
        "matched": 1200,
        "mismatched": 0
      },
      "mutants": {
        "killed": 6,
        "total": 10
      },
      "cobol": "CALC-NET-PAY.\n    SUBTRACT WS-TAX FROM WS-GROSS GIVING WS-NET\n        ON SIZE ERROR MOVE ZERO TO WS-NET\n    END-SUBTRACT.",
      "python": "def calc_net_pay(s):\n    net = s.gross - s.tax\n    s.net = net if abs(net) < D('10000000') else D(0)",
      "diffs": []
    },
    {
      "id": "p5",
      "name": "WRITE-PAYSLIP",
      "status": "pending",
      "trust": "medium",
      "records": {
        "total": 1200,
        "matched": 1200,
        "mismatched": 0
      },
      "mutants": {
        "killed": 8,
        "total": 11
      },
      "cobol": "WRITE-PAYSLIP.\n    MOVE EMP-ID TO PS-ID\n    MOVE WS-NET TO PS-NET\n    WRITE PAYSLIP-REC.",
      "python": "def write_payslip(s, out):\n    out.write(fmt_record(id=s.emp_id, net=s.net))",
      "diffs": []
    }
  ],
  "trustLabels": {
    "high": "Matched on all tested inputs and killed nearly all mutants.",
    "medium": "Matched on tested inputs, but some mutants survived. Inputs may be too weak.",
    "low": "Outputs differ on tested inputs."
  },
  "claim": "Parity on tested inputs. Not a proof of equivalence."
};
