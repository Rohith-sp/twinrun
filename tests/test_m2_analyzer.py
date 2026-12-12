import unittest

from twinrun.analyze import analyze


def program(body, data="", extra=""):
    return ("       IDENTIFICATION DIVISION.\n       PROGRAM-ID. TESTER.\n" + extra
            + "       DATA DIVISION.\n       WORKING-STORAGE SECTION.\n" + data
            + "       PROCEDURE DIVISION.\n" + body)


class DocumentationParagraphTests(unittest.TestCase):
    def test_identification_documentation_paragraphs_are_accepted(self):
        extra = "       AUTHOR.        AWS.\n       DATE-WRITTEN.  2024-01-01.\n"
        report = analyze(program("       MAIN-PARA.\n           STOP RUN.\n", extra=extra))
        self.assertEqual(report["unsupported"], [])

    def test_other_pre_data_text_still_rejected(self):
        report = analyze(program("       MAIN-PARA.\n           STOP RUN.\n", extra="       MYSTERY SECTION.\n"))
        self.assertIn("DECLARATIVE SYNTAX", {u["construct"] for u in report["unsupported"]})


if __name__ == "__main__":
    unittest.main()
