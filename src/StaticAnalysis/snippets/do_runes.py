from herotools.important_times import MAIN_TIME
from sqlalchemy import or_

from StaticAnalysis import session, team_session
from StaticAnalysis.analysis.rune import (
    build_wisdom_rune_summary,
    wisdom_rune_table,
    wisdom_rune_times,
)
from StaticAnalysis.lib.team_info import TeamInfo
from StaticAnalysis.replays.player_container import TeamPlayerContainer
from StaticAnalysis.replays.Replay import Replay
from StaticAnalysis.replays.replay_container import ReplayContainer


def get_team(name):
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

max_time=13 * 60
wisdom_times = wisdom_rune_times(r_query, max_time)
wisdom_table = wisdom_rune_table(r_query, max_time)
wisdom_table_built = build_wisdom_rune_summary(wisdom_table, )
