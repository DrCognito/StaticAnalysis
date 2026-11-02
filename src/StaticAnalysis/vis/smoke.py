def do_smoke(team: TeamInfo, r_query, metadata: dict,
             update_dire=True, update_radiant=True):
    '''Makes plots for smoke starting points in r_query.
       Separate plots are made for a number of times.
       update_dire and update_radiant control updating specific side.
    '''
    if not update_dire and not update_radiant:
        return metadata

    team_path = Path(PLOT_BASE_PATH) / team.name / metadata['name']
    (team_path / 'dire').mkdir(parents=True, exist_ok=True)
    (team_path / 'radiant').mkdir(parents=True, exist_ok=True)
    time_pairs = [
        (-10*60, 0*60),
        (8*60, 15*60),
    ]

    vmin, vmax = (1, 5)

    time_titles = [
        'Pre-Game',
        '8 mins to 15 mins',
    ]
    s_dire, s_radiant = get_smoke(r_query, session, team)

    def _plot_time_slice(times, title, data, axis):
        data_slice = data.loc[(data['game_start_time'] > times[0]) &
                              (data['game_start_time'] <= times[1])]
        if data_slice['xCoordinate'].isnull().all():
            return
        axis = plot_object_position(data_slice, bins=16, ax_in=axis,
                                    vmin=vmin, vmax=vmax)
        axis.set_title(title)
    
    def _plot_time_slice(times, title, data, axis):
        data = get_smoke_table_replays(
                r_query, team, side, session, team_session,
                times[0], times[1]
                )
        axis = plot_object_position(data_slice, bins=16, ax_in=axis,
                                    vmin=vmin, vmax=vmax)
        axis.set_title(title)

    def _process_side(query, side: Team):
        fig, axList = plt.subplots(1, 2, figsize=(12, 6))

        for tpair, title, axe in zip(time_pairs, time_titles, axList):
            df = get_smoke_table_replays(
                r_query, team, side, session, team_session,
                tpair[0], tpair[1]
                )
            if df.empty:
                axe.text(0.5, 0.5, "No Data", fontsize=18,
                      horizontalalignment='center',
                      verticalalignment='center')
                axe.set_title(title)
                axe.yaxis.set_ticks([])
                axe.xaxis.set_ticks([])
            else:
                df['xCoordinate'] = df.loc[:, 'averageXCoordinateStart']
                df['yCoordinate'] = df.loc[:, 'averageYCoordinateStart']
                axe = plot_object_position(
                    df,
                    bins=16, ax_in=axe,
                    vmin=vmin, vmax=vmax
                    )
                axe.set_title(title)

        team_str = 'dire' if side == Team.DIRE else 'radiant'
        output = team_path / '{}/smoke_summary.jpg'.format(team_str)
        fig.tight_layout()
        fig.subplots_adjust(wspace=0.05)
        fig.savefig(output)
        plt.close(fig)
        relpath = str(output.relative_to(Path(PLOT_BASE_PATH)))
        metadata['plot_smoke_{}'.format(team_str)] = relpath
        
        # Smoke tables
        metadata[f'table_smoke_{team_str}'] = {}
        for tpair, title in zip(time_pairs, time_titles):
            df = get_smoked_player_table(
                r_query, team, side, session, team_session,
                tpair[0], tpair[1]
                )
            if df.empty:
                metadata[f'table_smoke_{team_str}'][title] = None
            else:
                metadata[f'table_smoke_{team_str}'][title] = df.to_html()

    if update_dire:
        _process_side(s_dire, Team.DIRE)
    if update_radiant:
        _process_side(s_radiant, Team.RADIANT)

    return metadata