from collections import defaultdict
from datetime import timedelta
from itertools import chain
# from typing import List

from herotools.HeroTools import heroShortName
from pandas import DataFrame, Grouper, Series, concat
from sqlalchemy import and_
from sqlalchemy.orm import Query, Session

from StaticAnalysis.lib.team_info import TeamInfo
from StaticAnalysis.replays.Replay import Replay, Team
from StaticAnalysis.replays.replay_container import ReplayContainer
from StaticAnalysis.replays.Rune import RuneID
from StaticAnalysis.replays.Smoke import Smoke
from StaticAnalysis.replays.TeamSelections import PickBans


def win_rate_table(r_query, team):

    def _process_replays(r_in, side):
        firsttotal = 0
        firstwins = 0
        secondtotal = 0
        secondwins = 0

        for game in r_in:
            is_first = game.first_pick() == side
            if side == game.winner:
                if is_first:
                    firstwins += 1
                else:
                    secondwins += 1
            if is_first:
                firsttotal += 1
            else:
                secondtotal += 1
        output = Series(dtype='UInt16')
        output['First Wins'] = firstwins
        output['First Losses'] = firsttotal - firstwins
        output['Second Wins'] = secondwins
        output['Second Losses'] = secondtotal - secondwins
        output['All Wins'] = output['First Wins'] + output['Second Wins']
        output['All Losses'] = output['First Losses'] + output['Second Losses']
        return output

    output = DataFrame(columns=['Dire', 'Radiant'])

    f_dire = Replay.get_side_filter(team, Team.DIRE)
    r_dire = r_query.filter(f_dire)
    output['Dire'] = _process_replays(r_dire, Team.DIRE)

    f_radiant = Replay.get_side_filter(team, Team.RADIANT)
    r_radiant = r_query.filter(f_radiant)
    output['Radiant'] = _process_replays(r_radiant, Team.RADIANT)
    output['All'] = output['Dire'] + output['Radiant']
    output.loc['First Pick'] = output.loc['First Wins']/\
                               (output.loc['First Wins'] + output.loc['First Losses'])
    output.loc['Second Pick'] = output.loc['Second Wins']/\
                               (output.loc['Second Wins'] + output.loc['Second Losses'])
    output.loc['All'] = output.loc['All Wins']/\
                               (output.loc['All Wins'] + output.loc['All Losses'])
    output.loc['First Pick Percent'] = output.loc['First Pick']*100.0
    output.loc['Second Pick Percent'] = output.loc['Second Pick']*100.0
    output.loc['All Percent'] = output.loc['All']*100.0

    output.loc['First'] = output.loc['First Wins'] + output.loc['First Losses']
    output.loc['Second'] = output.loc['Second Wins'] + output.loc['Second Losses']
    output.loc['All'] = output.loc['All Wins'] + output.loc['All Losses']

    return output.T


def simple_side_filter(r_query, session, team: TeamInfo,
                       Type, side: Team, extra_filter=None,
                       limit=None):
    r_filter = Replay.get_side_filter(team, side)
    #replays = r_query.filter(r_filter).subquery()
    replays = r_query.filter(r_filter)
    if limit:
        replays = replays.order_by(Replay.replayID.desc()).limit(limit)

    typeFilter = Type.team.__eq__(side)
    if extra_filter is not None:
        # w_query = session.query(Type).filter(and_(Type.Team == side, extra_filter))\
        #                              .join(replays)
        typeFilter = and_(typeFilter, extra_filter)
    # else:
    #     w_query = session.query(Type).join(replays)
    w_query = session.query(Type).join(replays.subquery()).filter(typeFilter)
    return w_query


def get_smoke(r_query, session, team: TeamInfo):
    dire = simple_side_filter(r_query, session, team, Smoke, Team.DIRE)
    radiant = simple_side_filter(r_query, session, team, Smoke, Team.RADIANT)

    return dire, radiant


def get_side_replays(r_query: Query, session: Session, team: TeamInfo):
    dire_filter = Replay.get_side_filter(team, Team.DIRE)
    radiant_filter = Replay.get_side_filter(team, Team.RADIANT)

    dire = r_query.filter(dire_filter)
    radiant = r_query.filter(radiant_filter)

    return dire, radiant

