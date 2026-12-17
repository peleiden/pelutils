import traceback as tb
from collections.abc import Generator, Iterable
from contextlib import contextmanager
from datetime import UTC, datetime, tzinfo
from enum import IntEnum
from pathlib import Path
from typing import Any

from typing_extensions import override

from pelutils.misc import OS, UnsupportedOS, git_repo_info

from ._rich_string import RichString
from ._rotate import LogFileRotater


class LogLevels(IntEnum):
    """Logging levels by priority."""

    SECTION = 5
    CRITICAL = 4
    ERROR = 3
    WARNING = 2
    INFO = 1
    DEBUG = 0


# https://rich.readthedocs.io/en/stable/appendix/colors.html
TIMESTAMP_COLOR = "#72b9e0"
LEVEL_FORMAT = {
    LogLevels.SECTION: "bright_yellow",
    LogLevels.CRITICAL: "red1",
    LogLevels.ERROR: "red3",
    LogLevels.WARNING: "gold3",
    LogLevels.INFO: "chartreuse3",
    LogLevels.DEBUG: "deep_sky_blue1",
}


class LoggingException(RuntimeError):  # noqa: N818
    """Raised on logging-related errors."""


class Logger:
    """A simple logger which creates a log file and pushes strings both to stdout and the log file. See ``configure`` for usage details.

    Main features include automatically logging errors with the stacktrace (see ``Logger.log_errors``),
    collecting logs for multiprocessing (see ``Logger.collect``), and colourful prints.
    """

    _maxlen = max(len(level.name) for level in LogLevels)
    _spacing = 4 * " "

    def __init__(self):
        self._is_configured = False
        self._collect = False
        self._collected_log: list[RichString] = list()
        self._collected_print: list[RichString] = list()
        # Last element of the stack determines the minimum level at which logs are produced
        # By default, all logs are produced
        # None completely disables logging
        self._log_level_stack: list[LogLevels | None] = [LogLevels.DEBUG]

    def configure(  # noqa: PLR0913
        self,
        fpath: str | Path | None,
        *,
        default_separator: str = "\n",
        append: bool = False,
        print_level: LogLevels | None = LogLevels.INFO,
        rotation: str | None = None,
        delete_after: str | None = None,
        timezone: tzinfo | None = None,
    ):
        r"""Configure a logfile. This method must be called before a Logger can be used.

        A Logger can be reconfigured at any time, so long as it is not collecting.

        Parameters
        ----------
        fpath : str | Path | None
            Path to logfile. Missing directories are created. If None, no file is created, and the logger is more like an advanced `print`.
        default_separator : str, optional
            Default separator when logging multiple strings in a single call, by default \n.
        append : bool, optional
            If True, existing log file(s) are appended to rather that overwritten, by default False.
        print_level : LogLevels | None, optional
            Highest level that will be printed. If None, nothing will be printed, by default LogLevels.INFO.
        rotation : str | None, optional
            When to start a new log file: after a time, e.g. "day", "7 days" or "12h", or a size, e.g. "1 GB".
            Time units are year (y), month, day (d) and hour (h), case-insensitive, optionally plural.
            Size units are GB, MB and kB, case-sensitive. Time-rotated files are named by the start of their period,
            and periods lie on a fixed grid, e.g. "7 days" starts on Mondays and "3 months" on quarters.
            None for no rotation, by default None.
        delete_after : str | None, optional
            Delete old rotated log files beyond this limit, in the same format as ``rotation`` but not necessarily
            the same unit. A size limits the total size of all log files, deleting the oldest first. With size rotation,
            the current file counts as its full rotation size; with time rotation, it may grow past the limit until the next rotation.
            A time deletes files whose newest entry is older than that. The current log file and files not written by
            this rotation, e.g. after changing the rotation period, are never deleted.
            Checked when configuring and at each rotation. Requires ``rotation``. None to keep all files, by default None.
        timezone : tzinfo | None, optional
            Timezone used for timestamps and time-based rotation, e.g. ``datetime.UTC`` or ``zoneinfo.ZoneInfo("Europe/Copenhagen")``.
            If None, local time is used, by default None. Timestamps always include the UTC offset.
            Changing the timezone between runs that rotate into the same files is undefined behaviour.

        Returns
        -------
        Logger
            self is returned to allow for chaining when creating a Logger instance (`log = Logger().configure(...)`).
        """
        if self._collect:
            raise LoggingException("Logger cannot be reconfigured while collecting")
        if delete_after is not None and rotation is None:
            raise ValueError("delete_after requires rotation")

        # Create logfile
        if fpath is not None:
            self._rotater = LogFileRotater(rotation, Path(fpath), timezone, delete_after)  # pyright: ignore[reportUninitializedInstanceVariable]
            self._rotater.base_file.parent.mkdir(parents=True, exist_ok=True)
            # Create file if it doesn't exist
            with self._rotater.resolve_logfile(0).open("a" if append else "w", encoding="utf-8"):
                pass
            self._rotater.delete_old_files()
        else:
            self._rotater = None

        self._default_sep = default_separator  # pyright: ignore[reportUninitializedInstanceVariable]
        self._print_level = print_level if print_level is not None else max(LogLevels) + 1  # pyright: ignore[reportUninitializedInstanceVariable]
        self._timezone = timezone  # pyright: ignore[reportUninitializedInstanceVariable]
        self._is_configured = True

        return self

    @property
    def is_configured(self) -> bool:
        """Check if the logging instance has been configured. If not, use `.configure(...)`."""
        return self._is_configured

    @property
    def _current_log_level(self) -> LogLevels | None:
        return self._log_level_stack[-1]

    @contextmanager
    def level(self, level: LogLevels):
        """Log only at given level and above. Used as a context block."""
        if self._current_log_level is None:
            yield
        else:
            self._log_level_stack.append(max(level, self._current_log_level))
            yield
            self._log_level_stack.pop()

    @property
    @contextmanager
    def no_log(self):
        """Disable logging inside a context block."""
        self._log_level_stack.append(None)
        yield
        self._log_level_stack.pop()

    @property
    @contextmanager
    def log_errors(self):
        """Use in a `with` block. Any errors thrown within the block are logged with the full stacktrace."""
        try:
            yield
        except BaseException as e:
            log_stacktrace = True
            if isinstance(e, SystemExit) and e.code == 0:
                log_stacktrace = False
            if log_stacktrace:
                self.log_with_stacktrace(e, level=LogLevels.CRITICAL)
            raise

    def _write_to_log(self, content: str | RichString):
        if self._rotater is not None:
            content_b = f"{content}\n".encode()
            with self._rotater.resolve_logfile(len(content_b)).open("ab") as f:
                f.write(content_b)

    @staticmethod
    def _format(s: str, format: str) -> str:
        return f"[{format}]{s}[/]"

    def _log(
        self,
        *tolog: Any,  # pyright: ignore[reportExplicitAny]
        level: LogLevels = LogLevels.INFO,
        with_info: bool = True,
        sep: str | None = None,
        with_print: bool | None = None,
    ):
        """Log given strings.

        Parameters
        ----------
        level : LogLevels, optional
            Level (or severity) at which to log, by default LogLevels.INFO.
        with_info : bool, optional
            Include timestamp and severity information, by default True.
        sep : str | None, optional
            String separator. If None, use default_separator from .configure is used, by default None.
        with_print : bool | None, optional
            If given, force enable/disable printing, otherwise determined by the log level, by default None.
        """
        if not self._is_configured:
            raise LoggingException("Logger has not been configured. Create a new logger with log = Logger().configure(...)")
        if self._current_log_level is None or self._current_log_level > level:
            return
        sep = sep or self._default_sep
        with_print = level >= self._print_level if with_print is None else with_print
        time = datetime.now(UTC).astimezone(self._timezone).isoformat(sep=" ", timespec="milliseconds")
        str_tolog = sep.join([str(x) for x in tolog])
        time_spaces = len(time) * " "
        level_format = level.name + (self._maxlen - len(level.name)) * " "
        space = self._spacing + self._maxlen * " " + self._spacing + " "
        logs = str_tolog.split("\n")
        rs = RichString()
        if with_info and len(str_tolog) > 0:
            rs.add_string(
                f"{time}{self._spacing}{level_format}{self._spacing} ",
                self._format(time, TIMESTAMP_COLOR) + self._spacing + self._format(level_format, LEVEL_FORMAT[level]) + self._spacing + " ",
            )
            rs.add_string(logs[0].rstrip())
        else:
            rs.add_string(f"{time_spaces}{space}{logs[0]}".rstrip())
        for i in range(1, len(logs)):
            s = f"\n{time_spaces}{space}{logs[i]}".rstrip()
            rs.add_string(s if s.strip() else "\n")
        if not self._collect:
            self._write_to_log(rs)
            if with_print:
                rs.print()
        else:
            self._collected_log.append(rs)
            if with_print:
                self._collected_print.append(rs)

    def log_with_stacktrace(self, error: BaseException, level: LogLevels = LogLevels.ERROR, with_print: bool = False):
        """Log an exception along with the full stacktrace."""
        self._log(
            f"{type(error)} was thrown with the following stacktrace:",
            tb.format_exc(),
            level=level,
            sep="\n",
            with_print=with_print,
        )

    def _input(self, prompt: str) -> str:
        self.info(f'Prompt: "{prompt}"', with_print=False)
        response = input(prompt)
        self.info(f'Input:  "{response}"', with_print=False)
        return response

    def input(self, prompt: str | Iterable[str] = "") -> str | Generator[str]:
        """Get user input and log both prompt an input.

        If prompt is an iterable, a generator of user inputs will be returned.
        """
        self._log("Waiting for user input", with_print=False)
        if isinstance(prompt, str):
            return self._input(prompt)
        else:
            return (self._input(p) for p in prompt)

    def log_repo(self, path: str | Path | None = None, level: LogLevels = LogLevels.DEBUG):
        """Niceness method for logging the git repo that the code is run in (default), or the git repo in a specified directory."""
        repo, commit = git_repo_info(path)
        if repo is not None:
            self._log(
                f"Executing in repository: {repo}",
                f"Commit: {commit}",
                level=level,
            )
        else:
            self.debug("Unable to find repository that code was executed in")

    def _reset_collected(self):
        self._collected_log = list()
        self._collected_print = list()

    def _set_collect_mode(self, collect: bool):
        self._collect = collect
        if not collect:
            self._reset_collected()

    def _log_collected(self):
        if self._collected_log:
            logs = "\n".join(str(log) for log in self._collected_log)
            self._write_to_log(logs)
        if self._collected_print:
            RichString.multiprint(self._collected_print)

    @contextmanager
    def collect(self):
        """Use with a with block to perform all logs within the block at once."""
        if OS.is_windows:
            # Having multiple threads or processes write to the same file is not
            # safe on Windows unlike on Linux or Mac, in the way that log.collect
            # is usually used. See https://stackoverflow.com/a/25924980.
            raise UnsupportedOS("Log collecting is not supported on windows")
        self._set_collect_mode(True)
        yield
        self._log_collected()
        self._set_collect_mode(False)

    def section(self, *tolog: Any, with_info: bool = True, sep: str | None = None, with_print: bool | None = None, newline: bool = True):  # pyright: ignore[reportExplicitAny]
        """Log at SECTION level. See ``__call__`` for argument descriptions."""
        if newline:
            self._log("")
        self._log(*tolog, with_info=with_info, sep=sep, with_print=with_print, level=LogLevels.SECTION)

    def critical(self, *tolog: Any, with_info: bool = True, sep: str | None = None, with_print: bool | None = None):  # pyright: ignore[reportExplicitAny]
        """Log at CRITICAL level. See ``__call__`` for argument descriptions."""
        self._log(*tolog, with_info=with_info, sep=sep, with_print=with_print, level=LogLevels.CRITICAL)

    def error(self, *tolog: Any, with_info: bool = True, sep: str | None = None, with_print: bool | None = None):  # pyright: ignore[reportExplicitAny]
        """Log at ERROR level. See ``__call__`` for argument descriptions."""
        self._log(*tolog, with_info=with_info, sep=sep, with_print=with_print, level=LogLevels.ERROR)

    def warning(self, *tolog: Any, with_info: bool = True, sep: str | None = None, with_print: bool | None = None):  # pyright: ignore[reportExplicitAny]
        """Log at WARNING level. See ``__call__`` for argument descriptions."""
        self._log(*tolog, with_info=with_info, sep=sep, with_print=with_print, level=LogLevels.WARNING)

    def info(self, *tolog: Any, with_info: bool = True, sep: str | None = None, with_print: bool | None = None):  # pyright: ignore[reportExplicitAny]
        """Log at INFO level. See ``__call__`` for argument descriptions."""
        self._log(*tolog, with_info=with_info, sep=sep, with_print=with_print, level=LogLevels.INFO)

    def debug(self, *tolog: Any, with_info: bool = True, sep: str | None = None, with_print: bool | None = None):  # pyright: ignore[reportExplicitAny]
        """Log at DEBUG level. See ``__call__`` for argument descriptions."""
        self._log(*tolog, with_info=with_info, sep=sep, with_print=with_print, level=LogLevels.DEBUG)

    def __call__(
        self,
        *tolog: Any,  # pyright: ignore[reportExplicitAny]
        level: LogLevels = LogLevels.INFO,
        with_info: bool = True,
        sep: str | None = None,
        with_print: bool | None = None,
    ):
        """Shorthand for specific logging methods where level is specified as an argument.

        Parameters
        ----------
        level : LogLevels, optional
            Level (or severity) at which to log, by default LogLevels.INFO.
        with_info : bool, optional
            Include timestamp and severity information, by default True.
        sep : str | None, optional
            String separator. If None, use default_separator from .configure is used, by default None.
        with_print : bool | None, optional
            If given, force enable/disable printing, otherwise determined by the log level, by default None.
        """
        self._log(*tolog, level=level, with_info=with_info, sep=sep, with_print=with_print)

    @override
    def __repr__(self) -> str:
        fpath = self._rotater.base_file if self._rotater is not None else None
        print_level = self._print_level.name if isinstance(self._print_level, LogLevels) else f"{self._print_level}"
        return f"{self.__class__.__name__}(fpath={fpath}, print_level={print_level})"


log = Logger()
"""A convenient global logging instance good enough for most projects."""
