from pipeline.validation.mutation import changed_lines, generate_mutants

SRC = """def fee(days, premium):
    if days <= 0:
        return 0
    if premium:
        days = max(0, days - 3)
    return min(days * 5, 200)
"""


def test_generates_single_change_mutants():
    mutants = generate_mutants("fees.py", SRC)
    assert len(mutants) >= 8
    descriptions = {m.description for m in mutants}
    assert "compare `<=` -> `<`" in descriptions
    assert "call `min()` -> `max()`" in descriptions
    assert "constant 200 -> 201" in descriptions
    assert len({m.source for m in mutants}) == len(mutants)  # all distinct


def test_only_changed_lines_are_mutated():
    before = SRC.replace("    return min(days * 5, 200)\n", "    return days * 5\n")
    lines = changed_lines(before, SRC)
    assert lines == {6}
    mutants = generate_mutants("fees.py", SRC, lines)
    assert mutants and all(m.lineno == 6 for m in mutants)


def test_limit_samples_deterministically():
    a = generate_mutants("fees.py", SRC, limit=4)
    b = generate_mutants("fees.py", SRC, limit=4)
    assert [m.mutant_id for m in a] == [m.mutant_id for m in b]
    assert len(a) <= 4


def test_new_file_has_no_line_restriction():
    assert changed_lines(None, SRC) is None
