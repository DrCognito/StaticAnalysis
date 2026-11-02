def do_wards(team: TeamInfo, r_query,
             metadata: dict,
             update_dire=True, update_radiant=True,
             replay_limit=None):

    if not update_dire and not update_radiant:
        return metadata
    team_path = Path(PLOT_BASE_PATH) / team.name / metadata['name']
    (team_path / 'dire').mkdir(parents=True, exist_ok=True)
    (team_path / 'radiant').mkdir(parents=True, exist_ok=True)
    vmin, vmax = (1, 5)

    wards_dire, wards_radiant = get_ptbase_tslice(session, r_query, team=team,
                                                  Type=Ward,
                                                  start=-2*60,
                                                  end=None,
                                                  replay_limit=replay_limit)
    wards_dire = wards_dire.filter(Ward.ward_type == WardType.OBSERVER)
    wards_radiant = wards_radiant.filter(Ward.ward_type == WardType.OBSERVER)
    metadata['plot_ward_names'] = [
        "Pregame",
        "0 to 7 mins",
        "7 to 15 mins",
        "15 to 20 mins",
        ">20 mins",
        ]
    fig, _ = plt.subplots(figsize=(10, 10))
    fig.clf()

    def _plot_wards(data: DataFrame, p_out: Path):
        plot_object_position(data, fig_in=fig, vmin=vmin, vmax=vmax)
        fig.tight_layout()
        fig.savefig(p_out)
        fig.clf()
        return

    if update_dire:
        metadata['plot_ward_dire'] = []
        output = team_path / 'dire'
        ward_df = dataframe_xy_time(wards_dire, Ward, session)

        p_out = output / 'wards_pregame.jpg'
        _plot_wards(ward_df.loc[ward_df['game_time'] <= 0], p_out)
        relpath = p_out.relative_to(Path(PLOT_BASE_PATH))
        metadata['plot_ward_dire'].append(str(relpath))

        p_out = output / 'wards_0to7.jpg'
        _plot_wards(ward_df.loc[(ward_df['game_time'] > 0) &
                                (ward_df['game_time'] <= 7*60)],
                    p_out)
        relpath = (p_out).relative_to(Path(PLOT_BASE_PATH))
        metadata['plot_ward_dire'].append(str(relpath))

        p_out = output / 'wards_7to15.jpg'
        _plot_wards(ward_df.loc[(ward_df['game_time'] > 7*60) &
                                (ward_df['game_time'] <= 15*60)],
                    p_out)
        relpath = (p_out).relative_to(Path(PLOT_BASE_PATH))
        metadata['plot_ward_dire'].append(str(relpath))
        
        p_out = output / 'wards_15to20.jpg'
        _plot_wards(ward_df.loc[(ward_df['game_time'] > 15*60) &
                                (ward_df['game_time'] <= 20*60)],
                    p_out)
        relpath = (p_out).relative_to(Path(PLOT_BASE_PATH))
        metadata['plot_ward_dire'].append(str(relpath))

        p_out = output / 'wards_gt20.jpg'
        _plot_wards(ward_df.loc[(ward_df['game_time'] > 20*60)],
                    p_out)
        relpath = (p_out).relative_to(Path(PLOT_BASE_PATH))
        metadata['plot_ward_dire'].append(str(relpath))

    if update_radiant:
        metadata['plot_ward_radiant'] = []
        output = team_path / 'radiant'
        ward_df = dataframe_xy_time(wards_radiant, Ward, session)

        p_out = output / 'wards_pregame.jpg'
        _plot_wards(ward_df.loc[ward_df['game_time'] <= 0], p_out)
        relpath = p_out.relative_to(Path(PLOT_BASE_PATH))
        metadata['plot_ward_radiant'].append(str(relpath))

        p_out = output / 'wards_0to7.jpg'
        _plot_wards(ward_df.loc[(ward_df['game_time'] > 0) &
                                (ward_df['game_time'] <= 7*60)],
                    p_out)
        relpath = (p_out).relative_to(Path(PLOT_BASE_PATH))
        metadata['plot_ward_radiant'].append(str(relpath))

        p_out = output / 'wards_7to15.jpg'
        _plot_wards(ward_df.loc[(ward_df['game_time'] > 7*60) &
                                (ward_df['game_time'] <= 15*60)],
                    p_out)
        relpath = (p_out).relative_to(Path(PLOT_BASE_PATH))
        metadata['plot_ward_radiant'].append(str(relpath))
        
        p_out = output / 'wards_15to20.jpg'
        _plot_wards(ward_df.loc[(ward_df['game_time'] > 15*60) &
                                (ward_df['game_time'] <= 20*60)],
                    p_out)
        relpath = (p_out).relative_to(Path(PLOT_BASE_PATH))
        metadata['plot_ward_radiant'].append(str(relpath))

        p_out = output / 'wards_gt20.jpg'
        _plot_wards(ward_df.loc[(ward_df['game_time'] > 20*60)],
                    p_out)
        relpath = (p_out).relative_to(Path(PLOT_BASE_PATH))
        metadata['plot_ward_radiant'].append(str(relpath))

    return metadata


