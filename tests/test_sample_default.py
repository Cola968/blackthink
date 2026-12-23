"""The default sampling step of the generator must alternate the side to move (all rows were white-to-move with 4)."""
import re
from pathlib import Path


def test_default_sample_step_is_odd():
    src = (Path(__file__).resolve().parents[1] / 'tools' / 'nnue_data.py').read_text()
    step = int(re.search(r'"--sample-every", type=int, default=(\d+)', src)[1])
    assert step % 2 == 1
