from datetime import datetime, timedelta
from functools import partial
from itertools import chain

from herotools.important_times import MAIN_TIME, ImportantTimes, default_time_list
from herotools.lib.position import loose_pos, mixed_pos, strict_pos
from pandas import DataFrame, pivot
from propubs.libs import TIME_LABELS
from propubs.libs.vis import get_team_df, process_dataframe_timeplit
from pubeyes_db import Session as pubeyes_Session
from sqlalchemy import or_

from StaticAnalysis import pub_session, session, team_session
from StaticAnalysis.analysis.Player import player_heroes2, player_heroes_independent
from StaticAnalysis.lib.team_info import TeamInfo, TeamPlayer
from StaticAnalysis.replays.Player import Player
from StaticAnalysis.replays.player_container import TeamPlayerContainer
from StaticAnalysis.replays.Replay import Replay
from StaticAnalysis.replays.replay_container import ReplayContainer
from StaticAnalysis.replays.Rune import RuneID
#from StaticAnalysis.vis.flex_vis import fix_pubs_df_index
from StaticAnalysis.vis.summary import hero_flex_df
from pandas import cut, IntervalIndex

PORTAIT_PUB_LIST = default_time_list
# Time list for pubs
PUB_TIME_LIST = [
    MAIN_TIME - timedelta(days=31),
    MAIN_TIME - timedelta(days=7),
    MAIN_TIME - timedelta(days=3),
    # ImportantTimes['7_40'],
    MAIN_TIME,
    ]
PUB_TIME_LABELS = ['7 to 31 days', '3 to 7 days', '≤3 days']
pub_time = MAIN_TIME - timedelta(days=31)
end_time = None

def get_team(name):
    t_filter = or_(TeamInfo.team_id == name, TeamInfo.name == name)
    team = team_session.query(TeamInfo).filter(t_filter).one_or_none()

    return team

one_win = get_team(10182357)
navi = get_team(36)
pari = get_team(9572001)

pubeyes_session = pubeyes_Session()

df_process = partial(
    process_dataframe_timeplit, time_list=PUB_TIME_LIST, labels=PUB_TIME_LABELS)
# strict_pos, loose_pos, mixed_pos
flex_pubs_df1 = get_team_df(navi, pub_session, pubeyes_session, pub_time,
    post_process=df_process, maxtime=end_time, pos_requirements=loose_pos)
#Fix me chain with post_process?
# flex_pubs_df = fix_pubs_df_index(flex_pubs_df)


def proc_df(
    df: DataFrame, time_list: list[datetime] = PUB_TIME_LIST,
    labels: list[str] = PUB_TIME_LABELS) -> DataFrame:
    # Labels are backwards to what you might expect!
    time_bins = IntervalIndex.from_breaks(time_list, closed='left')
    # Add time bins
    df['time_bin'] = cut(df['time'], time_bins)
    # Limit to relevant bins and group up + count
    df['count'] = 1
    # Pivot to victory
    df = df.pivot_table(
        index = "hero_name",
        columns = "time_bin",
        values = "count",
        # values = None,
        aggfunc="count",
        observed=True,
    ).fillna(0)
    # Sort by appropriate bins
    df.columns = df.columns.rename_categories(labels)
    df = df.sort_values(by=labels[::-1], ascending=False)

    return df

flex_pubs_df2 = get_team_df(navi, pub_session, pubeyes_session, pub_time,
    post_process=proc_df, maxtime=end_time, pos_requirements=loose_pos)
