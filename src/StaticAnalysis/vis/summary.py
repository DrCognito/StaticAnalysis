import concurrent.futures
from datetime import datetime
from pathlib import Path

import matplotlib.image as mpimg
import matplotlib.pyplot as plt
from herotools.HeroTools import FullNameMap
from matplotlib import ticker
from matplotlib.figure import Figure
from mpl_toolkits.axes_grid1 import make_axes_locatable
from pandas import DataFrame, IntervalIndex, cut, read_sql
from PIL.Image import Image
from sqlalchemy import and_, or_
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Query, Session

import StaticAnalysis
from StaticAnalysis import LOG, session
from StaticAnalysis.analysis.picks import build_loss_opp_df, do_loss_opp_picks
from StaticAnalysis.analysis.Player import (
    player_heroes,
    player_heroes2,
    player_heroes_independent,
)
from StaticAnalysis.analysis.Replay import (
    draft_summary,
    get_rune_control2,
    hero_win_rate2,
    pair_rate2,
    pick_context_df,
)
from StaticAnalysis.analysis.rune import RuneID
from StaticAnalysis.analysis.table_picks_panda import create_tables, selection_df2
from StaticAnalysis.analysis.visualisation import (
    plot_draft_summary,
    plot_flex_picks,
    plot_hero_lossrates,
    plot_hero_winrates,
    plot_pick_context,
    plot_pick_pairs,
    plot_runes,
)
from StaticAnalysis.lib.Common import ChainedAssignment
from StaticAnalysis.lib.team_info import TeamInfo
from StaticAnalysis.replays.player_container import TeamPlayerContainer
from StaticAnalysis.replays.Replay import Team
from StaticAnalysis.replays.replay_container import ReplayContainer
from StaticAnalysis.replays.Ward import Ward, WardType

PLOT_BASE_PATH = StaticAnalysis.CONFIG['output']['PLOT_OUTPUT']

def _save_plot(fig: Figure, output: str):
    fig.savefig(output)
    fig.clf()

def draft_summary_plot(draft_summary_df) -> Figure:
    fig = plt.figure(constrained_layout=True)
    fig, _ = plot_draft_summary(*draft_summary_df, fig)

    return fig


def pick_context(team: TeamInfo, r_query: Query, limit, draft_summary_df):
    fig = plt.figure(constrained_layout=True)
    fig, _, _ = plot_pick_context(draft_summary_df[0], team, r_query, fig, limit=limit)

    return fig


def hero_flex_df(team_players: TeamPlayerContainer):
    flex_picks = player_heroes2(team_players)

    def _count_flex(*args):
        pass_count = 0
        for p in args:
            if p >= 1:
                pass_count += 1
        return pass_count

    flex_picks['Counts'] = flex_picks.apply(lambda x: _count_flex(*x), axis=1)
    flex_picks = flex_picks[flex_picks['Counts'] > 1]
    flex_picks['std'] = flex_picks.iloc[:, 0:-1].std(axis=1)
    flex_picks['Name'] = flex_picks.index.map(FullNameMap)
    flex_picks = flex_picks.sort_values(['Name'], ascending=False)

    return flex_picks


def hero_flex(flex_picks: DataFrame) -> Figure:
    fig = plt.figure(constrained_layout=True)
    fig, _ = plot_flex_picks(flex_picks.iloc[:, 0:-3], fig)

    return fig


def pick_pairs(
    team_res: ReplayContainer, limit: int | None =None
    ) -> Figure | None:
    pick_pair_df = pair_rate2(team_res, limit)
    if pick_pair_df:
        fig = plt.figure(constrained_layout=True)
        fig, _ = plot_pick_pairs(pick_pair_df, fig)
        return fig

    return None


