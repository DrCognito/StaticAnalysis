from pathlib import Path

import matplotlib.pyplot as plt
from pandas import DataFrame, read_sql
from propubs.model.team_info import TeamPlayer
from sqlalchemy import select
from sqlalchemy.orm import Session
from tqdm import tqdm

from StaticAnalysis import CONFIG, LOG
from StaticAnalysis.analysis.Replay import Team
from StaticAnalysis.analysis.visualisation import (
    get_binning_percentile_xy,
    plot_object_position,
)
from StaticAnalysis.replays.Player import PlayerStatus
from StaticAnalysis.replays.player_container import PlayerContainer
from StaticAnalysis.replays.replay_container import ReplayContainer

PLOT_BASE_PATH = CONFIG['output']['PLOT_OUTPUT']


def do_positioning(
    team_res: ReplayContainer, session: Session,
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
    team_path: Path = Path(PLOT_BASE_PATH) / team_res.team.name / metadata['name']
    team_path.mkdir(parents=True, exist_ok=True)
    (team_path / 'dire').mkdir(parents=True, exist_ok=True)
    (team_path / 'radiant').mkdir(parents=True, exist_ok=True)

    for pos in (posbar := tqdm(positions, position=3, leave=False)):
        if pos >= len(team_res.team.players):
            LOG.error(f"Position {pos} is out of range for {team_res.team.name}"
                  )
        p_name = team_res.team.players[pos].name
        posbar.set_description(p_name)
        metadata['player_names'].append(p_name)

        if update_dire:
            fig, axes = plt.subplots(1, 2, figsize=(15, 10))

            output = team_path / 'dire' / (p_name + '.jpg')

            pos_dire_df = positioning_replays_df(
                team_res, Team.DIRE, pos, start, end, session)
            pos_dire_limited_df = pos_dire_df[pos_dire_df["replayID"].isin(
                team_res.replay_ids(Team.DIRE)[:recent_limit]
            )]
            if pos_dire_df.empty:
                LOG.warning(f"No data for {team_res.team.players[pos].name} on Dire.")
            vmin, vmax = get_binning_percentile_xy(pos_dire_df)
            vmin = max(1.0, vmin)
            axis = plot_object_position(
                pos_dire_df,
                bins=64, fig_in=fig, ax_in=axes[0],
                vmin=vmin, vmax=vmax)


            if pos_dire_limited_df.empty and not pos_dire_df.empty:
                LOG.warning(
                    f"No data for {team_res.team.players[pos].name}"
                    f"on Dire for limited ({recent_limit}).")
            vmin, vmax = get_binning_percentile_xy(pos_dire_limited_df)
            vmin = max(1.0, vmin)
            axis = plot_object_position(
                pos_dire_limited_df,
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

            pos_radiant_df = positioning_replays_df(
                team_res, Team.RADIANT, pos, start, end, session)
            pos_radiant_limited_df = pos_radiant_df[
                pos_radiant_df["replayID"].isin(
                team_res.replay_ids(Team.RADIANT)[:recent_limit]
            )]
            if pos_radiant_df.empty:
                LOG.warning(
                    f"No data for {team_res.team.players[pos].name} on Radiant.")
            vmin, vmax = get_binning_percentile_xy(pos_radiant_df)
            vmin = max(1.0, vmin)
            axis = plot_object_position(
                pos_radiant_df,
                bins=64, fig_in=fig, ax_in=axes[0],
                vmin=vmin, vmax=vmax)

            # pos_radiant_limited = pos_radiant_limited.filter(ancient_filter)
            if pos_radiant_limited_df.empty and not pos_radiant_df.empty:
                LOG.warning(
                    f"No data for {team_res.team.players[pos].name}"
                    f"on Radiant for limited ({recent_limit}).")
            vmin, vmax = get_binning_percentile_xy(pos_radiant_limited_df)
            vmin = max(1.0, vmin)
            axis = plot_object_position(
                pos_radiant_limited_df,
                bins=64, ax_in=axes[1],
                vmin=vmin, vmax=vmax)
            axis.set_title('Latest 5 games')
            fig.tight_layout()
            fig.savefig(output, bbox_inches='tight')
            relpath = str(output.relative_to(Path(PLOT_BASE_PATH)))
            metadata['plot_pos_radiant'].append(relpath)
            fig.clf()

    return metadata


def positioning_players_df(
    player: PlayerContainer, side: Team,
    start: int, end: int) -> DataFrame:

    output = DataFrame(
        # {"x": pos.item.xCoordinate, "y": pos.item.yCoordinate, "replayID": pos.item.replayID}
        ((pos.item.xCoordinate, pos.item.yCoordinate,pos.item.replayID)
        for pos in player.positioning(start, end, side)
        if pos.on_team),
    columns=["x", "y", "replayID"]

    )

    return output

def positioning_replays_df(
    replays: ReplayContainer, side: Team, player: int | TeamPlayer,
    start: int, end: int, session: Session) -> DataFrame:
    if type(player) is int:
        assert(player >= 0)
        assert(player < 5)
        player = replays.team.players[player]

    if side == Team.DIRE:
        r_col = replays.dire
    elif side == Team.RADIANT:
        r_col = replays.radiant
    else:
        raise ValueError("Invalid side selection given.")

    rids = (r.replayID for r in r_col)
    p_select = select(
        PlayerStatus.xCoordinate, PlayerStatus.yCoordinate, PlayerStatus.replayID
    ).where(
        PlayerStatus.steamID == player.player_id,
        PlayerStatus.team == side,
        PlayerStatus.replayID.in_(rids),
        PlayerStatus.game_time.between(start, end)
    )
    output = read_sql(p_select, session.bind)

    return output


def positioning_replays_set(
    replays: ReplayContainer, player: int | TeamPlayer,
    start: int, end: int, session: Session) -> tuple[DataFrame, DataFrame]:

    dire = positioning_replays_df(replays, Team.DIRE, player, start, end, session)
    radiant = positioning_replays_df(replays, Team.RADIANT, player, start, end, session)

    return dire, radiant
