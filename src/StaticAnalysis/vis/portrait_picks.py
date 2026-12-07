from datetime import datetime
from functools import partial
from pathlib import Path

from herotools.important_times import (
    default_time_labels,
    default_time_list,
)
from pandas import DataFrame, IntervalIndex, cut
from propubs.libs.vis_comp import (
    process_team_portraits,
)
from sqlalchemy.orm import Query, Session

from StaticAnalysis import CONFIG, session
from StaticAnalysis.analysis.Player import (
    _heroes_post_process,
    _update_post_process,
    get_hero_picks,
    get_hero_winrate,
    get_team_dataframes,
    get_team_dataframes_rquery,
)
from StaticAnalysis.lib.team_info import TeamInfo, TeamPlayer
from StaticAnalysis.replays.Player import Player
from StaticAnalysis.replays.player_container import TeamPlayerContainer

DRAFT_TIME_LABELS = default_time_labels
DRAFT_TIME_LIST = default_time_list
PORTAIT_PUB_LABELS = default_time_labels
PORTAIT_PUB_LIST = default_time_list
PLOT_BASE_PATH = CONFIG['output']['PLOT_OUTPUT']

def do_portrait_picks(
    team: TeamInfo, metadata: dict, r_query: Query, use_team=False,
    min_time: datetime | None = None
    ) -> dict:
    team_path = Path(PLOT_BASE_PATH) / team.name / metadata['name']
    team_path.mkdir(parents=True, exist_ok=True)

    # Set our comp post proc with a minimum time!
    # This sets the limit for table, 14 days, 31 days etc.
    hero_proc = partial(_heroes_post_process, min_time=DRAFT_TIME_LIST[0])
    table_cols = [Player.hero, Player.win, Player.endGameTime]
    if use_team:
        comp_df = get_team_dataframes_rquery(
            team, r_query,
            table_cols, session, hero_proc
        )
    else:
        comp_df = get_team_dataframes(
            team, table_cols, min_time,
            session, hero_proc
        )

    def add_extra_cols(
        player: TeamPlayer | int, df: DataFrame, session: Session = session,
        r_query: Query = None, time_list=DRAFT_TIME_LIST, min_time=None) -> DataFrame:
        if df.empty:
            return df
        if min_time is not None:
            if time_list[1] < min_time:
                min1 = min_time
            else:
                min1 = time_list[1]
            if time_list[0] < min_time:
                min0 = min_time
            else:
                min0 = time_list[0]
        else:
            min1 = time_list[1]
            min0 = time_list[2]
        # Currently hardcoded as:
        # 0: Oldest, 1: Mid value: 2: Now
        df['1bin winrate'] = df.index.map(
            lambda x : get_hero_winrate(
                player, x, session,
                min1, time_list[2],
                r_query
                )
        )
        df['1bin picks'] = df.index.map(
        lambda x : get_hero_picks(
            player, x, session,
            min1, time_list[2],
            r_query
            )
        )

        df['2bin winrate'] = df.index.map(
            lambda x : get_hero_winrate(
                player, x, session,
                min0, time_list[2],
                r_query
                )
        )

        return df
    # Add the winrate columns by player
    for p in team.players:
        df = comp_df.get(p.name)
        if df is not None:
            if use_team:
                add_extra_cols(p, df, r_query=r_query)
            else:
                add_extra_cols(p, df, min_time=min_time)

    # Uses MAIN_TIME to get the missing comp heroes
    update_df = get_team_dataframes(
        team,
        table_cols, post_process = _update_post_process)
    full_table = process_team_portraits(
        team,
        comp_df,
        update_df,
        time_labels=PORTAIT_PUB_LABELS,
        time_list=PORTAIT_PUB_LIST,
        comp_time_label=DRAFT_TIME_LABELS
    )
    output = team_path / 'hero_picks_portrait.png'
    full_table.save(output)
    relpath = str(output.relative_to(Path(PLOT_BASE_PATH)))
    metadata['hero_picks_portrait'] = relpath

    return metadata


