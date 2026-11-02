def do_positioning(team: TeamInfo, r_query,
                   start: int, end: int,
                   metadata: dict,
                   update_dire=True, update_radiant=True,
                   positions=(0, 1, 2, 3, 4),
                   recent_limit=5):
    '''Make the positioning plots between start and end times for
       positions in r_query.
       update_dire and update_radiant control updating specific side.
       NOTE: Positions are zero based!
    '''
    if not update_dire and not update_radiant:
        return metadata
    metadata['player_names'] = []

    if update_dire:
        metadata['plot_pos_dire'] = []
    if update_radiant:
        metadata['plot_pos_radiant'] = []
    team_path: Path = Path(PLOT_BASE_PATH) / team.name / metadata['name']
    team_path.mkdir(parents=True, exist_ok=True)
    (team_path / 'dire').mkdir(parents=True, exist_ok=True)
    (team_path / 'radiant').mkdir(parents=True, exist_ok=True)

    for pos in (posbar := tqdm(positions, position=3, leave=False)):
        if pos >= len(team.players):
            LOG.error("Position {} is out of range for {}"
                  .format(pos, team.name))
        p_name = team.players[pos].name
        posbar.set_description(p_name)
        metadata['player_names'].append(p_name)
        (pos_dire, pos_dire_limited),\
            (pos_radiant, pos_radiant_limited) = player_position(session, r_query, team,
                                                                 player_slot=pos,
                                                                 start=start, end=end,
                                                                 recent_limit=recent_limit)
        if update_dire:
            fig, axes = plt.subplots(1, 2, figsize=(15, 10))

            output = team_path / 'dire' / (p_name + '.jpg')

            pos_dire_df = dataframe_xy(pos_dire, PlayerStatus, session)
            if pos_dire_df.empty:
                LOG.warning("No data for {} on Dire.".format(team.players[pos].name))
            vmin, vmax = get_binning_percentile_xy(pos_dire_df)
            vmin = max(1.0, vmin)
            axis = plot_object_position(pos_dire_df,
                                        bins=64, fig_in=fig, ax_in=axes[0],
                                        vmin=vmin, vmax=vmax)

            pos_dire_limited_df = dataframe_xy(pos_dire_limited, PlayerStatus, session)
            if pos_dire_limited_df.empty and not pos_dire_df.empty:
                LOG.warning(f"No data for {team.players[pos].name} on Dire for limited ({recent_limit}).")
            vmin, vmax = get_binning_percentile_xy(pos_dire_limited_df)
            vmin = max(1.0, vmin)
            axis = plot_object_position(pos_dire_limited_df,
                                        bins=64, ax_in=axes[1],
                                        vmin=vmin, vmax=vmax)
            axis.set_title('Latest 5 games')

            fig.tight_layout()
            fig.savefig(output, bbox_inches='tight')
            relpath = str(output.relative_to(Path(PLOT_BASE_PATH)))
            metadata['plot_pos_dire'].append(relpath)

            fig.clf()

        if update_radiant:
            fig, axes = plt.subplots(1, 2, figsize=(15, 10))

            output = team_path / 'radiant' / (p_name + '.jpg')

            pos_radiant_df = dataframe_xy(pos_radiant, PlayerStatus, session)
            if pos_radiant_df.empty:
                LOG.warning("No data for {} on Radiant.".format(team.players[pos].name))
            vmin, vmax = get_binning_percentile_xy(pos_radiant_df)
            vmin = max(1.0, vmin)
            axis = plot_object_position(pos_radiant_df,
                                        bins=64, fig_in=fig, ax_in=axes[0],
                                        vmin=vmin, vmax=vmax)

            # pos_radiant_limited = pos_radiant_limited.filter(ancient_filter)
            pos_radiant_limited_df = dataframe_xy(pos_radiant_limited, PlayerStatus, session)
            if pos_radiant_limited_df.empty and not pos_radiant_df.empty:
                LOG.warning(f"No data for {team.players[pos].name} on Radiant for limited ({recent_limit}).")
            vmin, vmax = get_binning_percentile_xy(pos_radiant_limited_df)
            vmin = max(1.0, vmin)
            axis = plot_object_position(pos_radiant_limited_df,
                                        bins=64, ax_in=axes[1],
                                        vmin=vmin, vmax=vmax)
            axis.set_title('Latest 5 games')
            fig.tight_layout()
            fig.savefig(output, bbox_inches='tight')
            relpath = str(output.relative_to(Path(PLOT_BASE_PATH)))
            metadata['plot_pos_radiant'].append(relpath)
            fig.clf()
    # fig.clf()
    return metadata