def hero_win_rate2(team_res: ReplayContainer, limit: int | None=None) -> DataFrame:
    selections = []
    p: PickBans
    for r in team_res.replays[:limit]:
        # Team info in replay
        side = r.get_side(team_res.team)
        win = True if side == r.winner else False
        # Get the hero picks from TeamSelections dict
        selections += [
            {"hero": p.hero, "Win": int(win), "Loss": int(not win)}
            for p in r.get_team_dict()[side].draft
            if p.is_pick
        ]

    output = DataFrame(selections)
    output = output.groupby("hero").sum()
    output['Total'] = output['Win'] + output['Loss']
    output['Rate'] = output['Win']/output['Total']

    return output


def hero_win_rate(r_query, team, limit=None):
    output = DataFrame(columns=['Win', 'Loss'])

    replays = r_query.order_by(Replay.replayID.desc())
    if limit is not None:
        replays = replays.limit(limit)

    for r in replays:
        if r.teams[0].teamID == team.team_id or r.teams[0].stackID == team.stack_id:
            team_num = 0
        else:
            team_num = 1

        is_win = r.winner == r.teams[team_num].team

        picks = [p.hero for p in r.teams[team_num].draft if p.is_pick]

        for hero in picks:
            column = 'Win' if is_win else 'Loss'

            if hero in output[column]:
                output.loc[hero, column] += 1
            else:
                output.loc[hero, column] = 1
                other_col = 'Loss' if is_win else 'Win'
                output.loc[hero, other_col] = 0


    output.fillna(0, inplace=True)
    output['Total'] = output['Win'] + output['Loss']
    output['Rate'] = output['Win']/output['Total']

    return output


def get_ptbase_tslice(session, r_query, Type,
                      team: TeamInfo, start=None, end=None,
                      replay_limit=None):
    if start is not None and end is not None:
        assert(end >= start)
        t_filter = and_(Type.game_time > start, Type.game_time <= end)
    elif start is not None:
        t_filter = Type.game_time > start
    elif end is not None:
        t_filter = Type.game_time <= end
    else:
        t_filter = None

    dire = simple_side_filter(r_query, session, team, Type, Team.DIRE,
                              t_filter, limit=replay_limit)
    radiant = simple_side_filter(r_query, session, team, Type, Team.RADIANT,
                                 t_filter, limit=replay_limit)

    return dire, radiant


def get_ptbase_tslice_side(session, r_query, Type,
                           team: TeamInfo,
                           side: Team,
                           start=None, end=None):
    if start is not None and end is not None:
        assert(end >= start)
        t_filter = and_(Type.game_time > start, Type.game_time <= end)
    elif start is not None:
        t_filter = Type.game_time > start
    elif end is not None:
        t_filter = Type.game_time <= end
    else:
        t_filter = None

    if side == Team.DIRE:
        out = simple_side_filter(r_query, session, team, Type, Team.DIRE,
                                 t_filter)
    else:
        out = simple_side_filter(r_query, session, team, Type, Team.RADIANT,
                                 t_filter)

    return out


def get_rune_control2(team_res: ReplayContainer, limit=None) -> dict[RuneID | str, DataFrame]:
    runes = defaultdict(list)

    for is_team, rune in team_res.runes(limit):
        if RuneID.is_power(rune.runeType):
            runes["power"].append(
                {"time": timedelta(seconds=rune.game_time), "is_team":is_team,
                "count": 1}
            )
        else:
            runes[rune.runeType].append(
                {"time": timedelta(seconds=rune.game_time), "is_team":is_team,
                "count": 1}
            )
    output = {k:DataFrame(v) for k,v in runes.items()}

    def _proc_df(df: DataFrame, freq: str, slice: tuple[int, int]) -> DataFrame:
        if df.empty:
            return df
        df = df.groupby(["is_team", Grouper(key="time", freq=freq)]).sum()
        df = df.unstack("is_team")[slice[0]:slice[1]]
        df.columns = ["Opposition", team_res.team.name]

        return df
    output["power"] = _proc_df(output["power"], "2min", (3,13))
    output[RuneID.Bounty] = _proc_df(output[RuneID.Bounty], "5min", (0,10))
    output[RuneID.WaterRune] = _proc_df(output[RuneID.WaterRune], "2min", (1,3))
    output[RuneID.Wisdom] = _proc_df(output[RuneID.Wisdom], "7min", (1,9))

    # Group it up for shipping!
    # output = output.groupby(["is_team", "rune", "time"], sort=False).sum()

    return output