def portrait_pick_compdf(
    team: TeamInfo, r_query: Query, use_team=False,
    min_time: datetime | None = None, time_list: list[datetime] = DRAFT_TIME_LIST
    ) -> dict[str,DataFrame]:

    # Set our comp post proc with a minimum time!
    # This sets the limit for table, 14 days, 31 days etc.
    hero_proc = partial(_heroes_post_process, min_time=time_list[0])
    table_cols = [Player.hero, Player.win, Player.endGameTime]
    if use_team:
        comp_df = get_team_dataframes_rquery(
            team, r_query,
            table_cols, session, hero_proc
        )
    else:
        comp_df = get_team_dataframes(
            team, table_cols, min_time,
            session, hero_proc
        )

    def add_extra_cols(
        player: TeamPlayer | int, df: DataFrame, session: Session = session,
        r_query: Query | None = None, min_time=None) -> DataFrame:
        if df.empty:
            return df
        if min_time is not None:
            if time_list[1] < min_time:
                min1 = min_time
            else:
                min1 = time_list[1]
            if time_list[0] < min_time:
                min0 = min_time
            else:
                min0 = time_list[0]
        else:
            min1 = time_list[1]
            min0 = time_list[2]
        # Currently hardcoded as:
        # 0: Oldest, 1: Mid value: 2: Now
        df['1bin winrate'] = df.index.map(
            lambda x : get_hero_winrate(
                player, x, session,
                min1, time_list[2],
                r_query
                )
        )
        df['1bin picks'] = df.index.map(
        lambda x : get_hero_picks(
            player, x, session,
            min1, time_list[2],
            r_query
            )
        )

        df['2bin winrate'] = df.index.map(
            lambda x : get_hero_winrate(
                player, x, session,
                min0, time_list[2],
                r_query
                )
        )

        return df
    # Add the winrate columns by player
    for p in team.players:
        df = comp_df.get(p.name)
        if df is not None:
            if use_team:
                add_extra_cols(p, df, r_query=r_query)
            else:
                add_extra_cols(p, df, min_time=min_time)

    # Uses MAIN_TIME to get the missing comp heroes
    # update_df = get_team_dataframes(
    #     team,
    #     table_cols, post_process = _update_post_process)


    return comp_df


def portrait_player_heroes(
    team_players:TeamPlayerContainer,
    time_list = list[datetime],
    require_team: bool = False) -> DataFrame:
    player_map = {
        team_players.team.players[i].player_id: team_players.team.players[i].name
        for i in range(5)
    }
    if require_team:
        heroes = [
            {"hero": p.item.hero, "name": player_map[p.item.steamID],
            "count": 1, "time":p.time, "win": int(p.win)}
            for p in team_players.players if p.on_team
        ]
    else:
        heroes = [
            {"hero": p.item.hero, "name": player_map[p.item.steamID],
            "count": 1, "time":p.time, "win": int(p.win)}
            for p in team_players.players
        ]

    output = DataFrame(heroes)
    # Bin the times
    time_break = IntervalIndex.from_breaks(time_list)
    output['time_bin'] = cut(output['time'], time_break)

    output = output.pivot_table(
        index=["name", "hero",],
        columns="time_bin",
        values=["count", "win"],
        aggfunc="sum", observed=True
    )
    # Add both column and sort_index (columns) for perf
    output.loc[:, ("count", "Both")] = output.loc[:,("count",)].sum(axis=1)
    output = output.sort_index(axis=1)
    output.loc[:, ("win", "Both")] = output.loc[:,("win",)].sum(axis=1)
    output = output.sort_index(axis=1)
    # Add the winrates column
    for _, t in output.columns:
        output.loc[:,("winrate", t)] = output.xs(t, level=1, axis=1).apply(
            lambda x:x["win"] / x["count"]*100.0,
            axis=1
        )
    output = output.dropna()
    return output
