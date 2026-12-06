from statarb.tiny import run


def test_oracle():
    orders, fills, rows = run()
    assert len(orders) == len(fills) == 4
    assert rows[2][1:] == (1000, 1000)
    assert rows[4][1:] == (1000, 1015)
    assert rows[-1][1:] == (1015, 1015)
    assert run(1)[2][-1][1] == 1011
