import tempfile
import unittest
from decimal import Decimal
from pathlib import Path

import twinrun.runtime as rt


class CodecTests(unittest.TestCase):
    def test_pic_and_packed_round_trip(self):
        pic = rt.parse_pic("S9(3)V99", "COMP-3")
        self.assertEqual((pic.digits, pic.scale, pic.signed, pic.length), (5, 2, True, 3))
        self.assertEqual(rt.encode_packed(Decimal("-12.34"), pic), bytes.fromhex("01234d"))
        self.assertEqual(rt.decode_packed(bytes.fromhex("01234c"), pic), Decimal("12.34"))
        self.assertEqual(rt.decode_packed(bytes.fromhex("01234f"), pic), Decimal("12.34"))
        self.assertEqual(rt.encode_packed(Decimal("-12.34"), "S9(3)V99"), bytes.fromhex("01234d"))
        self.assertEqual(rt.decode_packed(bytes.fromhex("01234d"), "S9(3)V99"), Decimal("-12.34"))

    def test_rejects_bad_pic_packed_and_floats(self):
        for text in ("9(0)", "ZZ9", "9(2)P", "X9", "SXX", "9(999999999)"):
            with self.subTest(text=text), self.assertRaises(ValueError):
                rt.parse_pic(text)
        pic = rt.parse_pic("S9(3)", "COMP-3")
        for data in (b"\x1a\x2c", b"\x12\x30", b"\x12"):
            with self.subTest(data=data), self.assertRaises(ValueError):
                rt.decode_packed(data, pic)
        with self.assertRaises(ValueError):
            rt.decode_packed(b"\x91\x2c", rt.parse_pic("S9(2)", "COMP-3"))
        with self.assertRaises((TypeError, ValueError)):
            rt.encode_packed(1.2, pic)

    def test_record_codec_roundtrip_and_exact_width(self):
        codec = rt.RecordCodec([
            {"name": "CODE", "pic": "X(3)", "usage": "DISPLAY", "offset": 0, "length": 3},
            {"name": "AMT", "pic": "S9(3)V99", "usage": "COMP-3", "offset": 3, "length": 3},
            {"name": "N", "pic": "9(2)", "usage": "DISPLAY", "offset": 6, "length": 2},
        ])
        raw = codec.encode({"CODE": "A", "AMT": Decimal("-12.34"), "N": Decimal(7)})
        self.assertEqual(raw, b"A  " + bytes.fromhex("01234d") + b"07")
        self.assertEqual(codec.decode(raw), {"CODE": "A  ", "AMT": Decimal("-12.34"), "N": Decimal(7)})
        for invalid in (raw[:-1], raw + b"x", raw[:-2] + b"xx"):
            with self.assertRaises(ValueError):
                codec.decode(invalid)
        with self.assertRaises(ValueError):
            rt.RecordCodec([{"name": "N", "pic": "S9(2)", "offset": 0, "length": 2}])

    def test_fixed_occurs_codec(self):
        codec = rt.RecordCodec([{"name": "C", "pic": "X(2)", "offset": 0, "length": 6, "occurs": 3}])
        self.assertEqual(codec.encode({"C": ["A", "BC", "DEF"]}), b"A BCDE")
        self.assertEqual(codec.decode(b"A BCDE"), {"C": ["A ", "BC", "DE"]})

    def test_sequential_binary_io_status_and_partial_record(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory, "records.dat")
            with rt.SequentialFile(path, 3, "OUTPUT") as stream:
                stream.write(b"ABC")
                stream.write(b"DEF")
                self.assertEqual(stream.status, "00")
            self.assertEqual(stream.status, "00")
            with rt.SequentialFile(path, 3, "INPUT") as stream:
                self.assertEqual(stream.read(), b"ABC")
                self.assertEqual(stream.read(), b"DEF")
                self.assertIsNone(stream.read())
                self.assertEqual(stream.status, "10")
            path.write_bytes(b"AB")
            with rt.SequentialFile(path, 3, "INPUT") as stream:
                with self.assertRaises(ValueError):
                    stream.read()
                self.assertEqual(stream.status, "04")

    def test_public_generated_code_api(self):
        import cobol_rt
        self.assertIs(cobol_rt.assign_decimal, rt.assign_decimal)
        self.assertIs(cobol_rt.RecordCodec, rt.RecordCodec)
        self.assertIn("string(parts, current", cobol_rt.API_REFERENCE)
        self.assertIn("line_sequential=False", cobol_rt.API_REFERENCE)

    def test_layout_rejects_overlap_unknown_usage_and_wrong_occurs_size(self):
        for layout in (
            [{"name": "A", "pic": "X(2)", "offset": 0},
             {"name": "B", "pic": "9", "offset": 1}],
            [{"name": "B", "pic": "9", "offset": 0, "usage": "COMP"}],
            [{"name": "B", "pic": "9", "offset": 0, "occurs": 2, "length": 3}],
        ):
            with self.subTest(layout=layout), self.assertRaises(ValueError):
                rt.RecordCodec(layout)

    def test_sequential_error_statuses_and_extend(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory, "missing")
            stream = rt.SequentialFile(path, 2)
            with self.assertRaises(FileNotFoundError):
                stream.open()
            self.assertEqual(stream.status, "35")
            with self.assertRaises(ValueError):
                stream.read()
            self.assertEqual(stream.status, "47")
            with rt.SequentialFile(path, 2, "OUTPUT") as out:
                with self.assertRaises(ValueError):
                    out.write(b"X")
                self.assertEqual(out.status, "44")
                out.write(b"AB")
            with rt.SequentialFile(path, 2, "EXTEND") as out:
                out.write(b"CD")
            self.assertEqual(path.read_bytes(), b"ABCD")

    def test_packed_rejects_all_invalid_digit_and_sign_nibbles(self):
        for digit in range(10, 16):
            with self.subTest(digit=digit), self.assertRaises(ValueError):
                rt.decode_packed(bytes([digit * 16 + 1, 0x2C]), "S999")
        for sign in range(16):
            if sign not in {12, 13, 15}:
                with self.subTest(sign=sign), self.assertRaises(ValueError):
                    rt.decode_packed(bytes([0x12, 0x30 + sign]), "S999")
        with self.assertRaises(ValueError):
            rt.decode_packed(bytes.fromhex("123d"), "999")

    def test_explicit_overlay_codec_validates_alias_bytes(self):
        codec = rt.RecordCodec([
            {"name": "TEXT", "pic": "XXXX", "offset": 0, "length": 4},
            {"name": "NUMBER", "pic": "9999", "offset": 0, "length": 4, "redefines": "TEXT"},
        ])
        self.assertEqual(codec.decode(b"1234"), {"TEXT": "1234", "NUMBER": Decimal(1234)})
        self.assertEqual(codec.encode({"TEXT": "1234"}), b"1234")
        self.assertEqual(codec.encode({"NUMBER": 1234}), b"1234")
        with self.assertRaises(ValueError):
            codec.encode({"TEXT": "1234", "NUMBER": 5678})

    def test_line_sequential_padding_trimming_crlf_and_long_record_rejection(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory, "lines")
            with rt.SequentialFile(path, 4, "OUTPUT", line_sequential=True) as stream:
                stream.write(b"A   ")
                stream.write(b"    ")
            self.assertEqual(path.read_bytes(), b"A\n\n")
            path.write_bytes(b"AB\r\nC\nD")
            with rt.SequentialFile(path, 4, line_sequential=True) as stream:
                self.assertEqual([stream.read(), stream.read(), stream.read(), stream.read()],
                                 [b"AB  ", b"C   ", b"D   ", None])
            path.write_bytes(b"TOO LONG\n")
            with rt.SequentialFile(path, 4, line_sequential=True) as stream:
                with self.assertRaises(ValueError):
                    stream.read()
                self.assertEqual(stream.status, "04")

    def test_signed_fixed_edited_record_codec(self):
        codec = rt.RecordCodec([{"name": "OUT", "pic": "+999.99", "offset": 0, "length": 7}])
        self.assertEqual(codec.encode({"OUT": Decimal("-1.25")}), b"-001.25")
        self.assertEqual(codec.decode(b"-001.25"), {"OUT": "-001.25"})
        with self.assertRaises(ValueError):
            codec.decode(b"x001.25")
