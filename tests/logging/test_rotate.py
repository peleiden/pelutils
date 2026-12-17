import os
import shutil
from datetime import datetime, timedelta, timezone
from pathlib import Path

import numpy as np
import pytest
from freezegun import freeze_time

from pelutils.logging import Logger
from pelutils.logging._rotate import LogFileRotater as Rotater
from pelutils.tests import UnitTestCollection

start_times = (
    datetime(2024, 1, 1),
    datetime(2025, 10, 2, 4),
    datetime(2026, 2, 28, 5, 30, 1, 123),
    datetime(2027, 1, 1, 23, 1, 1, 1),
    datetime(2028, 2, 29, 23, 0, 1, 59),
    datetime(2030, 10, 31, 15, 2, 3, 1231),
    datetime(2035, 12, 20, 23, 59, 59),
)


class TestRotate(UnitTestCollection):
    def reset(self):
        shutil.rmtree(self.test_dir, ignore_errors=True)
        os.makedirs(self.test_dir)

    @property
    def logfile(self) -> Path:
        return Path(self.test_dir, "log.log")

    def test_rotate_cmd(self):
        with pytest.raises(ValueError):
            # Missing unit
            Rotater("1", self.logfile)
        with pytest.raises(ValueError):
            # Missing value
            Rotater("GB", self.logfile)
        with pytest.raises(ValueError):
            # Invalid value
            Rotater("1.1 GB", self.logfile)
        with pytest.raises(ValueError):
            # Unknown unit
            Rotater("1 gb", self.logfile)
        with pytest.raises(ValueError):
            # Wrong order
            Rotater("GB 1", self.logfile)
        with pytest.raises(ValueError):
            # Empty
            Rotater("", self.logfile)
        with pytest.raises(ValueError):
            # Negative
            Rotater("-1 GB", self.logfile)
        with pytest.raises(ValueError):
            # 0
            Rotater("0 GB", self.logfile)
        with pytest.raises(FileExistsError):
            # Points to a directory
            Rotater("1 GB", Path())
        with pytest.raises(FileExistsError):
            Rotater("1 GB", Path(self.test_dir))

        # Valid examples
        Rotater("1 GB", self.logfile)
        Rotater("1000 kB", self.logfile)
        Rotater("32398 MB", self.logfile)
        Rotater("year", self.logfile)
        Rotater("month", self.logfile)
        Rotater("day", self.logfile)
        Rotater("hour", self.logfile)
        Rotater(None, self.logfile)

    def test_parse_rotate_cmd(self):
        parse = Rotater.parse_rotate_cmd
        assert parse("7d") == parse("7 days") == parse(" 7 DAY ") == (7, "day")
        assert parse("h") == parse("Hours") == (1, "hour")
        assert parse("3 month") == (3, "month")
        assert parse("2y") == (2, "year")
        assert parse("1GB") == (1, "GB")
        for invalid in ("1 gb", "1 g", "1 m", "GB", "day 7", "1.5 d", "0 d", "1 min", "1 2 d"):
            with pytest.raises(ValueError):
                parse(invalid)
        with pytest.raises(ValueError, match="too long"):
            Rotater("5000 years", self.logfile)

    def test_time_grid(self):
        # 2026-12-17 is a Thursday
        with freeze_time("2026-12-17 13:30"):
            assert Rotater("7 days", self.logfile).current_time == datetime(2026, 12, 14)
            assert Rotater("3 months", self.logfile).current_time == datetime(2026, 10, 1)
            rotater = Rotater("2h", self.logfile)
            assert rotater.current_time == datetime(2026, 12, 17, 12)
            assert rotater.next_time == datetime(2026, 12, 17, 14)

    def test_delete_after_size(self):
        self.reset()
        rotater = Rotater("1 kB", self.logfile, delete_after="3 kB")
        for _ in range(10):
            rotater.write("0" * 600, "a")
        assert sum(os.path.getsize(f) for f in self.logfile.parent.glob("*.log")) <= 3000
        assert self.logfile.is_file()

    def test_delete_after_time(self):
        self.reset()
        Path(self.test_dir, "log.backup.log").write_text("keep")
        with freeze_time("2026-01-01"):
            rotater = Rotater("day", self.logfile, delete_after="2 days")
        for day in range(1, 5):
            with freeze_time(f"2026-01-0{day}"):
                rotater.write("x", "a")
        names = sorted(f.name for f in self.logfile.parent.iterdir())
        assert names == ["log.20260102.log", "log.20260103.log", "log.20260104.log", "log.backup.log"]

    def test_delete_after_time_size_rotation(self):
        self.reset()
        rotater = Rotater("1 kB", self.logfile, delete_after="1 day")
        old, new = Path(self.test_dir, "log.1.log"), Path(self.test_dir, "log.0.log")
        old.write_text("old")
        new.write_text("new")
        two_days_ago = datetime.now().timestamp() - 2 * 24 * 3600
        os.utime(old, (two_days_ago, two_days_ago))
        rotater.delete_old_files()
        assert not old.exists()
        assert new.exists()

    @pytest.mark.parametrize(("rotation", "delete_after"), [("1 kB", "1 kB"), ("1 kB", "1 day"), ("day", "1 day")])
    def test_delete_after_skips_missing_files(self, rotation: str, delete_after: str, monkeypatch: pytest.MonkeyPatch):
        """Test that files deleted by another process after being listed are skipped."""
        self.reset()
        rotater = Rotater(rotation, self.logfile, delete_after=delete_after)
        missing = Path(self.test_dir, "log.0.log")
        monkeypatch.setattr(rotater, "_rotated_files", lambda: [(datetime(2000, 1, 1), missing), (datetime(2000, 1, 2), missing)])
        rotater.delete_old_files()

    def test_delete_after_requires_rotation(self):
        with pytest.raises(ValueError, match="requires rotation"):
            Logger().configure(None, delete_after="1 GB")

    def test_delete_after_keeps_files_off_grid(self):
        # Daily files are not on the grid of a 7-day rotation, so they are kept
        self.reset()
        for day in range(10, 18):
            Path(self.test_dir, f"log.202612{day}.log").write_text("x")
        with freeze_time("2026-12-17 10:00"):
            Rotater("7 days", self.logfile, delete_after="1 day").delete_old_files()
        assert len(list(self.logfile.parent.glob("*.log"))) == 8

    def test_write(self):
        self.reset()
        n = 1500
        rotater = Rotater("5 kB", self.logfile)
        rotater.write("0" * n)
        assert rotater.base_file.is_file()
        written = rotater.base_file.read_text()
        assert len(written) == n
        assert all(x == "0" for x in written)

    def test_write_mode(self):
        self.reset()
        rotater = Rotater(None, self.logfile)
        rotater.write("a\n")
        rotater.write("b\n", "a")
        assert rotater.base_file.read_text() == "a\nb\n"
        rotater.write("c\n", "w")
        assert rotater.base_file.read_text() == "c\n"
        with pytest.raises(ValueError, match="Write mode"):
            rotater.write("", "x")

    def test_size_rotate(self):
        self.reset()
        n = 1500
        rotater = Rotater("5 kB", self.logfile)
        for i in range(10):
            s = n * f"{i}"
            rotater.write(s, "a")
            written = rotater.base_file.read_text()
            assert s in written
            assert os.path.getsize(rotater.base_file) <= 5 * 10**3
        for file in sorted(rotater.base_file.parent.glob("log.*.log")):
            assert os.path.getsize(file) == n * ((5 * 10**3) // n)
        assert os.path.getsize(rotater.base_file) == 1500

    def test_time_rotate(self):
        for unit in Rotater.supported_time_units:
            for now in start_times:
                self.reset()
                with freeze_time(now):
                    rotater = Rotater(unit, self.logfile)
                    rotater.write("")
                files = sorted(self.logfile.parent.glob("*.log"))
                assert not self.logfile.is_file()
                assert len(files) == 1
                fname = files[0].name
                assert f".{now.year:04}" in fname
                if unit == "hour":
                    assert f"_{now.hour:02}." in fname

                later = now + timedelta(3213, 28137)
                with freeze_time(later):
                    rotater.write("")
                files = sorted(self.logfile.parent.glob("*.log"))
                assert not self.logfile.is_file()
                assert len(files) == 2
                fname = files[1].name
                assert f".{later.year:04}" in fname
                if unit == "hour":
                    assert f"_{later.hour:02}." in fname

    def test_time_rotate_timezone(self):
        with freeze_time("2026-01-01 18:59:59"):
            rotater = Rotater("day", self.logfile, timezone(timedelta(hours=5)))
            assert rotater.resolve_logfile(0).name == "log.20260101.log"
        with freeze_time("2026-01-01 19:00:00"):
            assert rotater.resolve_logfile(0).name == "log.20260102.log"

    def test_next_time(self):
        for unit in Rotater.supported_time_units:
            for now in start_times:
                with freeze_time(now):
                    rotater = Rotater(unit, self.logfile)

                for _i in range(1000):
                    if unit == "hour":
                        assert (rotater.next_time - rotater.current_time).total_seconds() == 3600
                    if unit == "day":
                        assert rotater.current_time.hour == 0
                        assert rotater.next_time.hour == 0
                        assert (rotater.next_time - rotater.current_time).days == 1
                        assert (rotater.next_time - rotater.current_time).seconds == 0
                    if unit == "month":
                        assert rotater.current_time.hour == 0
                        assert rotater.next_time.hour == 0
                        assert rotater.current_time.day == 1
                        assert rotater.next_time.day == 1
                        if rotater.next_time.month == 1:
                            assert rotater.current_time.month == 12
                        else:
                            assert rotater.next_time.month - rotater.current_time.month == 1
                    if unit == "year":
                        assert rotater.current_time.hour == 0
                        assert rotater.next_time.hour == 0
                        assert rotater.current_time.day == 1
                        assert rotater.next_time.day == 1
                        assert rotater.current_time.month == 1
                        assert rotater.next_time.month == 1
                        assert rotater.next_time.year - rotater.current_time.year == 1

                    rotater.current_time = rotater.next_time
                    rotater.next_time = rotater.get_next_time()

    def test_resolve(self):
        """Test resolution with no constraints: Should always return the base file."""
        self.reset()
        rotater = Rotater(None, self.logfile)
        for write_size in np.geomspace(1, 5e9, 10, dtype=np.uint64):
            assert rotater.resolve_logfile(write_size) == rotater.base_file

    def test_size_resolve(self):
        for size in ("1 kB", "10 kB", "1 MB", "10 MB", "1 GB", "10 GB"):
            for write_size in np.geomspace(1, 5e9, 10, dtype=np.uint64):
                self.reset()
                rotater = Rotater(size, self.logfile)
                rotater.write("")
                assert len(list(rotater.base_file.parent.glob("*.log"))) == 1
                rotater.resolve_logfile(write_size)
                rotater.write("")
                if write_size > rotater.max_file_size:
                    assert len(list(rotater.base_file.parent.glob("*.log"))) == 2
                else:
                    assert len(list(rotater.base_file.parent.glob("*.log"))) == 1
