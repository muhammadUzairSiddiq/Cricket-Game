"""What each bowler wants from the recorded steps (bowl_v2.py). run / stop: preferred recordings for the run-up and for slowing down;
vs / down: other speeds than bowl_styles.py gives; calm: (from s, to s, ms) smooths the written arms there."""
STYLE = dict(
    nuwan=dict(calm=(-.46, -.18, 26)),
    storm=dict(stop=("141_02", "143_02", "104_57"), down=[3.4, 2.7, 2.0, 1.6, 1.4]),
    zayn=dict(stop=("127_05",)), kwame=dict(run=("102", "78_12", "127_06"), stop=("104_56",)), tobias=dict(stop=("16_08",)), callum=dict(run=("104_53", "104_54", "127_03"), stop=("104_57",)),
    grace=dict(run=("104", "16_4"), stop=("104_09",)), owen=dict(run=("16_31", "16_55", "104_37"), stop=("127_17",)), sameer=dict(run=("35", "16_3")), kiran=dict(run=("08", "16_37")),
    mystic=dict(run=("09", "104_48")), mira=dict(run=("104_08", "35_2")), bilal=dict(run=("07", "35_0")))
