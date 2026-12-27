from string import ascii_letters

import pytest

from pelutils.misc import Table


class TestTable:
    def test_table(self):
        t = Table()
        h = ["a", "69"]
        t.add_header(h)
        with pytest.raises(ValueError):
            t.add_row([1, 2, 3])
        t.add_row([12, 2], [True, False])
        assert str(t) == "\n".join([
            "a  | 69",
            "---+---",
            "12 |  2",
        ])

        t = Table()
        for i in range(3):
            t.add_row([i, str(i + 1), i + 2])
            with pytest.raises(ValueError):
                t.add_row([i, i, i], [1, 0])  # ty: ignore[invalid-argument-type]

        assert "+" not in str(t)  # Check no header formatting

        t = Table()
        t.add_header(["a", "b", "c"])
        t.add_row([1, 2, 3])
        t.add_hline()
        t.add_row([3, 4, 5])
        assert str(t).count("+") == 4

    def test_table_aligns_wide_characters(self):
        t = Table()
        t.add_header(["name", "value"])
        t.add_row(["😀", "😀"])

        assert str(t).splitlines() == [
            "name | value",
            "-----+------",
            "😀   |    😀",
        ]

    def test_to_latex(self):
        t = Table()
        t.add_header(list(ascii_letters))
        for i in range(3):
            t.add_row([i * x for x in range(len(ascii_letters))])
        tex = t.to_latex()
        texlines = tex.splitlines()
        assert r"\toprule" in texlines[0]
        assert r"\midrule" in texlines[2]
        assert r"\bottomrule" in texlines[-1]

        for letter in ascii_letters:
            assert letter in texlines[1]
        for i in range(3):
            for j in [i * x for x in range(len(ascii_letters))]:
                assert str(j) in texlines[i + 3]

    def test_to_latex_cell_content_is_not_parsed_as_formatting(self):
        t = Table()
        t.add_header(["label", "value"])
        t.add_row(["left | right", "---+---"])
        t.add_hline()

        tex = t.to_latex()

        assert "left | right & ---+--- \\\\" in tex
        assert tex.splitlines().count(r"\midrule") == 2

        one_column = Table()
        one_column.add_row(["---+---"])
        assert "---+--- \\\\" in one_column.to_latex()

    def test_to_markdown(self):
        t = Table()
        t.add_header(["Name", "Score"])
        t.add_row(["A | B", 42])
        t.add_row(["Alice", 17])
        t.add_hline()

        assert t.to_markdown() == "\n".join([
            "| Name | Score |",
            "| :--- | ---: |",
            r"| A \| B | 42 |",
            "| Alice | 17 |",
        ])

    def test_to_markdown_without_header(self):
        t = Table()
        t.add_row(["a", "b"])

        assert t.to_markdown() == "\n".join([
            "|  |  |",
            "| :--- | ---: |",
            "| a | b |",
        ])

    def test_repr(self):
        t = Table()
        t.add_header((1, 2, 3))
        t.add_row((3, 4, 5))
        t.add_row((3, 5, 6))
        assert "width=3" in repr(t)
        assert "header=True" in repr(t)
        assert "rows=2" in repr(t)
