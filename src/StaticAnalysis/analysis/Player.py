from datetime import timedelta
from operator import or_

from pandas import DataFrame, Series, concat, read_sql
from sqlalchemy import and_
from sqlalchemy.orm import Session

from StaticAnalysis.lib.Common import distance_between
from StaticAnalysis.lib.team_info import TeamInfo, TeamPlayer
from StaticAnalysis.replays.Player import Player, PlayerStatus
from StaticAnalysis.replays.Replay import Replay, Team
from StaticAnalysis.replays.TeamSelections import PickBans, TeamSelections
from StaticAnalysis.replays.player_container import TeamPlayerContainer
from StaticAnalysis import session
from herotools.HeroTools import FullNameMap
from herotools.important_times import MAIN_TIME, ImportantTimes
from herotools.util import convert_to_64_bit
from datetime import datetime
from functools import partial


def cumulative_player(session, prop_name, team, filt):

    players = session.query(Player).filter(filt)\
                                   .join(Replay).filter(team.filter)

    output = Series(dtype='UInt16')
    count = team.replay_count(session)

    for p in players:
        off_set_time = p.replay.gameStart
        for prop in getattr(p, prop_name):
            time = timedelta(seconds=(prop.time - off_set_time))
            if time in output:
                output[time] += prop.increment
            else:
                output[time] = prop.increment

    if count > 0:
        output = output / count

    return output


def player_heroes(session, team, nHeroes=10, summarise=False,
                  r_filt=None, p_filt=None, limit=None, enforce_team=False):
    player_series = []

    # if r_filt is None:
    #     r_filt = team.filter
    # else:
    #     r_filt = and_(team.filter, r_filt)

    if enforce_team:
        if r_filt is not None:
            r_filt = and_(team.filter, r_filt)
        else:
            r_filt = team.filter

    for player in team.players:

        pid = player.player_id

        if p_filt is None:
            p_f = Player.steamID == pid
        else:
            p_f = and_(Player.steamID == pid, p_filt)

        replays = session.query(Replay)
        if r_filt is not None:
            replays = replays.filter(r_filt)

        if limit is not None:
            replays = replays.order_by(Replay.replayID.desc()).limit(limit)
        p_picks = session.query(Player.hero).filter(p_f)\
                                            .join(replays.subquery())

        p_picks = session.query(Player).filter(p_f)\
                                       .join(replays.subquery())

        p_res = Series(name=player.name, dtype='UInt16')
        pick: Player
        for pick in p_picks:
            # Check if the player is actually on the right team!
            if pick.replay.get_side(team) != pick.team:
                # print(f"[Player] Skipped {pick.steamID} in {pick.replayID} (wrong side).")
                continue
            if pick.hero in p_res:
                p_res[pick.hero] += 1
            else:
                p_res[pick.hero] = 1

        if summarise and len(p_res) > nHeroes:
            p_res.sort_values(ascending=False, inplace=True)
            other = p_res[nHeroes:].sum()
            p_res['Other'] = other
            p_res.sort_values(ascending=False, inplace=True)
            p_res = p_res[:nHeroes + 1]
        else:
            p_res.sort_values(ascending=False, inplace=True)
            p_res = p_res.head(nHeroes)

        player_series.append(p_res)

    return concat(player_series, axis=1, sort=True).fillna(0)


def player_heroes2(team_players:TeamPlayerContainer, require_team: bool = False) -> DataFrame:
    player_map = {
        team_players.team.players[i].player_id: team_players.team.players[i].name
        for i in range(5)
    }
    if require_team:
        heroes = [
            {"hero": p.item.hero, "name": player_map[p.item.steamID],
            "count": 1}
            for p in team_players.players if p.on_team
        ]
    else:
        heroes = [
            {"hero": p.item.hero, "name": player_map[p.item.steamID],
            "count": 1}
            for p in team_players.players
        ]
    
    output = DataFrame(heroes)
    output = output.pivot_table(
        index="hero", columns="name", values="count",
        aggfunc="sum", fill_value=0)
    # Sort by player_map name order
    output = output[player_map.values()]
    
    return output

