from datetime import timedelta

from herotools.important_times import MAIN_TIME
from sqlalchemy import or_

from StaticAnalysis import session, team_session
from StaticAnalysis.lib.team_info import TeamInfo
from StaticAnalysis.replays.player_container import TeamPlayerContainer
from StaticAnalysis.replays.Replay import Replay
from StaticAnalysis.vis.portrait_picks import (
    portrait_pick_compdf,
    portrait_player_heroes,
)


def get_team(name):
    t_filter = or_(TeamInfo.team_id == name, TeamInfo.name == name)
    team = team_session.query(TeamInfo).filter(t_filter).one_or_none()

    return team

# 1win
one_win: TeamInfo = get_team(10182357)
navi = get_team(36)
pari = get_team(9572001)

r_filter = Replay.endTimeUTC >= MAIN_TIME
r_query = one_win.get_replays(session).filter(r_filter)

# Replacement time_list
maintime_time_list = [
    MAIN_TIME,
    MAIN_TIME + timedelta(days=31),
    MAIN_TIME + timedelta(days=62),
]

comp_df1 = portrait_pick_compdf(
    navi, r_query, use_team=False,
    min_time=MAIN_TIME, time_list=maintime_time_list)

players = TeamPlayerContainer(navi, session, MAIN_TIME)
comp_df2 = portrait_player_heroes(players, maintime_time_list)
# time_break = IntervalIndex.from_breaks(maintime_time_list)
# comp_df2['time_bin'] = cut(comp_df2['time'], time_break)
# comp_df2 = comp_df2.pivot_table(index=["name","time_bin", "hero",], values=["count", "win"], aggfunc="sum")
# comp_df2.assign(win_rate=lambda x: x['win']/x['count']*100.0).dropna()
