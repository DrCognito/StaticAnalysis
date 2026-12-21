from herotools.important_times import MAIN_TIME
from pandas import DataFrame, Series
from sqlalchemy import or_

from StaticAnalysis import session, team_session
from StaticAnalysis.analysis.smoke_vis import (
    get_smoke_table_replays,
    get_smoked_player_table_replay,
)
from StaticAnalysis.lib.team_info import TeamInfo
from StaticAnalysis.replays.Common import Team
from StaticAnalysis.replays.player_container import TeamPlayerContainer
from StaticAnalysis.replays.Replay import Replay
from StaticAnalysis.replays.replay_container import ReplayContainer
from StaticAnalysis.vis.smoke import player_smoke_range
from itertools import chain

#from math import abs


def get_team(name) -> TeamInfo:
    t_filter = or_(TeamInfo.team_id == name, TeamInfo.name == name)
    team = team_session.query(TeamInfo).filter(t_filter).one_or_none()

    return team

one_win: TeamInfo = get_team(10182357)
navi = get_team(36)
pari = get_team(9572001)

players = TeamPlayerContainer(one_win, session, MAIN_TIME)

r_filter = Replay.endTimeUTC >= MAIN_TIME
r_query = one_win.get_replays(session).filter(r_filter)
replays = ReplayContainer(r_query, "Main", one_win, MAIN_TIME)

time_pairs = [
    (-10*60, 0*60),
    (8*60, 15*60),
]
time_titles = [
    'Pre-Game',
    '8 mins to 15 mins',
]
smoke_buffer = 45 # Time buffer either side
t_replay = replays.replays[0]

smoke_table1 = get_smoked_player_table_replay(
    t_replay, one_win, Team.DIRE,
    session, team_session,
    time_pairs[0][0], time_pairs[0][1])
smoke_replaydf1 = get_smoke_table_replays(
    r_query, one_win, Team.DIRE,
    session, team_session,
    time_pairs[0][0], time_pairs[0][1])


smokes2 = player_smoke_range(
    replays, session, team_session,
    time_pairs[0][0] - smoke_buffer, time_pairs[1][1] + smoke_buffer)
# smokes2 = smokes2.pivot_table(index=["replayID","steamID"], values=["start_time", "end_time"]).sort_values("start_time")
# smokes2 = smokes2.reindex(smokes2.index, level=0)

def smoke_grouper(times: Series, t_diff = 45) -> Series:
    if times.empty:
        return times
    if len(times) == 1:
        return times
    # index of the beginning time for the section
    i_time = 0
    tGroup = times.copy()
    while i_time < len(times):
        # index of the time to test for compatability
        i_comp = i_time + 1
        while i_comp < len(times) and abs(times.iloc[i_comp] - times.iloc[i_time]) < t_diff:
            i_comp += 1
        # Set our matching slice to the initial time
        tGroup.iloc[i_time:i_comp] = times.iloc[i_time]
        i_time = i_comp

    return tGroup

def smoke_summary(x: DataFrame):
    d = {}
    d["steamIDs"] = set(x["steamID"])
    d["end_time"] = x["end_time"].max()

    return Series(d)

def smoke_summary_tables(smoke_df: DataFrame, side: Team):
    for tpair, title in zip(time_pairs, time_titles):
        df = smoke_df[
            (smoke_df["side"] == side) & (smoke_df["t_group"].between(tpair[0], tpair[1]))
        ].sort_values("t_group")
        if df.empty:
            print(f"Smoke: {title}")
            print("No data")
        else:
            print(f"Smoke: {title}")
            print(df.reset_index()[["Start Time", "Players"]])


# test_row = smokes2[smokes2['replayID'] == 9005874165]['start_time'].sort_values()
# smoke_grouper(test_row)

# smokes2 = smokes2.sort_values(["replayID", "start_time", "steamID"])
# smokes2["t_group"] = smoke_grouper(smokes2["start_time"])
