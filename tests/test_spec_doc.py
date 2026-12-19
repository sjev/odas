"""docs/spec.md is generated; a stale copy would hide a behaviour change."""

from tools import spec_doc


def test_spec_file_matches_the_specs() -> None:
    committed = spec_doc.OUT.read_text(encoding="utf8")
    assert committed == spec_doc.render(), "docs/spec.md is stale: run `inv surface`"


def test_a_test_name_reads_as_a_sentence() -> None:
    assert spec_doc.sentence("test_a_sent_entry_goes_out") == "A sent entry goes out"
