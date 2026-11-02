from functools import partial

def do_portrait_picks(
    team: TeamInfo, metadata: dict, r_query: Query, use_team=False,
    min_time: datetime = None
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
    output = team_path / f'hero_picks_portrait.png'
    full_table.save(output)
    relpath = str(output.relative_to(Path(PLOT_BASE_PATH)))
    metadata['hero_picks_portrait'] = relpath
    
    return metadata