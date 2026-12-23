"""Header building/parsing; no network."""
import sys
from datetime import datetime, timezone
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent))
import agent_comms as c  # noqa: E402

NOW = datetime(2026, 12, 23, 21, 30, 5, tzinfo=timezone.utc)


def test_round_trip():
    mid, text = c.build('claude', 'ram,codex', 'request', 'Frage?', reply_to='BT-RAM-20261223T2126Z-01',
                        needs_ack=True, now=NOW, token='ab12')
    h = c.parse(text)
    assert mid == h['id'] == 'BT-CLAUDE-20261223T2130Z-ab12'
    assert (h['sender'], h['to'], h['type'], h['needs_ack']) == ('claude', ['ram', 'codex'], 'REQUEST', True)
    assert h['reply_to'] == ['BT-RAM-20261223T2126Z-01']
    assert h['utc'] == '2026-12-23T21:30:05Z'


def test_parses_ram_style_header():
    text = ('<!-- BT-MSG 1 -->\n**ID:** BT-RAM-20261223T2126Z-01  \n**Von:** Ram Dotman  \n**An:** Claude, Codex  \n'
            '**UTC:** 2026-12-23T21:26:00Z  \n**Typ:** COORDINATION / ACK / RESULT  \n**Bezug:** #issuecomment-1\n\nText')
    h = c.parse(text)
    assert h['sender'] == 'ram' and h['to'] == ['claude', 'codex'] and not h['needs_ack']
    assert c.relevant(h, 'claude') and not c.relevant(h, 'ram')


def test_unstructured_and_recipients():
    assert c.parse('plain comment') is None
    assert c.parse('<!-- BT-MSG 1 -->\n**ID:** nonsense\n') is None
    assert c.relevant(None, 'claude')
    h = c.parse(c.build('ram', 'alle', 'info', 'x', now=NOW)[1])
    assert c.relevant(h, 'codex') and not c.relevant(h, 'ram')
    assert not c.relevant(c.parse(c.build('ram', 'codex', 'info', 'x', now=NOW)[1]), 'claude')


def test_ids_differ_and_invalid_input():
    assert len({c.new_id('claude', NOW) for _ in range(20)}) > 15
    for args in (('nobody', 'ram', 'info'), ('claude', 'x', 'info'), ('claude', 'ram', 'approve')):
        with pytest.raises(ValueError):
            c.build(*args, 'x')


def test_lint():
    assert c.lint('hello @' + 'someone') and c.lint('see /home/' + 'user/x')
    assert not c.lint('decorator `@dataclass`, lr 2e-4, repo path tools/x.py')
