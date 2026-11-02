def do_pregame_routes(team: TeamInfo, r_query, metadata: dict,
                      update_dire: bool, update_radiant: bool, limit=None,
                      cache=True):
    d_replays, r_replays = get_side_replays(r_query, session, team)
    d_replays = d_replays.order_by(Replay.replayID.desc())
    r_replays = r_replays.order_by(Replay.replayID.desc())

    plot_base = Path(PLOT_BASE_PATH)
    team_path: Path = plot_base / team.name / metadata['name']
    team_path.mkdir(parents=True, exist_ok=True)
    (team_path / 'dire').mkdir(parents=True, exist_ok=True)
    (team_path / 'radiant').mkdir(parents=True, exist_ok=True)

    fig = plt.figure(figsize=(7, 7))
    cache_dire = Path(StaticAnalysis.CONFIG['cache']["CACHE"])

    def _process_side(replays, side: Team):
        s_string = "dire" if side == Team.DIRE else "radiant"
        saved_paths = []
        r: Replay
        i = 0
        for r in replays:
            # if not is_full_replay(session, r):
            #     continue
            if not has_wards(session, r):
                continue
            if limit is not None and i >= limit:
                break
            r_file = f"{r.replayID}_route_{s_string}.png"
            cache_path = cache_dire / r_file
            destination = team_path / s_string / f"pregame_{r.replayID}.png"

            if cache and destination.exists():
                saved_paths.append(str(destination.relative_to(plot_base)))
                continue
            elif cache and cache_path.exists():
                shutil.copyfile(cache_path, destination)
                saved_paths.append(str(destination.relative_to(plot_base)))
            else:
                plot_pregame_players(r, team, side, session, team_session, fig)
                fig.tight_layout()
                fig.savefig(cache_path)
                shutil.copyfile(cache_path, destination)
                saved_paths.append(str(destination.relative_to(plot_base)))
                fig.clf()
            i += 1
        return saved_paths

    if update_dire:
        metadata[f'pregame_routes_dire'] = _process_side(d_replays, Team.DIRE)
    if update_radiant:
        metadata[f'pregame_routes_radiant'] = _process_side(r_replays, Team.RADIANT)

    return metadata