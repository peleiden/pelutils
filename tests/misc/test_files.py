import io
import os
from string import ascii_letters

import pytest

from pelutils.misc import reverse_line_iterator
from pelutils.tests import UnitTestCollection


class TestInit(UnitTestCollection):
    @classmethod
    def _setup_lineiter_files(cls) -> list[str]:
        paths = list()
        paths.append(os.path.join(cls.test_dir, "simple.txt"))
        with open(paths[-1], "w") as f:
            f.write("abc\nbbc\n")
        paths.append(os.path.join(cls.test_dir, "no_end_newline.txt"))
        with open(paths[-1], "w") as f:
            f.write("abc\nbbc")
        paths.append(os.path.join(cls.test_dir, "start_newline.txt"))
        with open(paths[-1], "w") as f:
            f.write("\na\nb\n")
        paths.append(os.path.join(cls.test_dir, "long_lines.txt"))
        with open(paths[-1], "w") as f:
            f.writelines(ascii_letters * 1000 + "\n" for _ in range(100))
        paths.append(os.path.join(cls.test_dir, "long_lines_with_newline_fancyness.txt"))
        with open(paths[-1], "w") as f:
            for i in range(100):
                f.write("\n")
                f.write(ascii_letters * 1000 + ("\n" if i < 99 else ""))
        return paths

    def test_reverse_line_iterator(self):
        # Test reverse iteration
        for file in self._setup_lineiter_files():
            # Without newline translation, as lines keep their line endings
            with open(file, newline="") as f:
                with pytest.raises(ValueError):
                    next(reverse_line_iterator(f, linesep="\r\n"))
                c = f.readlines()
                f.seek(0)
                assert c[::-1] == list(reverse_line_iterator(f))
                assert f.tell() == 0

        # Truncation test
        # This tests that it is safe to truncate the file while doing reverse iteration
        path = os.path.join(self.test_dir, "truncate.txt")
        lines = 1000
        # Without newline translation, as lines keep their line endings
        with open(path, "w", newline="") as f:
            f.writelines(ascii_letters * n + "\n" for n in range(lines))
        assert os.path.getsize(path) == len(ascii_letters) * ((lines) ** 2 - lines) / 2 + lines

        prev_size = os.path.getsize(path)
        with open(path, "r+") as f:
            for content in reverse_line_iterator(f):
                lines -= 1
                assert content == ascii_letters * lines + "\n"
                f.truncate()
                size = os.path.getsize(path)
                assert size <= prev_size
                prev_size = size

    @pytest.mark.parametrize(
        ("encoding", "special"),
        [
            ("utf-8", "æøå € 😀 ਊĀ"),
            ("utf-8-sig", "æøå € 😀"),
            ("utf-16", "æøå € 😀 ਊĀ Āਊ"),
            ("utf-16-le", "ਊĀ Āਊ 😀"),
            ("utf-16-be", "ਊĀ Āਊ 😀"),
            ("utf-32", "æøå € 😀 ਊĀ"),
            ("latin-1", "æøå"),
            ("cp1252", "æøå €"),
            ("shift_jis", "日本語のテキスト"),
            ("gb18030", "中文文本 😀"),
        ],
    )
    @pytest.mark.parametrize("chunksize", [1, 2, 3, 5, 4096])
    def test_reverse_line_iterator_encodings(self, encoding: str, special: str, chunksize: int):
        path = os.path.join(self.test_dir, "encoded.txt")
        contents = [
            "",
            "\n",
            special,
            f"{special}\n{special * 50}\n\n{special}",
            f"a\r\n{special}\r\n\r\nb\r\n",
            "\n".join(special * n for n in range(20)) + "\n",
        ]
        for content in contents:
            with open(path, "w", encoding=encoding, newline="") as f:
                f.write(content)
            lines = [line + "\n" for line in content.split("\n")]
            lines[-1] = lines[-1][:-1]
            expected = [line for line in lines if line][::-1]
            with open(path, encoding=encoding) as f:
                assert list(reverse_line_iterator(f, chunksize=chunksize)) == expected
                assert f.tell() == 0

    def test_reverse_line_iterator_truncate_utf16(self):
        path = os.path.join(self.test_dir, "truncate16.txt")
        lines = [f"{n} æ 😀 ਊĀ\n" for n in range(100)]
        with open(path, "w", encoding="utf-16", newline="") as f:
            f.writelines(lines)
        with open(path, "r+", encoding="utf-16") as f:
            for line in reverse_line_iterator(f, chunksize=7):
                assert line == lines.pop()
                f.truncate()
                with open(path, encoding="utf-16") as g:
                    assert g.read() == "".join(lines)

    def test_reverse_line_iterator_stringio(self):
        f = io.StringIO("a\næ😀\n\nb")
        assert list(reverse_line_iterator(f, chunksize=2, linesep="\n")) == ["b", "\n", "æ😀\n", "a\n"]
        assert list(reverse_line_iterator(io.StringIO("a;b;"), linesep=";")) == ["b;", "a;"]
        with pytest.raises(ValueError, match="chunksize"):
            next(reverse_line_iterator(f, chunksize=0))
