import json
import unittest
from unittest.mock import patch

from grounded import jev


class FakeResponse:
    status = 200

    def __init__(self, payload):
        self.payload = json.dumps(payload).encode()

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return None

    def read(self):
        return self.payload


def response(verdict="supported", evidence="sentence_0", confidence=0.91):
    return {
        "model": "jev-1.14.0",
        "answers": {
            "claim_0_verdict": {"type": "choice", "choice": verdict, "confidence": confidence},
            "claim_0_evidence": {"type": "choice", "choice": evidence, "confidence": 0.8},
        },
        "usage": {"input_tokens": 123, "output_tokens": 20},
    }


class JevTests(unittest.TestCase):
    def test_batches_questions_and_preserves_verbatim_evidence(self):
        captured = {}

        class Opener:
            def open(self, request, timeout):
                captured["request"] = request
                captured["timeout"] = timeout
                captured["payload"] = json.loads(request.data)
                return FakeResponse(response())

        with (
            patch.object(jev, "jev_key", return_value="secret"),
            patch.object(jev, "build_opener", return_value=Opener()),
        ):
            result, usage = jev.verify(["Must retain  verbatim. "], ["Retain it."])
        self.assertEqual(result[0]["evidence"], "Must retain  verbatim. ")
        self.assertEqual(result[0]["verdict"], "supported")
        self.assertEqual(result[0]["confidence"], 0.91)
        self.assertEqual(usage, {"model": "jev-1.14.0", "input_tokens": 123})
        self.assertEqual(len(captured["payload"]["questions"]), 2)
        self.assertEqual(
            captured["payload"]["state"],
            "Policy sentences (verbatim):\nSentence 0: Must retain  verbatim. \n\nClaims to check:\nClaim 0: Retain it.",
        )
        self.assertEqual(
            captured["payload"]["questions"]["claim_0_evidence"]["criteria"]["sentence_0"],
            "Policy sentence 0",
        )
        self.assertEqual(captured["request"].full_url, "https://api.typesafe.ai/v1/systemone")
        self.assertEqual(captured["request"].get_header("Authorization"), "Bearer secret")

    def test_verdict_without_evidence_returns_none(self):
        with (
            patch.object(jev, "jev_key", return_value="secret"),
            patch.object(
                jev,
                "build_opener",
                return_value=type(
                    "O", (), {"open": lambda *a, **k: FakeResponse(response("unsupported", "none"))}
                )(),
            ),
        ):
            result, _ = jev.verify([], ["No support."])
        self.assertEqual(result[0]["evidence"], None)
        self.assertEqual(result[0]["verdict"], "unsupported")

    def test_missing_key_fails_before_network(self):
        with (
            patch.object(jev, "jev_key", return_value=None),
            patch.object(jev, "build_opener") as opener,
        ):
            with self.assertRaisesRegex(RuntimeError, "TYPESAFE_API_KEY"):
                jev.verify([], ["Claim"])
            opener.assert_not_called()

    def test_empty_claims_do_not_call_network(self):
        with patch.object(jev, "build_opener") as opener:
            self.assertEqual(jev.verify([], []), ([], {"model": "jev-1.14.0", "input_tokens": 0}))
            opener.assert_not_called()

    def test_missing_evidence_downgrades_supported_verdict(self):
        with (
            patch.object(jev, "jev_key", return_value="secret"),
            patch.object(
                jev,
                "build_opener",
                return_value=type(
                    "O", (), {"open": lambda *a, **k: FakeResponse(response("supported", "none"))}
                )(),
            ),
        ):
            result, _ = jev.verify([], ["Claim"])
        self.assertEqual(result[0]["verdict"], "unsupported")
        self.assertIsNone(result[0]["evidence"])

    def test_malformed_response_is_safely_rejected(self):
        with (
            patch.object(jev, "jev_key", return_value="secret"),
            patch.object(
                jev,
                "build_opener",
                return_value=type("O", (), {"open": lambda *a, **k: FakeResponse({"model": "x"})})(),
            ),
            self.assertRaisesRegex(RuntimeError, "malformed response"),
        ):
            jev.verify([], ["Claim"])

    def test_invalid_evidence_index_is_rejected(self):
        with (
            patch.object(jev, "jev_key", return_value="secret"),
            patch.object(
                jev,
                "build_opener",
                return_value=type(
                    "O", (), {"open": lambda *a, **k: FakeResponse(response("supported", "sentence_2"))}
                )(),
            ),
            self.assertRaisesRegex(RuntimeError, "malformed response"),
        ):
            jev.verify(["Only one."], ["Claim"])


if __name__ == "__main__":
    unittest.main()