def do_wards_separate(team: TeamInfo, r_query,
                      metadata: dict,
                      update_dire=True, update_radiant=True,
                      time_range=(-2*60, 20*60),
                      limit=None):
    """Plots per replay ward plots and returns assosciated metadata for a query.

    Arguments:
        team {TeamInfo} -- TeamInfo object corresponding to processing team.
        r_query {[type]} -- Fitlered query for replays containing team.
        metadata {dict} -- Metadata dictionary to be accessed and returned.

    Keyword Arguments:
        update_dire {bool} -- Process dire replays for team. (default: {True})
        update_radiant {bool} -- Process radiant replays for team. (default: {True})
    """
    if not update_dire and not update_radiant:
        return metadata
    team_path: Path = Path(PLOT_BASE_PATH) / team.name
    dire_loc: Path = team_path / "wards"
    radiant_loc: Path = team_path / "wards"
    (team_path / 'wards').mkdir(parents=True, exist_ok=True)

    # fig, ax = plt.subplots(figsize=(10, 13))
    fig = plt.figure(figsize=(10, 13))
    fig.set_tight_layout(True)
    # Get width only once as subsequent widths are weird!
    fixed_width = None

    def _get_ax_size(ax_in, fig_in):
        bbox = ax_in.get_window_extent()\
                    .transformed(fig_in.dpi_scale_trans.inverted())
        width, height = bbox.width, bbox.height
        width *= fig_in.dpi
        height *= fig_in.dpi
        return width, height

    def _process_ward_replay(side: Team, r_query, replay_id,
                             time_range=(-2*60, 20*60)):
        nonlocal fixed_width
        nonlocal fig
        # fig.clf('reset')
        # fig = plt.gcf()
        # ax = plt.gca()
        ax = fig.subplots()
        if side == Team.DIRE:
            outloc = dire_loc / (str(replay_id) + ".png")
            r_name = "Opposition"
            d_name = team.name
        else:
            outloc = radiant_loc / (str(replay_id) + ".png")
            d_name = "Opposition"
            r_name = team.name

        if outloc.exists():
            return str(outloc.relative_to(Path(PLOT_BASE_PATH)))

        r_query = r_query.filter(Replay.replayID == replay_id)
        try:
            wards = get_ptbase_tslice_side(session, r_query, team=team,
                                           Type=Ward,
                                           side=side,
                                           start=-2*60, end=20*60)
        except LookupError as e:
            LOG.error(f"Failed to process slice! wards for. Error:\n{e}")
        wards = wards.filter(Ward.ward_type == WardType.OBSERVER)

        data = build_ward_table(wards, session, team_session, team)
        if data.empty:
            LOG.warning(f"Ward table empty! {replay_id}: {side}")
            return None
        # fig, ax = plt.subplots(figsize=(10, 13))
        if fixed_width is None:
            fixed_width, _ = _get_ax_size(ax, fig)
        extras = plot_eye_scatter(data, ax, size=(18, 14))
        drafts = plot_drafts_above(r_query, ax, fixed_width,
                                   r_name=r_name,
                                   d_name=d_name)
        ax.text(s=str(replay_id), x=0, y=0,
                ha='left', va='bottom', zorder=5,
                path_effects=[PathEffects.withStroke(linewidth=3,
                              foreground="w")],
                color='black',
                transform=ax.transAxes)
        # fig.set_tight_layout(True)
        fig.tight_layout(pad=2.0)
        # fig.savefig(outloc, bbox_extra_artists=(*drafts, *extras))
        fig.savefig(outloc)
        # for a in fig.axes:
        #     a.cla()
        fig.clf()
        return str(outloc.relative_to(Path(PLOT_BASE_PATH)))

    def _process_side(side: Team, replays):
        if limit is not None:
            r_ids = replays.with_entities(Replay.replayID).limit(limit)
        else:
            r_ids = replays.with_entities(Replay.replayID)
        if side == Team.DIRE:
            out_key = "wards_dire"
        else:
            out_key = "wards_radiant"
        metadata[out_key] = {}
        r: Replay
        for r, in r_ids:
            # try:
            new_plot = _process_ward_replay(side, r_query, r,
                                            time_range)
            fig.clf()
            if new_plot is not None:
                metadata[out_key][r] = new_plot

    d_replays, r_replays = get_side_replays(r_query, session, team)
    d_replays = d_replays.order_by(Replay.replayID.desc())
    r_replays = r_replays.order_by(Replay.replayID.desc())
    if update_dire:
        _process_side(Team.DIRE, d_replays)
    if update_radiant:
        _process_side(Team.RADIANT, r_replays)

    return metadata