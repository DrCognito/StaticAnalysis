from pathlib import Path

from StaticAnalysis import PLOT_BASE_PATH
from StaticAnalysis.analysis.smoke_vis import get_smoke_table_replays
from StaticAnalysis.analysis.visualisation import plot_object_position
from StaticAnalysis.lib.Common import Team, get_player_name, seconds_to_nice
from StaticAnalysis.replays.replay_container import ReplayContainer
from herotools.lib.common import SMOKE_DURATION
import matplotlib.pyplot as plt
from pandas import DataFrame, Series, IntervalIndex, cut
from sqlalchemy.orm import Session
from itertools import chain



def do_smoke(
    team_res: ReplayContainer, metadata: dict,
    session: Session, team_session: Session,
    update_dire=True, update_radiant=True):
    '''Makes plots for smoke starting points in r_query.
       Separate plots are made for a number of times.
       update_dire and update_radiant control updating specific side.
    '''
    if not update_dire and not update_radiant:
        return metadata

    team_path = Path(PLOT_BASE_PATH) / team_res.team.name / metadata['name']
    (team_path / 'dire').mkdir(parents=True, exist_ok=True)
    (team_path / 'radiant').mkdir(parents=True, exist_ok=True)

    time_pairs = [
        (-10*60, 0*60),
        (8*60, 15*60),
    ]
    time_titles = [
        'Pre-Game',
        '8 mins to 15 mins',
    ]

    vmin, vmax = (1, 5)
    # Get the full dataframe and cut it up later
    min_time = min(chain.from_iterable(time_pairs))
    max_time = max(chain.from_iterable(time_pairs))
    smoke_df = player_smoke_range(team_res, session, team_session, min_time, max_time)
    def _process_side(side: Team):
        fig, axList = plt.subplots(1, 2, figsize=(12, 6))

        for tpair, title, axe in zip(time_pairs, time_titles, axList):
            df: DataFrame = smoke_df[smoke_df["side"] == side]
            if df.empty:
                axe.text(0.5, 0.5, "No Data", fontsize=18,
                      horizontalalignment='center',
                      verticalalignment='center')
                axe.set_title(title)
                axe.yaxis.set_ticks([])
                axe.xaxis.set_ticks([])
            else:
                df['xCoordinate'] = df.loc[:, 'meanStartX']
                df['yCoordinate'] = df.loc[:, 'meanStartY']
                axe = plot_object_position(
                    df,
                    bins=16, ax_in=axe,
                    vmin=vmin, vmax=vmax
                    )
                axe.set_title(title)

        team_str = 'dire' if side == Team.DIRE else 'radiant'
        output = team_path / f'{team_str}/smoke_summary.jpg'
        fig.tight_layout()
        fig.subplots_adjust(wspace=0.05)
        fig.savefig(output)
        plt.close(fig)
        relpath = str(output.relative_to(Path(PLOT_BASE_PATH)))
        metadata[f'plot_smoke_{team_str}'] = relpath

        # Smoke tables
        metadata[f'table_smoke_{team_str}'] = {}
        for tpair, title in zip(time_pairs, time_titles):
            df = smoke_df[
                (smoke_df["side"] == side) & (smoke_df["t_group"].between(tpair[0], tpair[1]))
            ].sort_values("t_group")
            if df.empty:
                metadata[f'table_smoke_{team_str}'][title] = None
            else:
                metadata[f'table_smoke_{team_str}'][title] = df.reset_index()[["Start Time", "Players"]].to_html()

    if update_dire:
        _process_side(Team.DIRE)
    if update_radiant:
        _process_side(Team.RADIANT)

    return metadata


def player_smoke_range(
    team_replays: ReplayContainer, session: Session, team_session: Session,
    min_time: int, max_time: int) -> DataFrame:

    smoke_res = []
    cur_smoke = {}
    for p_status in team_replays.replay_playerstatus3(
        min_time, max_time, team_replays.team.players, session
    ):
        if p_status.is_smoked:
            if p_status.steamID in cur_smoke:
                # Ongoing smoke, update the position and time
                # This is done per instance as an ending is not guaranteed
                cur_smoke[p_status.steamID]["end_time"] = p_status.game_time
                cur_smoke[p_status.steamID]["endX"] = p_status.xCoordinate
                cur_smoke[p_status.steamID]["endY"] = p_status.yCoordinate
            else:
                # New smoke, setup the start values
                cur_smoke[p_status.steamID] = {
                    "steamID":p_status.steamID, "replayID": p_status.replayID,
                    "start_time":p_status.game_time, "end_time": p_status.game_time,
                    "startX": p_status.xCoordinate, "startY": p_status.yCoordinate,
                    "endX": p_status.xCoordinate, "endY": p_status.yCoordinate,
                }
        else:
            if p_status.steamID in cur_smoke:
                # Smoke has ended, read it out
                if p_status.replayID == cur_smoke[p_status.steamID]["replayID"]:
                    # One final update
                    cur_smoke[p_status.steamID]["end_time"] = p_status.game_time
                    cur_smoke[p_status.steamID]["endX"] = p_status.xCoordinate
                    cur_smoke[p_status.steamID]["endY"] = p_status.yCoordinate
                    smoke_res.append(cur_smoke.pop(p_status.steamID))
                else:
                    # Replay rolled over, current status not relevant
                    smoke_res.append(cur_smoke.pop(p_status.steamID))

    def _group_asigner(times: Series, t_diff):
        if times.empty:
            return times
        if len(times) == 1:
            return times
        # index of the beginning time for the section
        i_time = 0
        tGroup = times.copy()
        while i_time < len(times):
            # index of the time to test for compatability
            i_comp = i_time + 1
            while i_comp < len(times) and abs(times.iloc[i_comp] - times.iloc[i_time]) < t_diff:
                i_comp += 1
            # Set our matching slice to the initial time
            tGroup.iloc[i_time:i_comp] = times.iloc[i_time]
            i_time = i_comp

        return tGroup

    def _sumariser(df: DataFrame) -> Series:
        d = {}
        d["Players"] = " ".join(
            df["steamID"].apply(lambda x: get_player_name(team_session, x, team_replays.team))
        )
        d["end_time"] = df["end_time"].max()
        d["meanStartX"] = df["startX"].mean()
        d["meanStartY"] = df["startY"].mean()
        d["meanEndX"] = df["endX"].mean()
        d["meanEndY"] = df["endY"].mean()

        return Series(d)

    output = DataFrame(smoke_res)
    output = output.sort_values(["replayID", "start_time", "steamID"])
    output["t_group"] = _group_asigner(output["start_time"], SMOKE_DURATION)
    output = output.groupby(["replayID", "t_group"]).apply(_sumariser, include_groups=False)
    output.reset_index(inplace=True)
    # output["side"] = list(map(team_replays.team_side_replay, output.index.get_level_values(0)))
    output["side"] = output["replayID"].apply(team_replays.team_side_replay)
    # output["Start Time"] = list(map(seconds_to_nice, output.index.get_level_values(1)))
    output["Start Time"] = output["t_group"].apply(seconds_to_nice)

    return output
