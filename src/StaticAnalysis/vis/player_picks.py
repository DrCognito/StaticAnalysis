def do_player_picks(team: TeamInfo, metadata: dict,
                    postfix='',
                    mintime=None, maxtime=None):
    team_path = Path(PLOT_BASE_PATH) / team.name / metadata['name']
    team_path.mkdir(parents=True, exist_ok=True)

    fig = plt.figure()
    fig.set_size_inches(8.27, 11.69)

    # hero_picks_df = player_heroes(session, team, r_filt=r_filter, limit=limit, summarise=False)
    hero_picks_df = player_heroes_independent(team, mintime, maxtime, session)
    axes_first = fig.subplots(5)

    extra = plot_player_heroes(hero_picks_df, axes_first)
    axes_first[0].set_title("Matches")
    # fig.tight_layout(h_pad=2.0)
    output = team_path / f'hero_picks{postfix}.png'
    # fig.savefig(output, bbox_extra_artists=extra, bbox_inches='tight', dpi=200)
    # fig.tight_layout(w_pad=1.22, h_pad=2.5)
    fig.subplots_adjust(wspace=0.04, left=0.06, right=0.94, top=0.97, bottom=0.04)
    # fig.tight_layout()
    # fig.savefig(output, bbox_inches="tight", bbox_extra_artists=extra)
    # fig.savefig(output, bbox_extra_artists=extra)
    fig.savefig(output)
    fig.clf()
    relpath = str(output.relative_to(Path(PLOT_BASE_PATH)))
    metadata[f'plot_hero_picks{postfix}'] = relpath

    return metadata