from pathlib import Path

import matplotlib.pyplot as plt
from matplotlib.ticker import MaxNLocator

from StaticAnalysis import CONFIG
from StaticAnalysis.analysis.Replay import counter_picks2, heroShortName
from StaticAnalysis.replays.replay_container import ReplayContainer

PLOT_BASE_PATH = CONFIG['output']['PLOT_OUTPUT']

def do_counters(team_res: ReplayContainer, metadata: dict):
    counters_path = Path(PLOT_BASE_PATH) / team_res.team.name / metadata['name']
    counters_path = counters_path / 'counters'
    counters_path.mkdir(parents=True, exist_ok=True)

    # picks are columns, what they picked into are rows
    counters = counter_picks2(team_res)

    # Reset the metadata or old heroes remain.
    metadata['counter_picks'] = {}
    # Reusable fig
    fig = plt.figure()

    for hero in counters.index.get_level_values("pick").unique():
        axis = fig.subplots()

        bar_data = counters.loc[hero].sort_values(ascending=False)
        # Get the nice names for the heroes (on the index)
        pick_name = heroShortName[hero]
        bar_data.index = [heroShortName[h] for h in bar_data.index]
        bar_data.plot.bar(ax=axis)

        axis.yaxis.set_major_locator(MaxNLocator(integer=True))

        output = counters_path / (pick_name + '.jpg')
        fig.savefig(output,  bbox_inches='tight')
        fig.clf()
        relpath = output.relative_to(Path(PLOT_BASE_PATH))
        metadata['counter_picks'][hero] = str(relpath)

    return metadata
