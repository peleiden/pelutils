import multiprocessing as mp
import os
import re
from datetime import timedelta, timezone
from itertools import chain, pairwise, permutations
from pathlib import Path

import pytest
from freezegun import freeze_time

import pelutils.misc._git as pelutils_git
from pelutils.logging import Logger, LoggingException, LogLevels, log
from pelutils.misc import OS, UnsupportedOS
from pelutils.tests import UnitTestCollection


def _collect_test_fn(args: tuple[Logger, bool]):
    logger, do_fail = args
    with logger.collect():
        logger(f"log 1 from {mp.current_process()._identity}")
        logger(f"log 2 from {mp.current_process()._identity}")
        if do_fail:
            raise RuntimeError
        logger(f"log 3 from {mp.current_process()._identity}")


class TestLogger(UnitTestCollection):
    def setup_class(self):
        super().setup_class()
        self.logfile = Path(self.test_dir) / "test_logging.log"
        assert not log.is_configured
        log.configure(
            self.logfile,
            print_level=LogLevels.DEBUG,
        )
        assert log.is_configured

    def get_last_line(self) -> str:
        with open(self.logfile) as fh:
            return next(line for line in fh.readlines()[::-1] if line.strip())

    def test_input(self, monkeypatch: pytest.MonkeyPatch):
        words = "Lorem ipsum dolor sit amet, consectetur adipiscing elit".split()
        # Generate some test queries and responses
        all_combs = list(permutations(words, 3))
        num_tests = len(all_combs) // 2
        queries = [" ".join(x) for x in all_combs[:num_tests]]
        inputs = [" ".join(x) for x in all_combs[-num_tests:]]
        # Remove log file, so all lines can be predictably read
        os.remove(self.logfile)
        for q, i in zip(queries, inputs, strict=True):
            monkeypatch.setattr("builtins.input", lambda _: i)  # noqa: B023
            assert log.input(q) == i
        input_generator = log.input(queries)
        for i in inputs:
            monkeypatch.setattr("builtins.input", lambda _: i)  # noqa: B023
            assert next(input_generator) == i  # ty: ignore[invalid-argument-type]
        # Test that each query and input has been written twice to the logfile
        with open(self.logfile) as lf:
            for q, i in zip(queries, inputs, strict=True):
                next(lf)  # This lines declares that the logger is awaiting user input
                assert q in next(lf)
                assert i in next(lf)
            next(lf)
            for q, i in zip(queries, inputs, strict=True):
                assert q in next(lf)
                assert i in next(lf)

    def test_log_levels(self, capfd: pytest.CaptureFixture):
        test_str = "What LUKE? DaLUKE!"
        for level in LogLevels:
            with log.level(level):
                assert log._current_log_level == level
                with log.no_log:
                    assert log._current_log_level is None
                assert log._current_log_level == level
                log.error(test_str)
            with open(self.logfile) as lf:
                lines = lf.readlines()
                last_line = lines[-1] if lines else ""
            out, err = capfd.readouterr()
            if LogLevels.ERROR >= level:
                assert "ERROR" in last_line and test_str in last_line
                assert test_str in out and not err
            else:
                assert not out and not err

    def test_no_log(self, capfd: pytest.CaptureFixture):
        test_str = "lev med det"
        with log.no_log:
            for level in LogLevels:
                log(test_str, level=level)
                out, err = capfd.readouterr()
                assert not out and not err
                with log.level(level):
                    assert log._current_log_level is None

    def test_level_methods(self, capfd: pytest.CaptureFixture):
        methods = log.debug, log.info, log.warning, log.error, log.critical, log.section
        for method, level in zip(methods, sorted(LogLevels), strict=True):
            method("Bulbasaur is underrated")
            stdout, _ = capfd.readouterr()
            assert level.name in stdout

    def test_log_commit(self, capfd: pytest.CaptureFixture):
        """Tests are assumed to be run from within the
        pelutils git repository root or above. If not, this test will fail.
        """
        log.log_repo()
        stdout, _ = capfd.readouterr()
        if ".git" in os.listdir():
            assert re.search(r"\b[0-9a-f]{40}\b", stdout)
            assert "Unable" not in stdout
        else:
            assert re.search(r"\b[0-9a-f]{40}\b", stdout) is None
            assert "Unable" in stdout

        git = pelutils_git.git
        pelutils_git.git = None
        log.log_repo()
        stdout, _ = capfd.readouterr()
        assert re.search(r"\b[0-9a-f]{40}\b", stdout) is None
        assert "Unable" in stdout
        pelutils_git.git = git

    @pytest.mark.skipif(OS.is_windows, reason="Log collection is not supported on Windows")
    def test_collect(self):
        reps = 1000
        # Clear log file
        os.remove(self.logfile)
        # Test that logs do not get messed up
        with mp.Pool(mp.cpu_count()) as p:
            p.map(_collect_test_fn, reps * [(log, False)])
        with open(self.logfile) as lf:
            lines = lf.readlines()
        # _collect_test_fn logs out three lines
        assert len(lines) == 3 * reps
        for i, line in enumerate(lines):
            assert f"log {i % 3 + 1}" in line

        logfile = self.test_dir / "collect.log"
        logger = Logger().configure(self.test_dir / "collect.log")
        with logger.collect():
            logger("1234")
            assert logfile.read_text() == ""
            logger("1234")
            assert logfile.read_text() == ""
        assert logfile.read_text().count("1234") == 2

    @pytest.mark.skipif(OS.is_windows, reason="Log collection is not supported on Windows")
    def test_collect_with_errors(self):
        reps = 1000
        # Clear log file
        os.remove(self.logfile)
        # Test that logs do not get messed up
        with mp.Pool(mp.cpu_count()) as p:
            args = reps * [(log, False)]
            args[reps // 2] = (log, True)
            with pytest.raises(RuntimeError):
                p.map(_collect_test_fn, args)
        with open(self.logfile) as lf:
            lines = lf.readlines()
        # _collect_test_fn logs out three lines but one function has a log less
        assert 0 < len(lines) < 3 * reps
        for prevline, newline in pairwise(lines):
            if "log 1" in newline:
                assert "log 2" in prevline or "log 3" in prevline
            elif "log 2" in newline:
                assert "log 1" in prevline
            elif "log 3" in newline:
                assert "log 2" in prevline
            else:
                raise RuntimeError(f"'log i' not found in '{newline!r}'")

    @pytest.mark.skipif(OS.is_windows, reason="Log collection is not supported on Windows")
    def test_collect_with_other_logger(self):
        reps = 1000
        logfile = os.path.join(self.test_dir, "test_logging2.log")
        log = Logger().configure(logfile, print_level=None)
        # Test that logs do not get messed up
        with mp.Pool() as p:
            p.map(_collect_test_fn, reps * [(log, False)])
        with open(logfile) as lf:
            lines = lf.readlines()
        # _collect_test_fn logs out three lines
        assert len(lines) == 3 * reps
        for i, line in enumerate(lines):
            assert f"log {i % 3 + 1}" in line

    @pytest.mark.skipif(not OS.is_windows, reason="Error should only be raised on Windows")
    def test_collect_error_on_windows(self):
        reps = 100
        with pytest.raises(UnsupportedOS), mp.Pool() as p:
            p.map(_collect_test_fn, reps * [(log, False)])

    def test_multiple_loggers(self, capfd: pytest.CaptureFixture):
        os.remove(self.logfile)
        logfile2 = os.path.join(self.test_dir, "test_logging2.log")
        log2 = Logger().configure(logfile2, print_level=None)
        logs = [("logger",), ("logger", "bogger"), ("logger", "bogger", "hogger")]
        for tolog in logs:
            log(*tolog)
            stdout, _ = capfd.readouterr()
            assert all(x in stdout for x in tolog)
            log2(*tolog)
            stdout, _ = capfd.readouterr()
            assert not stdout
        with open(self.logfile) as lf, open(logfile2) as lf2:
            logger_iter = chain(*logs)
            for line1, line2 in zip(lf, lf2, strict=True):
                log_item = next(logger_iter)
                assert log_item in line1 and log_item in line2

    def test_reconfiguration(self):
        log = Logger()
        logfile = os.path.join(self.test_dir, "test_logging2.log")
        with pytest.raises(LoggingException):
            log("This fails")

        log.configure(logfile)
        log("This does", "not fail")
        with open(logfile) as lf:
            lines = lf.readlines()
        assert "This does" in lines[0]
        assert "not fail" in lines[1]

        log.configure(logfile, default_separator=" ", append=True)
        log("This does", "not fail")
        with open(logfile) as lf:
            lines = lf.readlines()
        assert "This does not fail" in lines[2]

        with pytest.raises(UnsupportedOS if OS.is_windows else LoggingException):
            with log.collect():
                log.configure(logfile)

    def test_log_error(self):
        # Log some random stuff to make sure previous tests do not interfere
        log("Hello there")

        # First, test that errors are caught only when within log.log_errors context
        with pytest.raises(ZeroDivisionError):
            0 / 0  # noqa: B018
        assert ZeroDivisionError.__name__ not in self.get_last_line()

        with pytest.raises(ZeroDivisionError):
            with log.log_errors:
                0 / 0  # noqa: B018
        assert ZeroDivisionError.__name__ in self.get_last_line()

        # Then test that it also works with SystemExit when the exit code is zero
        with pytest.raises(SystemExit):
            with log.log_errors:
                raise SystemExit(0)
        assert SystemExit.__name__ not in self.get_last_line()

        with pytest.raises(SystemExit):
            with log.log_errors:
                raise SystemExit(1)
        assert SystemExit.__name__ in self.get_last_line()

    def test_log_with_stacktrace(self, capfd: pytest.CaptureFixture):
        msg = "sneaky"
        error = SyntaxError(msg)
        try:
            raise error
        except error.__class__ as e:
            log.log_with_stacktrace(e)
            assert e.__class__.__name__ in self.get_last_line()
            assert msg in self.get_last_line()
            stdout, stderr = capfd.readouterr()
            assert len(stdout) == 0
            assert len(stderr) == 0

            log.log_with_stacktrace(e, with_print=True)
            assert e.__class__.__name__ in self.get_last_line()
            assert msg in self.get_last_line()
            stdout, _ = capfd.readouterr()
            assert e.__class__.__name__ in stdout
            assert msg in stdout
            assert len(stderr) == 0

    def test_whitespace(self, capfd: pytest.CaptureFixture):
        string = "dQw4w9WgXcQ"
        printed_lines = list()
        logged_lines = list()

        log(string, string)
        stdout, _ = capfd.readouterr()

        printed_lines += (x for x in stdout.split("\n") if x)

        with open(self.logfile) as fh:
            lines = fh.readlines()
            logged_lines += lines[-2:]

        log(string, string, with_info=False)
        stdout, _ = capfd.readouterr()

        printed_lines += (x for x in stdout.split("\n") if x)

        with open(self.logfile) as fh:
            lines = fh.readlines()
            logged_lines += lines[-2:]

        for i in range(3):
            assert (
                printed_lines[i].index(string)
                == printed_lines[i + 1].index(string)
                == logged_lines[i].index(string)
                == logged_lines[i + 1].index(string)
            )

    def test_literal_rich_markup(self, capfd: pytest.CaptureFixture):
        message = "Cell: [...] [bold]literal[/bold]"
        logger = Logger().configure(None, print_level=LogLevels.DEBUG)

        logger.info(message, with_info=False)

        stdout, stderr = capfd.readouterr()
        assert message in stdout
        assert not stderr

    def test_timezone(self):
        log("Local time")
        assert re.match(r"\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}\.\d{3}[+-]\d{2}:\d{2} ", self.get_last_line())
        log.configure(self.logfile, timezone=timezone(timedelta(hours=5)))
        with freeze_time("2026-01-01 22:00:00"):
            log("Hello")
        assert self.get_last_line().startswith("2026-01-02 03:00:00.000+05:00")

    def test_repr(self):
        fpath = (self.test_dir / "joemama.log").expanduser().resolve()
        logger = Logger().configure(fpath, print_level=LogLevels.ERROR)
        assert f"fpath={fpath}" in repr(logger)
        assert f"print_level={logger._print_level.name}" in repr(logger)  # ty: ignore[missing-attribute]
