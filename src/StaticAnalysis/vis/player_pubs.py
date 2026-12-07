from datetime import datetime, timedelta
from functools import partial
from pathlib import Path

import matplotlib.pyplot as plt
from herotools.important_times import ImportantTimes
from herotools.lib.position import loose_pos
from propubs.libs.vis import (
    get_team_df,
    plot_team_pubs_timesplit,
    process_dataframe_timeplit,
)
from sqlalchemy.orm import Session

from StaticAnalysis import CONFIG
from StaticAnalysis.lib.team_info import TeamInfo
from StaticAnalysis.vis.flex_vis import fix_pubs_df_index, plot_flexstack_pub

#from StaticAnalysis.vis.flex_vis import fix_pubs_df_index

PLOT_BASE_PATH = CONFIG['output']['PLOT_OUTPUT']
PUB_TIME_LIST = [
    datetime.now() - timedelta(days=31),
    datetime.now() - timedelta(days=7),
    datetime.now() - timedelta(days=3),
    # ImportantTimes['7_40'],
    datetime.now(),
    ]
PUB_TIME_LABELS = ['7 to 31 days', '3 to 7 days', '≤3 days']

def do_player_pubs(
    team: TeamInfo, metadata: dict,
    pub_session: Session, pubeyes_session: Session,
    end_time: datetime | None = None):
    team_path = Path(PLOT_BASE_PATH) / team.name / metadata['name']
    team_path.mkdir(parents=True, exist_ok=True)

    pub_time = ImportantTimes['PreviousMonth']

    df_process = partial(
        process_dataframe_timeplit, time_list=PUB_TIME_LIST, labels=PUB_TIME_LABELS)
    # strict_pos, loose_pos, mixed_pos
    flex_pubs_df = get_team_df(team, pub_session, pubeyes_session, pub_time,
        post_process=df_process, maxtime=end_time, pos_requirements=loose_pos)
    # Fix me chain with post_process?
    flex_pubs_df = fix_pubs_df_index(flex_pubs_df)

    output = team_path / 'hero_flex_pubs.png'
    fig = plt.figure()
    fig = plot_flexstack_pub(flex_pubs_df, contexts=PUB_TIME_LABELS, fig=fig)
    # fig.savefig(output, bbox_inches='tight', dpi=150)
    fig.savefig(output, bbox_inches='tight')
    fig.clf()
    relpath = str(output.relative_to(Path(PLOT_BASE_PATH)))
    metadata['plot_flex_pubs'] = relpath

    # Normal picks
    fig.clf()
    fig.set_size_inches(8.27, 11.69)
    axes = fig.subplots(5)
    # Limit max time to a month or Important time
    # pro_pub_time = month if (month := ImportantTimes['PreviousMonth']) < min_time else min_time
    # plot_team_pubs_timesplit(
    #     team, axes_second, pub_session,
    #     mintime=pro_pub_time, maxtime=maxtime,
    #     pos_requirements=strict_pos)
    plot_team_pubs_timesplit(
        team, axes, pub_session, pubeyes_session,
        mintime=pub_time, maxtime=end_time,
        labels=PUB_TIME_LABELS, time_list=PUB_TIME_LIST)
    axes[0].set_title('Pubs')
    output = team_path / 'hero_pubs.png'
    fig.subplots_adjust(wspace=0.04, left=0.06, right=0.94, top=0.97, bottom=0.04)
    fig.savefig(output)
    relpath = str(output.relative_to(Path(PLOT_BASE_PATH)))
    metadata['hero_pubs'] = relpath

    return metadata
