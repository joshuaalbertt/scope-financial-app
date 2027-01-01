"""Validate real response bodies against the public document, without printing payloads."""

import re
from collections import Counter
from threading import Lock

from jsonschema import Draft202012Validator
from starlette.routing import compile_path


class Contract:
    def __init__(self, spec):
        self.operations = {}
        self.patterns = []
        self.validators = {}
        self.hits = Counter()
        self.lock = Lock()
        for path, methods in spec["paths"].items():
            self.patterns.append((compile_path(path)[0], path))
            for method, operation in methods.items():
                key = (method.upper(), path)
                self.operations[key] = operation
                for status, response in operation["responses"].items():
                    for media, content in response["content"].items():
                        schema = content["schema"]
                        assert schema, key
                        self.validators[key, int(status), media] = Draft202012Validator(
                            {"components": spec["components"], **schema}
                        )

    def check(self, response):
        req = response.request
        if not req.url.path.startswith("/api/v1/"):
            return
        path = next(
            p
            for pattern, p in self.patterns
            if (req.method, p) in self.operations and pattern.fullmatch(req.url.path)
        )
        key = (req.method, path)
        status = response.status_code
        media = response.headers["content-type"].split(";")[0]
        validator = self.validators[key, status, media]
        assert response.headers["Cache-Control"] == "no-store"
        request_id = response.headers["X-Request-ID"]
        assert re.fullmatch("[0-9a-f]{32}", request_id)
        response.read()
        if media == "image/jpeg":
            assert response.content.startswith(b"\xff\xd8")
        else:
            body = response.json() if media == "application/json" else response.text
            violation = next(validator.iter_errors(body), None)
            if violation:
                raise AssertionError((key, status, list(violation.path), violation.validator))
            if status >= 400:
                assert body["request_id"] == request_id
        with self.lock:
            self.hits[key, status] += 1

    def coverage(self):
        successes = {key for key, status in self.hits if 200 <= status < 300}
        return len(successes), self.operations.keys() - successes
