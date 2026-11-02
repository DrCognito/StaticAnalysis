from StaticAnalysis.replays.replay_container import ReplayContainer
from StaticAnalysis.replays.Replay import Replay
from StaticAnalysis.replays.Rune import RuneID
from StaticAnalysis import session, team_session, pub_session
from StaticAnalysis.lib.team_info import TeamInfo, TeamPlayer
from StaticAnalysis.analysis.Replay import (
    pair_rate, pair_rate2, hero_win_rate2, hero_win_rate, get_rune_control, get_rune_control2)
from StaticAnalysis.analysis.table_picks_panda import selection_df, selection_df2, process_df
from sqlalchemy import or_
from herotools.important_times import ImportantTimes, MAIN_TIME
from pandas import DataFrame
from itertools import chain


def get_team(name):
    t_filter = or_(TeamInfo.team_id == name, TeamInfo.name == name)
    team = team_session.query(TeamInfo).filter(t_filter).one_or_none()

    return team

# 1win
team = get_team(10182357)
r_filter = Replay.endTimeUTC >= MAIN_TIME
r_query = team.get_replays(session).filter(r_filter)

test = ReplayContainer(r_query, "Main", team, MAIN_TIME)
limit = None

pr1 = pair_rate(session, r_query, team, limit)
pr2 = pair_rate2(test, limit)

wr1 = hero_win_rate(r_query, team, limit)
wr2 = hero_win_rate2(test, limit)

rune1 = get_rune_control(r_query, team, limit)
rune2 = get_rune_control2(test, limit)

tab1 = selection_df(r_query, team, session)
tab1 = process_df(tab1[0], tab1[1], team_session, team)
tab2 = selection_df2(test)
tab2 = process_df(tab2[0], tab2[1], team_session, team)