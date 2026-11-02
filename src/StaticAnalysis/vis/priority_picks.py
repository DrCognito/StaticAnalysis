def do_priority_picks(team, r_query, metadata):
    team_path = Path(PLOT_BASE_PATH) / team.name / metadata['name']
    team_path.mkdir(parents=True, exist_ok=True)
    output = team_path / "pick_priority.png"

    fig = plt.figure()
    fig = priority_picks_double(team, r_query, fig, nHeroes=10)
    fig.tight_layout(w_pad=1.22, h_pad=2.5)
    fig.savefig(output, bbox_inches="tight")
    relpath = str(output.relative_to(Path(PLOT_BASE_PATH)))
    metadata['pick_priority'] = relpath
    fig.clf()

    return metadata