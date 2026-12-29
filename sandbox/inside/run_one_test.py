"""Runs inside the container: run exactly one pytest test and print a structured report.

Standalone on purpose, and written for old Python versions, because it runs with the
project's own Python and pytest. The report is one line on standard output, marked with a
token chosen for this run. The host decides what the report means.
"""

import json
import os
import sys


def main(token, source, test_id, *options):
    os.chdir(source)
    sys.path.insert(0, source)
    import pytest

    report = {"collected": [], "phases": [], "pytest": pytest.__version__}

    class Recorder:
        def pytest_collection_finish(self, session):
            report["collected"] = [item.nodeid for item in session.items]

        @pytest.hookimpl(hookwrapper=True)
        def pytest_runtest_makereport(self, item, call):
            result = (yield).get_result()
            phase = {"when": call.when, "outcome": result.outcome, "seconds": result.duration}
            if call.excinfo is not None:
                error = call.excinfo.value
                phase["exception"] = type(error).__name__
                phase["message"] = str(error)[:500]
                phase["assertion"] = isinstance(error, (AssertionError, pytest.fail.Exception))
            report["phases"].append(phase)

    arguments = ["-p", "no:cacheprovider", "--rootdir", source] + list(options) + [test_id]
    report["exit"] = int(pytest.main(arguments, plugins=[Recorder()]))
    sys.__stdout__.write("\nDIFFWITNESS-REPORT %s %s\n" % (token, json.dumps(report)))
    sys.__stdout__.flush()
    sys.stderr.flush()
    # Leave at once. Some projects' plugins leave threads running, which would keep a
    # finished test alive until the time limit and record it as a timeout.
    os._exit(report["exit"])


if __name__ == "__main__":
    main(*sys.argv[1:])