def get_rune_control(r_query, team: TeamInfo, limit=None):
    '''Gets runes collected over time for team and opposition.'''
    runes_bounty_opp = Series(dtype='UInt16')
    runes_power_opp = Series(dtype='UInt16')
    runes_water_opp = Series(dtype='UInt16')
    runes_wisdom_opp = Series(dtype='UInt16')

    runes_bounty_team = Series(dtype='UInt16')
    runes_power_team = Series(dtype='UInt16')
    runes_water_team = Series(dtype='UInt16')
    runes_wisdom_team = Series(dtype='UInt16')

    # Establish base line to help rebinning consistently
    runes_bounty_opp[timedelta(seconds=0)] = 0
    runes_power_opp[timedelta(seconds=0)] = 0
    runes_water_opp[timedelta(seconds=0)] = 0
    runes_wisdom_opp[timedelta(seconds=0)] = 0

    runes_bounty_team[timedelta(seconds=0)] = 0
    runes_power_team[timedelta(seconds=0)] = 0
    runes_water_team[timedelta(seconds=0)] = 0
    runes_wisdom_team[timedelta(seconds=0)] = 0

    if limit is not None:
        r_query = r_query.order_by(Replay.replayID.desc()).limit(limit)

    match: Replay
    for match in r_query:
        if (match.teams[0].teamID == team.team_id or
           match.teams[0].stackID == team.stack_id or
           match.teams[0].stackID == team.extra_stackid):
            team_side = match.teams[0].team
        elif match.teams[1].teamID == team.team_id or\
             match.teams[1].stackID == team.stack_id or\
             match.teams[1].stackID == team.extra_stackid:
            team_side = match.teams[1].team
        else:
            raise ValueError("Could not find team {} in replay {}"
                             .format(team.name, match.replayID))

        for rune in match.runes:
            def _increment(time, series):
                time = timedelta(seconds=time)
                if time in series:
                    series[time] += 1
                else:
                    series[time] = 1

            if RuneID.is_power(rune.runeType):
                if rune.team == team_side:
                    _increment(rune.game_time, runes_power_team)
                else:
                    _increment(rune.game_time, runes_power_opp)
            elif rune.runeType == RuneID.Bounty:
                if rune.team == team_side:
                    _increment(rune.game_time, runes_bounty_team)
                else:
                    _increment(rune.game_time, runes_bounty_opp)
            elif rune.runeType == RuneID.WaterRune:
                if rune.team == team_side:
                    _increment(rune.game_time, runes_water_team)
                else:
                    _increment(rune.game_time, runes_water_opp)
            elif rune.runeType == RuneID.Wisdom:
                if rune.team == team_side:
                    _increment(rune.game_time, runes_wisdom_team)
                else:
                    _increment(rune.game_time, runes_wisdom_opp)

    data = [runes_bounty_team, runes_bounty_opp,
            runes_power_team, runes_power_opp,
            runes_water_team, runes_water_opp,
            runes_wisdom_team, runes_wisdom_opp]
    columns = ["Team Bounty", "Opposition Bounty",
               "Team Power", "Opposition Power",
               "Team Water", "Opposition Water",
               "Team Wisdom", "Opposition Wisdom"]

    output = concat(data, axis=1)
    output.columns = columns

    return output


