"""The spec list reads each test name as a sentence."""

from tools import spec_doc


def test_a_test_name_reads_as_a_sentence() -> None:
    assert spec_doc.sentence("test_a_sent_entry_goes_out") == "A sent entry goes out"


def test_every_spec_file_is_an_area_of_the_list() -> None:
    printed = spec_doc.render()
    assert all(path.name in printed for path in spec_doc.SPEC_DIR.glob("test_*.py"))