def player_heroes_independent(team: TeamInfo, min_time: datetime, max_time, session: Session) -> DataFrame:
    '''
    Get an rquery independant dataframe for hero counts.
    '''
    def _simple_count_timecut(df: DataFrame, min_time: datetime, max_time: datetime):
        '''
        Post processing helper for the team
        '''
        df['count'] = 1
        if max_time is None:
            df = df.loc[df.loc[:, 'endGameTime'] >= min_time]
        else:
            df = df.loc[df.loc[:, 'endGameTime'].between(min_time, max_time)]
        df = df[['hero', 'count']].groupby(['hero']).sum()
        # df.columns = df.columns.droplevel(1)

        return df
    player_proc = partial(_simple_count_timecut, min_time=min_time, max_time=max_time)

    comp_df = get_team_dataframes(
        team,
        [Player.hero, Player.endGameTime, Player.win], time_cut=min_time, post_process = player_proc,
        session=session
    )
    comp_df = concat(comp_df, axis=1).fillna(0)
    comp_df.columns = comp_df.columns.droplevel(1)
    
    return comp_df


def pick_context(hero, team, r_query, extra_p_filt=None, limit=None):
    output = DataFrame(columns=['Pick', 'Ban',
                                'Opponent Pick', 'Opponent Ban'])

    team_filter = or_(TeamSelections.teamID == team.team_id,
                      TeamSelections.stackID.in_([team.stack_id, team.extra_stackid]))
    pick_filter = TeamSelections.draft.any(and_(PickBans.hero == hero, PickBans.is_pick))
    pick_filter = and_(team_filter, pick_filter)
    if limit is not None:
        latest5 = [r.replayID for r in r_query.order_by(Replay.replayID.desc()).limit(limit)]
        pick_filter = and_(TeamSelections.replay_ID.in_(latest5), pick_filter)
    if extra_p_filt is not None:
        pick_filter = and_(pick_filter, extra_p_filt)
    replays = r_query.join(TeamSelections, TeamSelections.replay_ID == Replay.replayID).filter(pick_filter)

    output = {}
    for r in replays:
        found_hero = False
        for t in r.teams:
            if (t.teamID != team.team_id and
                t.stackID != team.stack_id and
                t.stackID != team.extra_stackid):
                opponent = True
            else:
                opponent = False
            picks_bans = [(x.hero, x.is_pick) for x in t.draft]
            for h_in, is_pick in picks_bans:
                if h_in == hero:
                    assert(not opponent)
                    found_hero = True
                    continue
                if not opponent:
                    if is_pick:
                        update = 'Pick'
                    else:
                        update = 'Ban'
                else:
                    if is_pick:
                        update = 'Opponent Pick'
                    else:
                        update = 'Opponent Ban'
                if h_in not in output:
                    output[h_in] = {
                        'Pick':0,
                        'Ban':0,
                        'Opponent Pick':0,
                        'Opponent Ban':0
                    }

                output[h_in][update] += 1
        if not found_hero:
            print(f"Failed to find {hero} in {r.replayID}")
            #raise AssertionError
        #assert(found_hero)

    out_df = DataFrame(output)

    return out_df.T


def player_position(session, r_query, team: TeamInfo, player_slot: int,
                    start: int, end: int, recent_limit=5):

    t_filter = ()
    if start is not None:
        t_filter += (PlayerStatus.game_time >= start,)
    if end is not None:
        t_filter += (PlayerStatus.game_time <= end,)

    def _process_side(side):
        steam_id = team.players[player_slot].player_id

        r_filter = Replay.get_side_filter(team, side)
        replays = r_query.filter(r_filter).subquery()
        replays_limited = r_query.filter(r_filter).order_by(Replay.replayID.desc()).limit(recent_limit).subquery()

        p_filter = t_filter + (PlayerStatus.steamID == steam_id,
                               PlayerStatus.team == side)

        player_q = session.query(PlayerStatus)\
                          .filter(*p_filter)\
                          .join(replays)

        player_q_limited = session.query(PlayerStatus)\
                                  .filter(*p_filter)\
                                  .join(replays_limited)

        return player_q, player_q_limited

    return _process_side(Team.DIRE), _process_side(Team.RADIANT)