from functools import partial
from herotools.HeroTools import HeroIDType, convertName, FullNameMap, HeroIconPrefix
from StaticAnalysis.analysis.visualisation import plot_winpick_rate
def hero_win_rate_plot(team_res: ReplayContainer, limit=None):
    df = hero_win_rate2(team_res, limit)
    df = df.reset_index()
    df['full_name'] = df['hero'].map(FullNameMap)
    # Add icon
    iconographer = partial(
        convertName, input_format = HeroIDType.NPC_NAME, output_format = HeroIDType.ICON_FILENAME)
    df['icon'] = df['hero'].apply(iconographer)

    win = plt.figure(constrained_layout=True)
    axe = win.subplots(ncols=2)
    y_size = len(df) / 3.0
    win.set_size_inches(6, max(y_size, 6))


    # fig.tight_layout()
    plot_winpick_rate(
        table=df, axes=axe, pick_col="Total",
        index_col="full_name", winrate_col="Rate", nHeroes=None,
        min_picks=0
    )

    # win = plt.figure(constrained_layout=True)
    # win, _ = plot_hero_winrates(hero_win_rate_df, win)
    loss = plt.figure(constrained_layout=True)
    # Reset this to the old index
    df = df.set_index('index')
    loss, _ = plot_hero_lossrates(df, loss)

    return win, loss


def rune_control(team: TeamInfo, rune_df: dict[RuneID | str, DataFrame]) -> Figure:
    fig = plt.figure(constrained_layout=True)
    fig, _ = plot_runes(rune_df, team, fig)
    return fig


def pick_tables(team: TeamInfo, r_query: Query) -> Image:
    return create_tables(r_query, team)


def log_future(future: concurrent.futures.Future):
    try:
        future.result()
    except Exception as esc:
        LOG.opt(exception=True).error("Thread failed")
    else:
        LOG.debug("Summary save plot thread finished.")

    return

