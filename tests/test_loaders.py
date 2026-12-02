from ot_engine.loaders import load_resources


def w(tmp_path, name, text):
    p = tmp_path / name
    p.write_text(text)
    return p


def test_valid_files_load(tmp_path):
    r = load_resources(
        w(tmp_path, "t.csv", "theatre_id,type,open,close\nOT1,general,08:00,20:00\nOT2,cardiac,,\n"),
        w(tmp_path, "b.csv", "theatre_id,weekday,specialty\nOT1,Mon,ORTHO\nOT2,2,CARDIO\n"),
        w(tmp_path, "e.csv", "item,count\nC-arm,2\n"),
        w(tmp_path, "s.csv", "surgeon_id,name,specialty\nS1,Dr A,ORTHO\n"),
        w(tmp_path, "a.csv", "anaesthetist_id,name\nA1,Dr X\n"))
    assert r.errors == []
    assert len(r.theatres) == 2 and r.theatres[1].open_min == 480
    assert r.equipment_counts == {"C-arm": 2}


def test_bad_rows_reported_not_crashing(tmp_path):
    r = load_resources(
        w(tmp_path, "t.csv", "theatre_id,type,open,close\nOT1,general,08:00,20:00\nOT1,general,,\nOT3,laser,,\n"),
        w(tmp_path, "b.csv", "theatre_id,weekday,specialty\nOT9,Mon,ORTHO\nOT1,Funday,ORTHO\n"),
        w(tmp_path, "e.csv", "item,count\nC-arm,0\nScope,abc\n"),
        w(tmp_path, "s.csv", "surgeon_id,name\nS1,A\nS1,B\n"),
        w(tmp_path, "a.csv", "name\nDr X\n"))
    text = "\n".join(r.errors)
    for expected in ("duplicate theatre_id OT1", "type 'laser'", "unknown theatre_id OT9",
                     "invalid weekday", "count must be at least 1", "duplicate surgeon_id S1",
                     "anaesthetists: missing column"):
        assert expected in text, expected
    assert len(r.theatres) == 1


def test_missing_file_reported(tmp_path):
    r = load_resources(tmp_path / "nope.csv", tmp_path / "nope.csv", tmp_path / "nope.csv",
                       tmp_path / "nope.csv", tmp_path / "nope.csv")
    assert any("cannot open file" in e for e in r.errors)
