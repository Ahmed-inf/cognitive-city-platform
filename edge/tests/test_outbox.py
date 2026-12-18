"""The outbox must survive restarts and crashes without losing or reordering events."""

from edge_node.outbox import Outbox


def test_lines_come_out_in_order_and_ack_advances(tmp_path):
    ob = Outbox(tmp_path)
    for i in range(3):
        ob.append(f'{{"n": {i}}}')
    assert ob.pending() == 3
    seen = []
    while (item := ob.peek()) is not None:
        line, end = item
        seen.append(line)
        ob.ack(end)
    assert seen == ['{"n": 0}', '{"n": 1}', '{"n": 2}']
    assert ob.pending() == 0


def test_restart_resends_only_unacknowledged_lines(tmp_path):
    ob = Outbox(tmp_path)
    ob.append("a")
    ob.append("b")
    ob.ack(ob.peek()[1])  # "a" acknowledged, then the edge "crashes"
    ob2 = Outbox(tmp_path)
    assert ob2.pending() == 1
    assert ob2.peek()[0] == "b"


def test_fully_acknowledged_outbox_starts_fresh(tmp_path):
    ob = Outbox(tmp_path)
    ob.append("a")
    ob.ack(ob.peek()[1])
    Outbox(tmp_path)
    assert not (tmp_path / "outbox.jsonl").exists()
    assert (tmp_path / "outbox.cursor").read_text() == "0"


def test_half_written_last_line_is_dropped(tmp_path):
    (tmp_path / "outbox.jsonl").write_bytes(b'{"ok": 1}\n{"trunc')
    ob = Outbox(tmp_path)
    assert ob.pending() == 1
    ob.append('{"ok": 2}')
    first = ob.peek()
    ob.ack(first[1])
    assert first[0] == '{"ok": 1}'
    assert ob.peek()[0] == '{"ok": 2}'


def test_cursor_beyond_file_is_reset(tmp_path):
    (tmp_path / "outbox.cursor").write_text("5000")  # outbox file deleted by hand
    ob = Outbox(tmp_path)
    ob.append("a")
    assert ob.peek()[0] == "a"
