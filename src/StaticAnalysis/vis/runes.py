import concurrent.futures
from pathlib import Path

from StaticAnalysis.analysis.Player import player_position_replay_id
import matplotlib.pyplot as plt
from numpy import isnan
from sqlalchemy.orm import Session

from StaticAnalysis import LOG, PLOT_BASE_PATH
from StaticAnalysis.analysis.rune import (
    build_wisdom_rune_summary,
    plot_player_routes,
    plot_wisdom_table,
    wisdom_rune_table,
    wisdom_rune_times,
)
from StaticAnalysis.lib.Common import EXTENT, add_map
from StaticAnalysis.replays.Common import Team
from StaticAnalysis.replays.Replay import Replay
from StaticAnalysis.replays.replay_container import ReplayContainer
from StaticAnalysis.update_plots import exector_plot_fig_path


def do_runes(
    team_replays: ReplayContainer, session: Session, metadata: dict,
    new_dire: bool, new_radiant: bool, reprocess: bool = False) -> dict:
    if not new_dire and not new_radiant:
        return metadata
    # Check out directories exist
    team_path = Path(PLOT_BASE_PATH) / team_replays.team.name

    meta_path = team_path / metadata['name']
    meta_path.mkdir(parents=True, exist_ok=True)

    positions = team_path / 'positions'
    positions.mkdir(parents=True, exist_ok=True)
    metadata['rune_routes_7m_dire'] = []
    metadata['rune_routes_7m_radiant'] = []

    # This MUST be cast to into or sqlalchemy can not filter with it and effectively imposes no limit!
    rune_times = wisdom_rune_times(team_replays.r_query, max_time=13 * 60)
    rune_table = wisdom_rune_table(team_replays.r_query, max_time=13*60)
    if rune_table.empty:
        LOG.warning(f"No rune data for {team_replays.team.name}")
        return metadata
    rune_table = build_wisdom_rune_summary(rune_table)


    r: Replay
    with concurrent.futures.ProcessPoolExecutor(max_workers=3) as executor:
        for r in team_replays.r_query:
            # fig = plt.figure(figsize=(8.27, 8.27))
            fig, axis = plt.subplots()
            fig.set_size_inches(8.27, 8.27)
            rune_max = rune_times[rune_times['replayID'] == r.replayID]['game_time'].max()
            if isnan(rune_max):
                LOG.debug(f"No wisdom rune results for {r.replayID}")
                continue
            # Check to see if we should process this replay
            out_path = positions / f"{r.replayID}.png"
            side = r.get_side(team_replays.team)
            if side == Team.DIRE:
                metadata['rune_routes_7m_dire'].append(str(out_path.relative_to(Path(PLOT_BASE_PATH))))
            elif side == Team.RADIANT:
                metadata['rune_routes_7m_radiant'].append(str(out_path.relative_to(Path(PLOT_BASE_PATH))))
            if out_path.exists() and not reprocess:
                if side == Team.DIRE:
                    assert(str(out_path.relative_to(Path(PLOT_BASE_PATH))) in metadata['rune_routes_7m_dire'])
                elif side == Team.RADIANT:
                    assert(str(out_path.relative_to(Path(PLOT_BASE_PATH))) in metadata['rune_routes_7m_radiant'])
                continue
            # Get the table of positions
            rune_min = int(rune_times[rune_times["replayID"] == r.replayID]["game_time"].min()) - 30
            rune_max = int(rune_max)
            table = player_position_replay_id(
                session, r.replayID,
                start=rune_min, end=rune_max
                )
            # team_id_map = lambda x: r.get_team_id_player(x['steamID'])
            if table.empty:
                # No position data
                continue
            table['team_id'] = table['steamID'].map(r.get_team_id_player)
            table['team'] = table['steamID'].map(r.player_side_map)
            side = r.get_side(team_replays.team)
            if side is None:
                LOG.error(
                    f"[Rune] Could not determine side for {team_replays.team.name}"
                    f" in {r.replayID}")
            # axis = fig.subplots()
            add_map(axis, extent=EXTENT)
            plot_player_routes(table, team_replays.team, axis)

            df = rune_table.loc[rune_table.loc[:,'replayID'] == r.replayID].drop('replayID', axis=1)
            plot_wisdom_table(df, axis)
            LOG.debug(f"Submitting rune plot to executor for {r.replayID}")
            executor.submit(exector_plot_fig_path, fig, out_path)
            # fig.tight_layout()
            # fig.savefig(out_path)
            # fig.clf()


    return metadata