def pair_rate2(team_res: ReplayContainer, limit: int | None = None) -> dict[str, DataFrame]:

    team_selections = DataFrame([
        {"hero": s.hero, "order": s.order, "replay_id": s.replayID}
        for s in team_res.team_selections(limit) if s.is_pick
    ])

    def _get_pair(group_in: tuple[int, DataFrame]) -> list[dict]:
        df = group_in[1]
        df["pair"] = (df["order"].shift(-1) - df["order"]) == 1.0
        df = df.reset_index()

        out = []
        for ip in df[df["pair"]].index:
            # Should be loc of ip and ip+1
            out.append({
                "pair": (df.loc[ip].hero, df.loc[ip + 1].hero),
                "pos": ip
            })

        return out

    pair_df = DataFrame(chain.from_iterable(
    map(_get_pair, team_selections.groupby(["replay_id",])))
    )
    # Convert the pick location into a pair order for the dataset
    pair_map = {
        0: "First pair",
        1: "Second pair",
        2: "Third pair",
        3: "Fourth pair",
        #4: "Fifth pair",
    }
    pair_df["pos"] = (pair_df["pos"] - pair_df["pos"].min()).map(pair_map)
    pair_df["count"] = 1
    pair_df = pair_df.groupby(["pos", "pair"]).sum()

    return pair_df


def pair_rate(session, r_query, team, limit=None):
    output = {}

    def _pairs_by_side(pick_bans: List[PickBans]):
        last_team = None
        last_was_pick = None
        last_hero = None
        last_order = -99
        pick_pair_ordinal = 0
        dire_out = {}
        radiant_out = {}
        for p in pick_bans:
            team = p.team
            hero = p.hero
            is_pick = p.is_pick
            order = p.order
            # If its the same team, a pick and last one was a pick, thats a pair!
            if last_team == team and is_pick and last_was_pick and order == last_order + 1:
                sorted = [last_hero, hero]
                sorted.sort()
                if team == Team.DIRE:
                    dire_out[pick_pair_ordinal] = f"{sorted[0]}, {sorted[1]}"
                if team == Team.RADIANT:
                    radiant_out[pick_pair_ordinal] = f"{sorted[0]}, {sorted[1]}"
                pick_pair_ordinal += 1
            # Variables for next go round
            last_team = team
            last_was_pick = is_pick
            last_hero = hero
            last_order = order

        return dire_out, radiant_out

    r_query = r_query.order_by(Replay.replayID.desc())
    if limit is not None:
        r_query = r_query.limit(limit)

    for replay in r_query:
        all_picks = session.query(PickBans)\
                           .filter(PickBans.replayID == replay.replayID)\
                           .order_by(PickBans.order)\
                           .all()
        for t in replay.teams:
            if (t.teamID != team.team_id and
                t.stackID != team.stack_id and
                t.stackID != team.extra_stackid):
                continue

            dire, radiant = _pairs_by_side(all_picks)
            if t.team == Team.DIRE:
                pick_pairs = dire
            if t.team == Team.RADIANT:
                pick_pairs = radiant
            for i, pair in pick_pairs.items():
                if i not in output:
                    output[i] = Series(dtype='UInt16')
                if pair in output[i]:
                    output[i][pair] += 1
                else:
                    output[i][pair] = 1

    for out in output:
        output[out].sort_values(ascending=False, inplace=True)

    return output


def pick_context_df(
    picks: DataFrame, team_res: ReplayContainer,
    replay_limit: int | None=None, hero_limit: int = 5) -> dict[str,DataFrame] | None:
    """
    Returns the context (copicked/banned, opposition picked/banned) for the top (hero_limit)
    picks in picks.
    """
    if picks.empty:
        return None

    # Get the relevant heroes to process the context of
    top_picks = picks.sum(axis=1).sort_values(ascending=False).head(hero_limit)
    top_picks = set(top_picks.index)

    sel_context: dict[str, list] = defaultdict(list)

    for r in team_res.replays[:replay_limit]:
        # Per replay vars
        _matched = set()
        _sel_dicts = []

        side = r.get_side(team_res.team)
        selections = r.get_team_dict()
        sel: PickBans
        for sel in chain(selections[Team.DIRE].draft, selections[Team.RADIANT].draft):
            _sel_dicts.append({
                "hero": sel.hero, "is_pick": sel.is_pick,
                "is_team": sel.team == side,
                "count": 1
            })
            is_team_pick = sel.is_pick and sel.team == side
            if sel.hero in top_picks and is_team_pick:
                _matched.add(sel.hero)

        for h in _matched:
            sel_context[h] += _sel_dicts

    output = {
        k:DataFrame(v).groupby(["hero", "is_team", "is_pick"]).sum()
        for k,v in sel_context.items()}
    # output.

    return output