def player_position_replays(session, r_query, start: int, end: int, extra_filter: tuple = None) -> DataFrame:
    '''
    More general player position table.
    start: int in seconds
    end: int in seconds
    extra_filter: tuple that is added to time filter
    '''
    filter = (PlayerStatus.game_time > start,
              PlayerStatus.game_time <= end)
    if extra_filter is not None:
        filter += extra_filter

    query = (
        session.query(PlayerStatus.xCoordinate, PlayerStatus.yCoordinate, PlayerStatus.team_id,
                      PlayerStatus.steamID, PlayerStatus.replayID, PlayerStatus.team, PlayerStatus.game_time)
               .filter(*filter)
               .join(r_query.subquery())
    )

    pos_table = read_sql(query.statement, session.bind)

    return pos_table



def player_position_replay_id(session, replay_id: int, start: int, end: int) -> DataFrame:
    '''
    More general player position table.
    start: int in seconds
    end: int in seconds
    '''
    filter = (
        PlayerStatus.replayID == replay_id,
        PlayerStatus.game_time > start,
        PlayerStatus.game_time <= end
        )

    # query = (
    #     session.query(PlayerStatus.xCoordinate, PlayerStatus.yCoordinate, PlayerStatus.team_id,
    #                   PlayerStatus.steamID, PlayerStatus.replayID, PlayerStatus.team, PlayerStatus.game_time)
    #            .filter(*filter)
    # )
    query = (
        session.query(PlayerStatus.xCoordinate, PlayerStatus.yCoordinate,
                      PlayerStatus.steamID, PlayerStatus.replayID)
               .filter(*filter)
    )

    pos_table = read_sql(query.statement, session.bind)

    return pos_table


def player_positioning_single(session, replay_id, team: TeamInfo, steam_id: int,
                              start: int, end: int, alive_only=None):
    t_filter = ()
    if start is not None:
        t_filter += (PlayerStatus.game_time >= start,)
    if end is not None:
        t_filter += (PlayerStatus.game_time <= end,)
    if alive_only is not None:
        t_filter += (PlayerStatus.is_alive == alive_only)

    # steam_id = team.players[player_slot].player_id
    p_filter = t_filter + (PlayerStatus.steamID == steam_id, PlayerStatus.replayID == replay_id)

    return session.query(PlayerStatus).filter(*p_filter)


def player_positioning_replay(session, replay_id, start: int, end: int, alive_only=None):
    t_filter = ()
    if start is not None:
        t_filter += (PlayerStatus.game_time >= start,)
    if end is not None:
        t_filter += (PlayerStatus.game_time <= end,)
    if alive_only is not None:
        t_filter += (PlayerStatus.is_alive == alive_only, )

    # steam_id = team.players[player_slot].player_id
    p_filter = t_filter + (PlayerStatus.replayID == replay_id, )

    return session.query(PlayerStatus).filter(*p_filter)


def closest_tower(position: tuple, tower_dict, scheme=['top', 'mid', 'bottom']):
    t_dist = 99999999999999
    name = "Fixme"
    for tower in scheme:
        t_cord = tower_dict[tower]
        if (dist := distance_between(position, t_cord)) < t_dist:
            t_dist = dist
            name = tower

    return name


def map_player_location_time(time_col, pid_col, rid_col, use_game_time=True, session=session):
    if use_game_time:
        tvar = PlayerStatus.game_time
    else:
        tvar = PlayerStatus.time
    x_col = []
    y_col = []
    for t, pid, rid in zip(time_col, pid_col, rid_col):
        status: PlayerStatus = session.query(PlayerStatus).filter(
            PlayerStatus.steamID == pid,
            PlayerStatus.replayID == rid,
            tvar == t
        ).one_or_none()
        x_col.append(status.xCoordinate)
        y_col.append(status.yCoordinate)

    return x_col, y_col


def get_player_hero(steam_id: int, replay_id: int, session=session):
    player: Player = session.query(Player).filter(
        Player.replayID == replay_id, Player.steamID == steam_id
    ).one_or_none()
    if player is None:
        print(f"Could not find player {steam_id} in {replay_id}")
    return FullNameMap.get(player.hero, player.hero)


