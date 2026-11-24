from itertools import chain

from herotools.important_times import MAIN_TIME, ImportantTimes
from pandas import DataFrame, pivot
from sqlalchemy import or_

from StaticAnalysis import pub_session, session, team_session
from StaticAnalysis.analysis.Player import player_heroes2, player_heroes_independent
from StaticAnalysis.analysis.Replay import (
    draft_summary,
    get_rune_control,
    get_rune_control2,
    hero_win_rate,
    hero_win_rate2,
    pair_rate,
    pair_rate2,
    pick_context_df,
)
from StaticAnalysis.analysis.table_picks_panda import (
    process_df,
    selection_df,
    selection_df2,
)
from StaticAnalysis.lib.team_info import TeamInfo, TeamPlayer
from StaticAnalysis.replays.Player import Player
from StaticAnalysis.replays.player_container import TeamPlayerContainer
from StaticAnalysis.replays.Replay import Replay
from StaticAnalysis.replays.replay_container import ReplayContainer
from StaticAnalysis.replays.Rune import RuneID
from StaticAnalysis.vis.summary import hero_flex_df
from StaticAnalysis.analysis.Replay import counter_picks, counter_picks2, short_alphabetical_names


def get_team(name):
    t_filter = or_(TeamInfo.team_id == name, TeamInfo.name == name)
    team = team_session.query(TeamInfo).filter(t_filter).one_or_none()

    return team

# 1win
team = get_team(10182357)
r_filter = Replay.endTimeUTC >= MAIN_TIME
r_query = team.get_replays(session).filter(r_filter)

test = ReplayContainer(r_query, "Main", team, MAIN_TIME)
test_player = TeamPlayerContainer(team, session, MAIN_TIME)
limit = None

draft = draft_summary(test, limit)
context = pick_context_df(draft[0], test, limit)
pr1 = pair_rate(session, r_query, team, limit)
pr2 = pair_rate2(test, limit)

wr1 = hero_win_rate(r_query, team, limit)
wr2 = hero_win_rate2(test, limit)

rune1 = get_rune_control(r_query, team, limit)
rune2 = get_rune_control2(test, limit)

tab1 = selection_df(r_query, team, session)
tab2 = selection_df2(test)

heroes1 = player_heroes_independent(team, MAIN_TIME, None, session)
heroes2 = hero_flex_df(test_player)

counters1 = counter_picks(r_query, team)
counters2 = counter_picks2(test)
