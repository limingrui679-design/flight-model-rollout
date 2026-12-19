"""Exercise the shared BTS reader without making network calls."""

import hashlib
import io
import unittest
from http.client import IncompleteRead
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import call, patch
from urllib.error import HTTPError

import experiment as reader


def response(body, length=None):
    stream = io.BytesIO(body)
    stream.headers = {} if length is None else {"Content-Length": str(length)}
    return stream


class DownloadTest(unittest.TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.cache = Path(folder.name)
        self.file = self.cache / "4.zip"
        self.payload = b"flight" * 200_000
        signature = hashlib.sha256(self.payload).hexdigest()
        self.start(patch.dict(reader.DIGEST, {4: signature}))
        self.fetch = self.start(patch.object(reader, "urlopen"))
        self.sleep = self.start(patch.object(reader, "sleep"))

    def start(self, patcher):
        self.addCleanup(patcher.stop)
        return patcher.start()

    def test_retry_from_zero_then_use_cache_offline(self):
        self.fetch.side_effect = [
            IncompleteRead(b"first", 12),
            response(b"partial", len(self.payload)),
            HTTPError("", 503, "", None, None),
            response(self.payload, len(self.payload)),
        ]
        self.assertEqual(reader.archive(4, self.cache), self.payload)
        self.assertEqual(self.sleep.call_args_list, [call(1), call(2), call(4)])
        self.assertEqual(list(self.cache.iterdir()), [self.file])
        self.assertEqual(reader.archive(4, self.cache), self.payload)
        self.assertEqual(self.fetch.call_count, 4)

    def test_timeout_limit_leaves_no_partial_file(self):
        self.fetch.side_effect = TimeoutError()
        with self.assertRaises(TimeoutError):
            reader.archive(4, self.cache)
        self.assertEqual(self.fetch.call_count, 4)
        self.assertEqual(self.sleep.call_count, 3)
        self.assertFalse(list(self.cache.iterdir()))

    def test_no_retry_for_permanent_error_or_wrong_digest(self):
        self.fetch.side_effect = [HTTPError("", 404, "", None, None), response(b"new")]
        with self.assertRaises(HTTPError):
            reader.archive(4, self.cache)
        with self.assertRaisesRegex(ValueError, "source changed"):
            reader.archive(4, self.cache)
        self.sleep.assert_not_called()
        self.assertFalse(list(self.cache.iterdir()))

    def test_invalid_cache_is_preserved(self):
        self.file.write_bytes(b"other archive")
        with self.assertRaisesRegex(ValueError, "source changed"):
            reader.archive(4, self.cache)
        self.fetch.assert_not_called()
        self.assertEqual(self.file.read_bytes(), b"other archive")

    def test_atomic_publication_failure_cleans_staging_file(self):
        self.fetch.return_value = response(self.payload)
        with patch.object(Path, "replace", side_effect=OSError("no space")):
            with self.assertRaisesRegex(OSError, "no space"):
                reader.archive(4, self.cache)
        self.assertFalse(list(self.cache.iterdir()))
        self.sleep.assert_not_called()

    def test_uncached_download_without_content_length(self):
        self.fetch.side_effect = [ConnectionResetError(), response(self.payload)]
        self.assertEqual(reader.archive(4, None), self.payload)
        self.assertEqual(self.fetch.call_count, 2)


if __name__ == "__main__":
    unittest.main()