def do_summary(
    team: TeamInfo, metadata: dict, team_res: ReplayContainer, team_players: TeamPlayerContainer,
    mintime: datetime, maxtime: datetime,
    limit=None, postfix=''):
    '''Plots draft summary, player picks, pick pairs and hero win rates
       for the replays in r_query.'''
    team_path = Path(PLOT_BASE_PATH) / team.name / metadata['name']
    team_path.mkdir(parents=True, exist_ok=True)

    with concurrent.futures.ProcessPoolExecutor(max_workers=3) as executor:
        draft_summary_df = draft_summary(team_res, limit=limit)

        output = team_path / f'draft_summary{postfix}.png'
        relpath = str(output.relative_to(Path(PLOT_BASE_PATH)))
        metadata[f'plot_draft_summary{postfix}'] = relpath
        fig = draft_summary_plot(draft_summary_df)
        fremtiden = executor.submit(_save_plot, fig, output)
        fremtiden.add_done_callback(log_future)

        if not draft_summary_df[0].empty:
            output = team_path / f'pick_context{postfix}.png'
            relpath = str(output.relative_to(Path(PLOT_BASE_PATH)))
            metadata[f'plot_pick_context{postfix}'] = relpath
            context_df = pick_context_df(draft_summary_df[0], team_res, limit)
            if context_df is not None:
                fig = plt.figure(constrained_layout=True)
                fig = plot_pick_context(context_df, fig, summarise=False, context_limit=5)
                fremtiden = executor.submit(_save_plot, fig, output)
                fremtiden.add_done_callback(log_future)


        output = team_path / f'pick_pairs{postfix}.png'
        relpath = str(output.relative_to(Path(PLOT_BASE_PATH)))
        metadata[f'plot_pair_picks{postfix}'] = relpath
        fig = pick_pairs(team_res, limit=limit)
        if fig is not None:
            fremtiden = executor.submit(_save_plot, fig, output)
            fremtiden.add_done_callback(log_future)

        output = team_path / f'hero_win_rate{postfix}.png'
        relpath = str(output.relative_to(Path(PLOT_BASE_PATH)))
        metadata[f'plot_win_rate{postfix}'] = relpath
        win, loss = hero_win_rate_plot(team_res, limit=limit)
        fremtiden = executor.submit(_save_plot, win, output)
        fremtiden.add_done_callback(log_future)

        output = team_path / f'hero_loss_rate{postfix}.png'
        relpath = str(output.relative_to(Path(PLOT_BASE_PATH)))
        metadata[f'plot_loss_rate{postfix}'] = relpath
        fremtiden = executor.submit(_save_plot, loss, output)
        fremtiden.add_done_callback(log_future)

        rune_df = get_rune_control2(team_res, limit=limit)
        # One line
        # one_line = len(rune_df) == 1
        # # All that line is 0
        # zeroed = all((rune_df.iloc[0] == [0, 0, 0, 0, 0, 0, 0, 0]).to_list())
        # if not one_line and not zeroed:
        output = team_path / f'rune_control{postfix}.png'
        relpath = str(output.relative_to(Path(PLOT_BASE_PATH)))
        metadata[f'plot_rune_control{postfix}'] = relpath
        fig = rune_control(team, rune_df)
        fremtiden = executor.submit(_save_plot, fig, output)
        fremtiden.add_done_callback(log_future)

        if limit is None:
            output = team_path / f'hero_flex.png'
            relpath = str(output.relative_to(Path(PLOT_BASE_PATH)))
            metadata[f'plot_hero_flex{postfix}'] = relpath
            flex_picks = hero_flex_df(team_players)
            fig = hero_flex(flex_picks)
            fremtiden = executor.submit(_save_plot, fig, output)
            fremtiden.add_done_callback(log_future)

            output = team_path / "pick_tables.png"
            relpath = str(output.relative_to(Path(PLOT_BASE_PATH)))
            metadata['plot_picktables'] = relpath
            selection_df = selection_df2(team_res)
            table = create_tables(selection_df[0], selection_df[1])
            table.save(output)

            loss_opp_df = build_loss_opp_df(team_res)
            fig = do_loss_opp_picks(
                loss_opp_df
            )
            if fig is None:
                metadata['lossvs_opp'] = None
            else:
                output = team_path / "lossvs_opp.png"
                relpath = str(output.relative_to(Path(PLOT_BASE_PATH)))
                metadata['lossvs_opp'] = relpath
                fremtiden = executor.submit(_save_plot, fig, output)
                fremtiden.add_done_callback(log_future)

    return metadata