def draft_summary(team_res: ReplayContainer, limit=None) -> tuple[DataFrame, DataFrame]:
    '''Returns a count of picks and bans at each draft stage for team.
       Return type is Pandas DataFrame.
    '''

    list_picks = []
    list_bans = []


    for selection in team_res.team_selections(limit):

        picks = {}
        bans = {}
        if selection.is_pick:
            # column = "Pick" + str(pick_count)
            picks[selection.order] = selection.hero
            # pick_count += 1
        else:
            # column = "Ban" + str(ban_count)
            bans[selection.order] = selection.hero
            # ban_count += 1

        list_picks.append(picks)
        list_bans.append(bans)

    output_pick = DataFrame.from_dict(list_picks)
    output_pick = output_pick.apply(Series.value_counts).fillna(0)

    output_ban = DataFrame.from_dict(list_bans)
    output_ban = output_ban.apply(Series.value_counts).fillna(0)

    return output_pick, output_ban


short_alphabetical_names = sorted(heroShortName.values())


def counter_picks(r_query, team) -> DataFrame:
    """Produces a table of counter picks. Information on how a team picks heroes
    following selection of others by the opposition.

    Arguments:
        session {} -- Replay DB session.
        r_query {} -- DB query for the replays used.
        team {TeamInfo} -- Team that data is gathered for.

    Returns:
        DataFrame -- [opp_picks vs team picks] includes 0s.
    """
    counters = DataFrame(columns=short_alphabetical_names,
                         index=short_alphabetical_names,
                         dtype='Int64')
    counters = counters.fillna(0)

    def _process(side):
        side_filt = Replay.get_side_filter(team, side)
        replays = r_query.filter(side_filt)

        r: Replay
        for r in replays:
            draft = []
            selection: PickBans
            for selection in (r.teams[0].draft + r.teams[1].draft):
                draft.append(
                    {"hero": selection.hero,
                     "is_pick": selection.is_pick,
                     "side": selection.team,
                     "order": selection.order}
                )
            draft = sorted(draft, key=lambda k: k['order'])
            opp_picks = []
            for pick_ban in draft:
                if not pick_ban['is_pick']:
                    continue
                name = heroShortName[pick_ban['hero']]
                if pick_ban['side'] == side:
                    for o in opp_picks:
                        # Old deprecated:
                        # counters[name][o] += 1
                        # NOTE: The order is swapped!
                        # df[column][row] == df.loc[row, column]
                        counters.loc[o, name] += 1
                else:
                    opp_picks.append(name)
        return

    _process(Team.DIRE)
    _process(Team.RADIANT)

    return counters

def counter_picks2(team_res: ReplayContainer) -> DataFrame:
    """Produces a table of counter picks. Information on how a team picks heroes
    following selection of others by the opposition.

    Arguments:
        session {} -- Replay DB session.
        r_query {} -- DB query for the replays used.
        team {TeamInfo} -- Team that data is gathered for.

    Returns:
        DataFrame -- [opp_picks vs team picks] includes 0s.
    """
    dire = ((Team.DIRE, r) for r in  team_res.dire)
    radiant = ((Team.RADIANT, r) for r in  team_res.radiant)
    _counters = []
    for t, r in chain(dire, radiant):
        selections = [
            (s.order, s.team == t, s.hero)
            for s in r.teams[0].draft + r.teams[1].draft
            if s.is_pick
        ]
        # Sort by s.order
        selections.sort()

        picks = [s for s in selections if s[1]]
        opicks = [s for s in selections if not s[1]]
        for p in picks:
            _counters += [
                {'pick':p[2], 'counter':c[2], 'count': 1}
                for c in opicks if c[0] < p[0]
            ]

    counters = DataFrame(_counters).groupby(["pick", "counter"]).sum()

    return counters
