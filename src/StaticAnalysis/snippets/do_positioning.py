
from StaticAnalysis.analysis.Replay import Team
from StaticAnalysis.replays.replay_container import ReplayContainer
from StaticAnalysis.vis.positioning import positioning_players_df, positioning_replays_df, positioning_replays_set
from herotools.important_times import MAIN_TIME
from sqlalchemy import or_

from StaticAnalysis import session, team_session
from StaticAnalysis.analysis.Player import player_position
from StaticAnalysis.analysis.visualisation import dataframe_xy
from StaticAnalysis.lib.team_info import TeamInfo
from StaticAnalysis.replays.Player import PlayerStatus
from StaticAnalysis.replays.player_container import TeamPlayerContainer
from StaticAnalysis.replays.Replay import Replay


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
pos = 0
start = 0
end = 10*60
recent_limit=5

def old_df():
    (pos_dire, pos_dire_limited), (pos_radiant, pos_radiant_limited) = player_position(
            session, r_query, one_win,
            player_slot=pos,
            start=start, end=end,
            recent_limit=recent_limit)
    pos_dire_df = dataframe_xy(pos_dire, PlayerStatus, session)
    pos_dire_limited_df = dataframe_xy(pos_dire_limited, PlayerStatus, session)
    pos_radiant_df = dataframe_xy(pos_radiant, PlayerStatus, session)
    pos_radiant_limited_df = dataframe_xy(pos_radiant_limited, PlayerStatus, session)

    return pos_dire_df, pos_dire_limited_df, pos_radiant_df, pos_radiant_limited_df

dfs1 = old_df()

df2 = positioning_players_df(players[0], Team.DIRE, start, end)

replays = ReplayContainer(r_query, "Main", one_win, MAIN_TIME)
df3 = positioning_replays_df(replays, Team.DIRE, 0, start, end, session)
df4d, df4a = positioning_replays_set(replays, 0, start, end, session)
