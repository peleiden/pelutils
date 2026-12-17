import calendar
import os
import re
import shutil
from datetime import datetime, timedelta, tzinfo
from pathlib import Path
from typing import ClassVar


class LogFileRotater:
    supported_time_units = ("year", "month", "day", "hour")
    supported_size_units = ("GB", "MB", "kB")
    _size_bytes: ClassVar[dict[str, int]] = {"GB": 10**9, "MB": 10**6, "kB": 10**3}
    _time_aliases: ClassVar[dict[str, str]] = {
        **{unit: unit for unit in supported_time_units},
        **{unit + "s": unit for unit in supported_time_units},
        "y": "year",
        "d": "day",
        "h": "hour",
    }
    # Format specifiers at https://docs.python.org/3/library/datetime.html#strftime-strptime-behavior
    _time_formats: ClassVar[dict[str, str]] = {"year": "%Y", "month": "%Y%m%d", "day": "%Y%m%d", "hour": "%Y%m%d_%H"}

    def __init__(
        self,
        rotate_cmd: str | None,
        base_file: Path,
        timezone: tzinfo | None = None,
        delete_after: str | None = None,
    ):
        self.rotate_cmd = rotate_cmd
        self.base_file = base_file.expanduser().resolve()
        self.value: int | None = None
        self.unit: str | None = None
        self.timezone = timezone
        if self.rotate_cmd is not None:
            self.rotate_cmd = self.rotate_cmd.strip()
            self.value, self.unit = self.parse_rotate_cmd(self.rotate_cmd)

        self.delete_value: int | None = None
        self.delete_unit: str | None = None
        if delete_after is not None:
            self.delete_value, self.delete_unit = self.parse_rotate_cmd(delete_after)
            if self.delete_unit in self.supported_time_units:
                try:
                    self._add(datetime.now(self.timezone), -self.delete_value, self.delete_unit)
                except (ValueError, OverflowError) as e:
                    raise ValueError(f'delete_after "{delete_after}" is too long') from e

        if self.is_size_constrained:
            assert self.value is not None and self.unit is not None
            self.max_file_size = self.value * self._size_bytes[self.unit]

        if self.is_time_constrained:
            # Current time is the start of the current time block
            try:
                self.current_time = self.get_current_time()
                # Next time is the start of the next file block at which point the log file will change
                self.next_time = self.get_next_time()
            except (ValueError, OverflowError) as e:
                raise ValueError(f'Rotation period "{self.rotate_cmd}" is too long') from e

        if self.base_file.is_dir():
            raise FileExistsError(f"Given log file {self.base_file} already exists and is a directory")

    @property
    def is_time_constrained(self) -> bool:
        return self.unit in self.supported_time_units

    @property
    def is_size_constrained(self) -> bool:
        return self.unit in self.supported_size_units

    @classmethod
    def parse_rotate_cmd(cls, rotate_cmd: str) -> tuple[int, str]:
        """Parse e.g. "day", "7 days", "7d" or "10 GB" into a positive quantity and a canonical unit."""
        match = re.fullmatch(r"([0-9]*)\s*([a-zA-Z]+)", rotate_cmd.strip())
        if match is None:
            raise ValueError(f'Invalid rotation "{rotate_cmd}". Expected an integer followed by a unit, e.g. "7 days" or "1 GB".')
        value_str, unit = match.groups()
        if unit.lower() in cls._time_aliases:
            unit = cls._time_aliases[unit.lower()]
        elif unit not in cls.supported_size_units or not value_str:
            raise ValueError(f'Invalid rotation "{rotate_cmd}". Supported units are year (y), month, day (d), hour (h), GB, MB and kB.')
        value = int(value_str or 1)
        if value <= 0:
            raise ValueError(f'Rotation quantity must be positive, not {value} in "{rotate_cmd}"')
        return value, unit

    def write(self, text: str, mode: str = "w", encoding: str = "utf-8"):
        if mode not in {"w", "a"}:
            raise ValueError(f'Write mode must be either write (w) or append (a), not "{mode}".')
        text_b = text.encode(encoding)
        file = self.resolve_logfile(len(text_b))
        file.parent.mkdir(parents=True, exist_ok=True)
        with file.open(f"{mode}b") as f:
            f.write(text_b)

    def rotate_size_constrained_files(self):
        assert self.is_size_constrained
        i = 0
        current_file = str(self.base_file)
        base_file_base, base_file_ext = os.path.splitext(current_file)
        new_file = f"{base_file_base}.{i}{base_file_ext}"
        shutil.move(current_file, current_file + ".tmp")
        while os.path.isfile(new_file):
            i += 1
            shutil.move(new_file, new_file + ".tmp")
            shutil.move(current_file + ".tmp", new_file)
            current_file = new_file
            new_file = f"{base_file_base}.{i}{base_file_ext}"
        shutil.move(current_file + ".tmp", new_file)

    @staticmethod
    def _add(time: datetime, value: int, unit: str) -> datetime:
        """Add a (possibly negative) number of calendar units to a time, clamping the day to the month's length."""
        if unit == "hour":
            return time + timedelta(hours=value)
        if unit == "day":
            return time + timedelta(days=value)
        year, month = divmod(time.year * 12 + time.month - 1 + value * (12 if unit == "year" else 1), 12)
        return time.replace(year=year, month=month + 1, day=min(time.day, calendar.monthrange(year, month + 1)[1]))

    def get_current_time(self) -> datetime:
        return self._block_start(datetime.now(self.timezone))

    def _block_start(self, now: datetime) -> datetime:
        """Start of the block containing a time. Blocks lie on a fixed grid, so restarts continue the same file."""
        assert self.value is not None
        n = self.value
        if self.unit == "year":
            return datetime(now.year // n * n, 1, 1, tzinfo=self.timezone)
        elif self.unit == "month":
            year, month = divmod((now.year * 12 + now.month - 1) // n * n, 12)
            return datetime(year, month + 1, 1, tzinfo=self.timezone)
        elif self.unit == "day":
            # Ordinal 1 is Monday 0001-01-01, so e.g. 7-day blocks start on Mondays
            return datetime.fromordinal((now.toordinal() - 1) // n * n + 1).replace(tzinfo=self.timezone)
        elif self.unit == "hour":
            hours = ((now.toordinal() - 1) * 24 + now.hour) // n * n
            return datetime.fromordinal(hours // 24 + 1).replace(hour=hours % 24, tzinfo=self.timezone)
        raise ValueError(f'Invalid time unit "{self.unit}", must be one of {self.supported_time_units}')

    def get_next_time(self) -> datetime:
        assert self.value is not None and self.unit is not None
        return self._add(self.current_time, self.value, self.unit)

    def _current_file(self) -> Path:
        if not self.is_time_constrained:
            return self.base_file
        assert self.unit is not None
        base_file_base, base_file_ext = os.path.splitext(self.base_file)
        return Path(f"{base_file_base}.{self.current_time.strftime(self._time_formats[self.unit])}{base_file_ext}")

    def _rotated_files(self) -> list[tuple[datetime | None, Path]]:
        """Rotated files other than the current one, oldest first, with their block start if time rotated."""
        stem, ext = os.path.splitext(self.base_file.name)
        current = self._current_file()
        files: list[tuple[datetime | int, Path]] = []
        for path in self.base_file.parent.iterdir():
            name = path.name
            if path == current or not (name.startswith(stem + ".") and name.endswith(ext) and path.is_file()):
                continue
            part = name[len(stem) + 1 : len(name) - len(ext)]
            if self.is_size_constrained and re.fullmatch(r"0|[1-9][0-9]*", part):
                # Higher index is older
                files.append((-int(part), path))
            elif self.is_time_constrained:
                assert self.unit is not None
                fmt = self._time_formats[self.unit]
                try:
                    start = datetime.strptime(part, fmt).replace(tzinfo=self.timezone)
                except ValueError:
                    continue
                # Only files this rotation could have written, and never newer ones than the current file
                if start.strftime(fmt) == part and self._block_start(start) == start and start < self.current_time:
                    files.append((start, path))
        files.sort(key=lambda file: file[0])
        return [(key if isinstance(key, datetime) else None, path) for key, path in files]

    def delete_old_files(self):
        """Delete the oldest rotated files that exceed the delete_after limit. The current file is never deleted."""
        if self.delete_unit is None:
            return
        assert self.delete_value is not None
        files = self._rotated_files()
        if not files:
            return
        # Other processes logging to the same files may delete them at any time, so missing files are skipped
        if self.delete_unit in self.supported_size_units:
            # With size rotation, reserve room for the current file to grow to its maximum
            current_stat = self._stat(self._current_file())
            current_size = self.max_file_size if self.is_size_constrained else current_stat.st_size if current_stat else 0
            sizes = [stat.st_size if (stat := self._stat(path)) else 0 for _, path in files]
            total = sum(sizes) + current_size
            for (_, path), size in zip(files, sizes, strict=True):
                if total <= self.delete_value * self._size_bytes[self.delete_unit]:
                    break
                total -= size
                path.unlink(missing_ok=True)
            return

        cutoff = self._add(datetime.now(self.timezone), -self.delete_value, self.delete_unit)
        if self.is_time_constrained:
            # A file's newest entry is before the start of the next file
            ends = [start for start, _ in files[1:]] + [self.current_time]
        else:
            ends = [datetime.fromtimestamp(stat.st_mtime, self.timezone) if (stat := self._stat(path)) else None for _, path in files]
        for (_, path), end in zip(files, ends, strict=True):
            if end is not None and end <= cutoff:
                path.unlink(missing_ok=True)

    @staticmethod
    def _stat(path: Path) -> os.stat_result | None:
        """Return the stat result of a file, or None if it does not exist."""
        try:
            return path.stat()
        except FileNotFoundError:
            return None

    def resolve_logfile(self, writesize: int) -> Path:
        """Rotates existing files if necessary and returns the file to write to."""
        if self.is_size_constrained:
            if self.base_file.is_file() and os.path.getsize(self.base_file) + writesize > self.max_file_size:
                self.rotate_size_constrained_files()
                self.delete_old_files()
        elif self.is_time_constrained and datetime.now(self.timezone) >= self.next_time:
            # If time has passed into the next time, update the current and next time
            self.current_time = self.get_current_time()
            self.next_time = self.get_next_time()
            self.delete_old_files()
        return self._current_file()
