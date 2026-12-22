from StaticAnalysis.analysis.Stacks import STACK_LABELS, STACK_TIMES, stack_table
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

stack_df = stack_table(replays, STACK_TIMES, STACK_LABELS)
