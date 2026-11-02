def do_statistics(team: TeamInfo, r_query, table=True):
    win_rate_df = win_rate_table(r_query, team)
    win_rate_df = win_rate_df.fillna(0)
    win_rate_df = win_rate_df.round(2)

    main_str = [
        f"{win_rate_df.loc['Radiant']['All']:.0f} games Radiant ({win_rate_df.loc['Radiant']['All Percent']}% win rate)<br>",
        f"{win_rate_df.loc['Dire']['All']:.0f} games Dire ({win_rate_df.loc['Dire']['All Percent']}% win rate)<br>",
        "<br>",
        f"{win_rate_df.loc['All']['First']:.0f} games 1st Pick ({win_rate_df.loc['All']['First Pick Percent']}% win Rate)<br>",
        f"{win_rate_df.loc['All']['Second']:.0f} games 2nd Pick ({win_rate_df.loc['All']['Second Pick Percent']}% win rate)<br>",
        "<br>"
    ]
    win_rate_df['Matches'] = win_rate_df['All'].astype(float).astype(int)
    # win_rate_df['Matches'] = win_rate_df['Matches'].replace('.0', '')
    if table:
        main_str = [
            win_rate_df[['First Pick Percent', 'Second Pick Percent', 'Matches']].to_html(),
            "<br>",
            *main_str
        ]
    return '\n'.join(main_str)


def do_general_stats(team: TeamInfo, time: datetime, args: argparse.Namespace,
                     replay_list=None):
    extra_stackid = args.extra_stackid
    if extra_stackid is not None:
        team.extra_stackid = extra_stackid
    r_filter = Replay.endTimeUTC >= time

    if replay_list:
        r_filter = or_(and_(Replay.replayID.in_(replay_list), r_filter), r_filter)
    try:
        r_query = team.get_replays(session).filter(r_filter)
    except SQLAlchemyError as e:
        LOG.opt(exception=True).error("Failed to retrieve replays for team {}".format(team.name))
        # LOG.error(e)
        quit()

    return do_statistics(team, r_query, table=False)