def do_datasummary(r_filter=None, session: Session = StaticAnalysis.session):
    # Wards
    LOG.debug("Processing ward win rates for dataset.")
    w_filter = (Ward.ward_type == WardType.OBSERVER,)
    if r_filter is not None:
        w_filter = (*w_filter, *r_filter)

    w_query = session.query(Ward.game_time, Ward.xCoordinate,
                            Ward.yCoordinate, Ward.winner)\
        .filter(and_(*w_filter))

    time_binning = [(0, 10*60), (10*60, 20*60), (20*60, 30*60),
                    (30*60, 400*60)]
    #t_binning = interval_range(0, 30*60, 3)
    time_binning = IntervalIndex.from_tuples(time_binning)
    ward_bins = 16
    spacial_binning = [float(x)/ward_bins for x in range(ward_bins)]

    def _team_wards(ward_team: Team):
        team_wards = w_query.filter(Ward.team == ward_team)
        try:
            ward_frame = read_sql(team_wards.statement, session.bind)
        except SQLAlchemyError as e:
            LOG.opt(exception=True).error(
                f"Failed to retrieve replays for filter {w_filter}")
            quit()

        ward_frame['tbin'] = IntervalIndex(cut(ward_frame['game_time'],
                                               time_binning, right=True))
        ward_frame['xbin'] = IntervalIndex(cut(ward_frame['xCoordinate'],
                                               spacial_binning)).mid
        ward_frame['ybin'] = IntervalIndex(cut(ward_frame['yCoordinate'],
                                           spacial_binning)).mid
        ward_count = ward_frame.groupby(['tbin', 'xbin', 'ybin'])[["winner"]]\
                               .count()
        ward_count = ward_count.reset_index()
        ward_sum = ward_frame.groupby(['tbin', 'xbin', 'ybin'])[["winner"]]\
                             .sum()
        ward_sum = ward_sum.reset_index()
        ward_mean = ward_frame.groupby(['tbin', 'xbin', 'ybin'])[["winner"]]\
                              .mean()
        ward_mean = ward_mean.reset_index()

        summary = DataFrame({
            'x': ward_count['xbin'],
            'y': ward_count['ybin'],
            't': ward_count['tbin'],
            'mean': ward_mean['winner'],
            'wins': ward_sum['winner'],
            'total': ward_count['winner']
        })

        return summary

    dire_summary = _team_wards(Team.DIRE)
    radiant_summary = _team_wards(Team.RADIANT)

    def _plot_wards_summary(query_data: DataFrame, weights: str, ax_in=None):
        if ax_in is None:
            fig, ax_in = plt.subplots(figsize=(10, 10))
        else:
            fig = plt.gcf()

        plot = ax_in.hexbin(x=query_data['x'],
                            y=query_data['y'],
                            C=query_data[weights],
                            gridsize=ward_bins,
                            #mincnt=1,
                            #extent=[0, 1, 0, 1],
                            cmap='cool',
                            zorder=2)
        ax_in.set_xlim([0,1])
        ax_in.set_ylim([0,1])
        # Add map
        img = mpimg.imread(StaticAnalysis.CONFIG['images']['MAP_PATH'])
        ax_in.imshow(img, extent=[0, 1, 0, 1], zorder=0)
        ax_in.axis('off')

        # Reposition colourbar
        # https://stackoverflow.com/questions/18195758/set-matplotlib-colorbar-size-to-match-graph
        divider = make_axes_locatable(ax_in)
        side_bar = divider.append_axes("right", size="5%", pad=0.05)
        cbar = plt.colorbar(plot, cax=side_bar)
        cbar.locator = ticker.MaxNLocator(integer=True)
        cbar.update_ticks()
        cbar.ax.tick_params(labelsize=14)

        return fig, ax_in

    def _ward_summary(data: DataFrame, weights: str='mean'):
        fig, axList = plt.subplots(2,2, figsize=(8,6))

        data_in = data.loc[(data['t'] == time_binning[0]) & (data['total'] > 10)]
        _, ax = _plot_wards_summary(data_in, weights=weights, ax_in=axList[0,0])
        ax.set_title("0 to 10min")

        data_in = data.loc[(data['t'] == time_binning[1]) & (data['total'] > 10)]
        _, ax = _plot_wards_summary(data_in, weights=weights, ax_in=axList[0,1])
        ax.set_title("10 to 20min")

        data_in = data.loc[(data['t'] == time_binning[2]) & (data['total'] > 10)]
        _, ax = _plot_wards_summary(data_in, weights=weights, ax_in=axList[1,0])
        ax.set_title("20 to 30min")

        data_in = data.loc[(data['t'] == time_binning[3]) & (data['total'] > 10)]
        _, ax = _plot_wards_summary(data_in, weights=weights, ax_in=axList[1,1])
        ax.set_title("30+mins")

        return fig, axList

    data_plot_dir = Path(StaticAnalysis.CONFIG['output']['DATA_SUMMARY_OUTPUT'])
    fig, ax = _ward_summary(dire_summary)
    fig.tight_layout()
    fig.savefig(data_plot_dir / 'wards_dire.png')
    plt.close(fig)

    fig, ax = _ward_summary(radiant_summary)
    fig.tight_layout()
    fig.savefig(data_plot_dir / 'wards_radiant.png')
    plt.close(fig)