def get_player_dataframe(
    steam_id: int, columns: list = None,
    time_cut: datetime = MAIN_TIME, session: Session = session) -> DataFrame:
    # Make sure its the 64bit id
    steam_id = convert_to_64_bit(steam_id)
    if columns is None:
        columns = [Player,]
    pquery = session.query(*columns).filter(
        Player.steamID == steam_id, Player.endGameTime >= time_cut
    )

    return read_sql(pquery.statement, session.bind)


from sqlalchemy.orm import Query
def get_player_dataframe_rquery(
    steam_id: int, r_query: Query, columns: list = None,
    session: Session = session
    ):
    # Make sure its the 64bit id
    steam_id = convert_to_64_bit(steam_id)
    if columns is None:
        columns = [Player,]
    pquery = (
        session.query(*columns)
        .join(r_query.subquery())
        .filter(Player.steamID == steam_id)
        )
    
    return read_sql(pquery.statement, session.bind)


def get_team_dataframes_rquery(
    team: TeamInfo, r_query: Query,
    columns: list = None, session: Session = session,
    post_process=None) -> dict:

    out_dict = {}
    p: TeamPlayer
    for p in team.players:
        df = get_player_dataframe_rquery(
            p.player_id, r_query, columns, session
        )
        if post_process is not None:
            df = post_process(df)
        out_dict[p.name] = df

    return out_dict


def get_team_dataframes(
    team: TeamInfo, columns: list = None,
    time_cut: datetime = MAIN_TIME, session: Session = session,
    post_process=None) -> dict:

    out_dict = {}
    p: TeamPlayer
    for p in team.players:
        df = get_player_dataframe(
            p.player_id, columns, time_cut, session
        )
        if post_process is not None:
            df = post_process(df)
        out_dict[p.name] = df

    return out_dict


def _heroes_post_process(df: DataFrame, min_time=ImportantTimes['PreviousFortnight']):
    '''
    Post processing helper for the team
    '''
    df['count'] = 1
    df = df.loc[df.loc[:, 'endGameTime'] >= min_time]
    df = df[['hero', 'count', 'win']].groupby(['hero']).sum()

    return df

def _update_post_process(df: DataFrame):
    '''
    Post process heroes but without grouping for update.
    '''
    df['count'] = 1
    df = df.sort_values(['endGameTime'], ascending=True)
    
    return df


def get_hero_winrate(
    player: TeamPlayer | int, hero: str, session: Session = session,
    min_time: datetime = None, max_time: datetime = None,
    r_query: Query = None) -> float:
    # Ensure player is a 64bit player/steam ID
    if type(player) is int:
        player = convert_to_64_bit(player)
    elif type(player) is TeamPlayer:
        player = player.player_id
    p_query = session.query(Player).filter(
        Player.steamID == player, Player.hero == hero)

    if r_query is not None:
        p_query = p_query.join(r_query.subquery())
    
    if min_time is not None and max_time is not None:
        p_query = p_query.filter(Player.endGameTime.between(
            min_time, max_time
        ))
    elif min_time is not None:
        p_query = p_query.filter(Player.endGameTime >= min_time)
    elif max_time is not None:
        p_query = p_query.filter(Player.endGameTime <= max_time)

    tot_games = p_query.count()
    if tot_games == 0:
        return None
    pwins_query = p_query.filter(Player.win == True)
    wins = pwins_query.count()
    
    return wins/tot_games


def get_hero_picks(
    player: TeamPlayer | int, hero: str, session: Session = session,
    min_time: datetime = None, max_time: datetime = None,
    r_query: Query = None) -> float:
    # Ensure player is a 64bit player/steam ID
    if type(player) is int:
        player = convert_to_64_bit(player)
    elif type(player) is TeamPlayer:
        player = player.player_id
    p_query = session.query(Player).filter(
        Player.steamID == player, Player.hero == hero)

    if r_query is not None:
        p_query = p_query.join(r_query.subquery())
    
    if min_time is not None and max_time is not None:
        p_query = p_query.filter(Player.endGameTime.between(
            min_time, max_time
        ))
    elif min_time is not None:
        p_query = p_query.filter(Player.endGameTime >= min_time)
    elif max_time is not None:
        p_query = p_query.filter(Player.endGameTime <= max_time)

    tot_games = p_query.count()
    
    return tot_games