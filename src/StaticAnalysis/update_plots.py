import argparse
import json
import shutil
import time as t
from argparse import ArgumentParser
from datetime import datetime, timedelta
from itertools import zip_longest
from os import mkdir
from pathlib import Path

import matplotlib.image as mpimg
import matplotlib.patheffects as PathEffects
import matplotlib
matplotlib.use('agg')
import matplotlib.pyplot as plt
import pytz
from fpdf import FPDF, Align
from herotools.important_times import (
    ImportantTimes, nice_time_names, new_patch_time_list, new_patch_labels,
    default_time_labels, default_time_list)
from herotools.HeroTools import FullNameMap
from herotools.lib.position import strict_pos, loose_pos, mixed_pos
from matplotlib import rcParams, ticker
from matplotlib.ticker import MaxNLocator
from mpl_toolkits.axes_grid1 import make_axes_locatable
from pandas import DataFrame, IntervalIndex, cut, read_sql, concat
from propubs.libs.vis import plot_team_pubs, plot_team_pubs_timesplit, get_team_df
from propubs.model.pub_heroes import InitDB as InitPubDB
from propubs.model.team_info import (BAD_TEAM_TIME_SENTINEL,
                                     get_team_last_result)
from pubeyes_db import Session as pubeyes_Session
from sqlalchemy import and_, or_
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from StaticAnalysis.analysis.draft_vis import replay_draft_image
from StaticAnalysis.analysis.Player import (
    player_heroes, player_position, player_position_replays,
    player_position_replay_id, Player, get_player_dataframe,
    _heroes_post_process, get_team_dataframes, get_team_dataframes_rquery,
    _update_post_process, get_hero_winrate, get_hero_picks, player_heroes_independent)
from StaticAnalysis.analysis.priority_picks import (priority_picks,
                                                    priority_picks_double)
from StaticAnalysis.analysis.Replay import (counter_picks, draft_summary,
                                            get_ptbase_tslice,
                                            get_ptbase_tslice_side,
                                            get_rune_control, get_side_replays,
                                            get_smoke, hero_win_rate,
                                            pair_rate, win_rate_table)
from StaticAnalysis.analysis.route_vis import plot_pregame_players
from StaticAnalysis.analysis.Stacks import do_stacks_team, do_stacks_global
# from StaticAnalysis.analysis.table_picks import create_tables
from StaticAnalysis.analysis.table_picks_panda import create_tables
from StaticAnalysis.analysis.visualisation import (
    dataframe_xy, dataframe_xy_time, dataframe_xy_time_smoke,
    get_binning_percentile_xy, plot_draft_summary, plot_flex_picks,
    plot_hero_winrates, plot_object_position, plot_object_position_scatter,
    plot_pick_context, plot_pick_pairs, plot_player_heroes, plot_runes)
from StaticAnalysis.analysis.ward_vis import (build_ward_table,
                                              plot_drafts_above,
                                              plot_eye_scatter)
from StaticAnalysis.analysis.smoke_vis import get_smoked_player_table, get_smoke_table_replays
from StaticAnalysis.analysis.picks import do_loss_opp_picks
from StaticAnalysis.lib.Common import (ChainedAssignment, location_filter,
                                       prepare_retrieve_figure, add_map, EXTENT)
from StaticAnalysis.lib.metadata import (has_picks, is_full_replay, is_updated,
                                         make_meta, has_wards)
from StaticAnalysis.lib.team_info import InitTeamDB, TeamInfo, TeamPlayer
from StaticAnalysis.replays.Player import PlayerStatus
from StaticAnalysis.replays.Replay import InitDB, Replay, Team
from StaticAnalysis.replays.Scan import Scan
from StaticAnalysis.replays.Smoke import Smoke
from StaticAnalysis.replays.TeamSelections import TeamSelections
from StaticAnalysis.replays.Ward import Ward, WardType
from StaticAnalysis.replays.Tormentor import TormentorSpawn, TormentorKill
from StaticAnalysis.vis.tormentor import (
    plot_tormentor_kill_players, plot_tormentor_sentries, plot_tormie_sentries_heatmap)
from StaticAnalysis.vis.summary import do_summary
from StaticAnalysis.vis.twin_gate import do_twin_gates, do_twin_gates_global
import StaticAnalysis
from StaticAnalysis import session, team_session, pub_session, LOG
from StaticAnalysis.analysis.rune import (
    plot_player_routes, plot_player_positions, wisdom_rune_times,
    wisdom_rune_table, build_wisdom_rune_summary, plot_wisdom_table)
from math import isnan
from typing import List
from propubs.libs.vis import process_dataframe_timeplit
from StaticAnalysis.vis.flex_vis import (
    plot_flexstack, combine_pub_comp, get_flex_totals,
    get_flex_totals_pub, plot_flexstack_pub, fix_pubs_df_index)
from propubs.libs import TIME_LABELS
from propubs.libs.vis_comp import process_team_portraits
from sqlalchemy.orm import Query
from tqdm import tqdm, trange
from tqdm.contrib.logging import logging_redirect_tqdm
import concurrent.futures
pubeyes_session = pubeyes_Session()

import warnings
warnings.filterwarnings(
    "error",
    category=FutureWarning
)


PLOT_BASE_PATH = StaticAnalysis.CONFIG['output']['PLOT_OUTPUT']
# Figure dpi output
rcParams['savefig.dpi'] = 100
# Supress open fig warning
rcParams.update({'figure.max_open_warning': 0})
# Make sure were also logging libraries
LOG.enable('herotools')
LOG.enable('propubs')
# Time setup for use in the draft sections
DRAFT_TIME_LABELS = default_time_labels
DRAFT_TIME_LIST = default_time_list
PORTAIT_PUB_LABELS = default_time_labels
PORTAIT_PUB_LIST = default_time_list
# Time list for pubs
PUB_TIME_LIST = [
    datetime.now() - timedelta(days=31),
    datetime.now() - timedelta(days=7),
    datetime.now() - timedelta(days=3),
    # ImportantTimes['7_40'],
    datetime.now(),
    ]
PUB_TIME_LABELS = ['7 to 31 days', '3 to 7 days', '≤3 days']
LOG.debug(f"Draft times: {[f"{s}: {t} " for s,t in zip(DRAFT_TIME_LABELS, DRAFT_TIME_LIST)]}")
LOG.debug(f"Pub times: {[f"{s}: {t} " for s,t in zip(PUB_TIME_LABELS, PUB_TIME_LIST)]}")

#region argparse
arguments = ArgumentParser()
arguments.add_argument('--process_teams',
                       help='''Process specific team.''',
                       nargs='+')
arguments.add_argument('--using_leagues',
                       help='''Use replays only from these league ids.''',
                       nargs='*')
arguments.add_argument('--extra_stackid',
                       help='''Extra stack id matching,
                               only one team allowed.''',
                       type=str)
# arguments.add_argument('--use_dataset',
#                        help='''Use this or create a new dataset
#                                for these options.''')
arguments.add_argument('--reprocess',
                       help='''Remake plots regardless of metadata''',
                       action='store_true')
arguments.add_argument('--use_time',
                       help='''Specify a time from herotools.important_times
                               to use for cut.''',
                       nargs='+')
arguments.add_argument('--end_time',
                       help='''Specify a time from herotools.important_times
                               to use for the end of the section.''',
                       nargs='+')
arguments.add_argument('--custom_time',
                       help='''Specity a unix time to over-ride time cut.''',
                       type=int)
arguments.add_argument('--process_all',
                       help='''Process all teams in the TeamInfo database.''',
                       action='store_true')
arguments.add_argument('--skip_datasummary',
                       help='''Skip processing the data set summary plots.''',
                       action='store_true')
arguments.add_argument("--draft", action=argparse.BooleanOptionalAction)
arguments.add_argument("--positioning", action=argparse.BooleanOptionalAction)
arguments.add_argument("--wards", action=argparse.BooleanOptionalAction)
arguments.add_argument("--wards_separate", action=argparse.BooleanOptionalAction)
arguments.add_argument("--pregame_positioning", action=argparse.BooleanOptionalAction)
arguments.add_argument("--smoke", action=argparse.BooleanOptionalAction)
arguments.add_argument("--scans", action=argparse.BooleanOptionalAction)
arguments.add_argument("--summary", action=argparse.BooleanOptionalAction)
arguments.add_argument("--prioritypicks", action=argparse.BooleanOptionalAction)
arguments.add_argument("--counters", action=argparse.BooleanOptionalAction)
arguments.add_argument("--runes", action=argparse.BooleanOptionalAction)
arguments.add_argument("--tormentors", action=argparse.BooleanOptionalAction)
arguments.add_argument("--twin_gates", action=argparse.BooleanOptionalAction)
arguments.add_argument("--do_global", action=argparse.BooleanOptionalAction)

arguments.add_argument('--default_off', action='store_true', default=False)
arguments.add_argument('--pubs_updated', action='store_true', default=False)
arguments.add_argument('--scrim_time',
                       help='''Time cut for the scrims to be processed at.''')
arguments.add_argument('--scrim_endtime',
                       help='''Time cut for the scrims to be ended at.''')
arguments.add_argument('--statistic_time',
                       help='''Time cut for the statistical win rates.''')
#endregion


def get_create_metadata(team: TeamInfo, dataset="default"):
    team_path = Path(PLOT_BASE_PATH) / team.name
    dataset_path: Path = team_path / dataset
    if not team_path.exists():
        LOG.debug("Adding new team {}.".format(team.name))
        # Will make the whole tree up to path
        team_path.mkdir(parents=True, exist_ok=True)
        mkdir(team_path / 'wards')

    if not dataset_path.exists():
        dataset_path.mkdir(parents=True, exist_ok=True)
        mkdir(dataset_path / 'dire')
        mkdir(dataset_path / 'radiant')
        mkdir(dataset_path / 'counters')

    meta_json = team_path / 'meta_data.json'
    if meta_json.exists():
        with open(meta_json, 'r') as file:
            json_file = json.load(file)
        if dataset in json_file:
            return json_file[dataset]
        if dataset is None:
            return json_file

    return make_meta(dataset)


def store_metadata(team: TeamInfo, metadata):
    team_path = Path(PLOT_BASE_PATH) / team.name
    meta_json = team_path / 'meta_data.json'

    if meta_json.exists():
        with open(meta_json, 'r') as file:
            json_file = json.load(file)
    else:
        json_file = {}

    json_file[metadata['name']] = metadata
    with open(meta_json, 'w') as file:
        json.dump(json_file, file)

    return meta_json


def store_generalstats(team: TeamInfo, statstring: str):
    team_path = Path(PLOT_BASE_PATH) / team.name
    meta_json = team_path / 'meta_data.json'

    if meta_json.exists():
        with open(meta_json, 'r') as file:
            json_file = json.load(file)
    else:
        team_path.mkdir(parents=True, exist_ok=True)
        json_file = {}

    json_file['general_stats'] = statstring
    with open(meta_json, 'w') as file:
        json.dump(json_file, file)

    return meta_json


def get_generalstats(team: TeamInfo):
    team_path = Path(PLOT_BASE_PATH) / team.name
    meta_json = team_path / 'meta_data.json'

    if meta_json.exists():
        with open(meta_json, 'r') as file:
            json_file = json.load(file)

    return json_file.get('general_stats')



def exector_plot_fig_path(fig, path):
    fig.tight_layout()
    fig.savefig(path)
    fig.clf()
    plt.close(fig)
    LOG.debug(f"Executor finished {path}.")
    return


def process_global(global_json: dict, time: datetime, args: argparse.Namespace):
    dataset = global_json['name']
    r_filter = Replay.endTimeUTC >= time
    r_query = session.query(Replay).filter(r_filter)
    rids = {r.replayID for r in r_query}
    
    if not args.reprocess:
        try:
            existing = set(global_json['replays'])
            new_replays = existing != rids
        except KeyError:
            new_replays = True
        
        if not new_replays:
            LOG.info(f"No new replays for global dataset {dataset}, skipping.")
            
            return global_json

    LOG.info(f"Processing global plots for {dataset} @ {time}")
    output_path = Path(StaticAnalysis.CONFIG['output']['SUMMARY_PLOT_PATH'])
    # Progress bar
    tp_bar = tqdm(total=2, position=1, desc='Stacks', leave=False)
    # Stacks
    global_json['stacks'] = do_stacks_global(r_query, dataset, output_path)
    tp_bar.update()
    # Twin gate movement
    tp_bar.set_description('Gating')
    global_json['gates'] = do_twin_gates_global(r_query, session, dataset, output_path)
    
    # Save processed replays as a list!
    global_json['replays'] = list(rids)
    return global_json


def process_team(team: TeamInfo, metadata, time: datetime,
                 args: argparse.Namespace, end_time: datetime = None, extra_replay_list=None,
                 scrim_list=None):

    if len(team.players) != 5:
        LOG.error(f"Team {team.name} ({team.team_id}) has incorrect number of players ({len(team.players)})! Skipping!")
        return

    reprocess = args.reprocess
    extra_stackid = args.extra_stackid
    stat_time = ti if (ti := ImportantTimes.get(args.statistic_time)) is not None else time

    if extra_stackid is not None:
        team.extra_stackid = extra_stackid
    if end_time is not None:
        r_filter = Replay.endTimeUTC.between(time, end_time)
    else:
        r_filter = Replay.endTimeUTC >= time

    if extra_replay_list is not None:
        r_filter = and_(Replay.replayID.in_(extra_replay_list), r_filter)

    r_filter = and_(Replay.replayID.not_in([8178449560,]),
                    r_filter)
    r_filter = and_(Replay.league_ID.not_in([18769,]),
                    r_filter)
    try:
        r_query = team.get_replays(session).filter(r_filter)
    except SQLAlchemyError as e:
        LOG.opt(exception=True).error("Failed to retrieve replays for team {}".format(team.name))
        quit()

    # start = t.process_time()
    new_dire, dire_list = is_updated(session, r_query, team, Team.DIRE,
                                     metadata.get('replays_dire'), is_full_replay)
    new_radiant, radiant_list = is_updated(session, r_query, team, Team.RADIANT,
                                           metadata.get('replays_radiant'), is_full_replay)

    new_draft_dire, dire_drafts = is_updated(session, r_query, team, Team.DIRE,
                                     metadata.get('drafts_only_dire'), has_picks)
    new_draft_radiant, radiant_drafts = is_updated(session, r_query, team, Team.RADIANT,
                                     metadata.get('drafts_only_radiant'), has_picks)

    try:
        last_update_time = datetime.fromtimestamp(metadata['last_update_time'])
    except KeyError:
        last_update_time = datetime.now() - timedelta(days=30)
    pub_update_time = get_team_last_result(team, pub_session)
    if pub_update_time is BAD_TEAM_TIME_SENTINEL:
        pubs_updated = False
    else:
        pubs_updated = pub_update_time > last_update_time
        pubs_updated = True
    if reprocess:
        if r_query.count() != 0:
            new_dire = True
            new_radiant = True
            new_draft_radiant = True
            new_draft_dire = True
        elif extra_replay_list is not None:
            LOG.info(f"Could not reprocess scrims for {team.name}, no replays found in list:")
        # Still do pubs!
        pubs_updated = True
    # Disable pubs for forseeable future
    pubs_updated = args.pubs_updated
    if not new_dire and not new_radiant and not new_draft_dire and not new_draft_radiant:
        LOG.info("No new updates for {}".format(team.name))
        if pubs_updated:
            if metadata['name'] == 'Scrims' and r_query.count() == 0:
                LOG.debug("Skipping forced pubs for zero replay Scrims dataset.")
                return metadata
            LOG.debug("Pub data update true, remaking hero picks.")
            # No need to do limit plots as they are without pubs.
            # metadata = do_player_picks(team, metadata, r_filter, mintime=stat_time, maxtime=end_time)
            metadata = do_player_pubs(team, metadata, time, end_time)
            pub_bar = tqdm(total=3, position=2, desc='Portrait Picks', leave=False)
            metadata = do_portrait_picks(team, metadata, r_query, min_time=time)
            pub_bar.update()
            pub_bar.set_description('Reports')
            metadata['last_update_time'] = datetime.timestamp(datetime.now())
            path = store_metadata(team, metadata)
            LOG.debug("Metadata file updated at {}".format(str(path)))
            plt.close('all')

            LOG.debug("Making PDF report.")
            report_path = Path(PLOT_BASE_PATH) / team.name / metadata['name'] / f"{team.name}_{metadata['name']}.pdf"
            mini_report_path = Path(PLOT_BASE_PATH) / team.name / metadata['name'] / f"{team.name}_{metadata['name']}_mini.pdf"
            make_report(team, metadata, report_path)
            pub_bar.update()
            make_mini_report(team, metadata, mini_report_path)
            pub_bar.update()

            path = store_metadata(team, metadata)
            LOG.debug("Metadata file updated at {}".format(str(path)))

            return metadata

        return metadata
    LOG.info("Processing updates for {} @ {}".format(team.name, time))
    metadata['replays_dire'] = list(dire_list)
    metadata['drafts_only_dire'] = list(dire_drafts)
    metadata['replays_radiant'] = list(radiant_list)
    metadata['drafts_only_radiant'] = list(radiant_drafts)
    LOG.debug(f'Dire replays: {dire_list} ({metadata['name']})')
    LOG.debug(f'Radiant replays: {radiant_list} ({metadata['name']})')

    metadata['last_update_time'] = datetime.timestamp(datetime.now())
    # A nice string for the time
    metadata['time_string'] = f"From {time.astimezone(pytz.timezone('CET')).strftime('%Y-%m-%d')}"
    if end_time is not None:
        metadata['time_string'] += f" to {end_time.astimezone(pytz.timezone('CET')).strftime('%Y-%m-%d')}"

    LOG.debug("{} Process {}.".format(metadata['name'], team.name))
    tp_bar = tqdm(total=13, position=2, desc='Draft', leave=False)
    if args.draft:
        plt.close('all')
        start = t.process_time()
        metadata = do_draft(
            team, metadata, new_draft_dire, new_draft_radiant,
            r_filter, scrim_list=scrim_list)
        plt.close('all')
        LOG.debug(f"Processed drafts in {t.process_time() - start} ({metadata['name']})")
    tp_bar.update()
    tp_bar.set_description('Positioning')
    if args.positioning:
        start = t.process_time()
        metadata = do_positioning(team, r_query,
                                  -2*60, 10*60,
                                  metadata,
                                  new_dire, new_radiant
                                  )
        plt.close('all')
        LOG.debug(f"Processed positioning in {t.process_time() - start} ({metadata['name']})")
    tp_bar.update()
    tp_bar.set_description('Wards')
    if args.wards:
        start = t.process_time()
        metadata = do_wards(team, r_query, metadata, new_dire, new_radiant)
        plt.close('all')
        LOG.debug(f"Processed wards in {t.process_time() - start} ({metadata['name']})")
    tp_bar.update()
    tp_bar.set_description('Individual Wards')
    if args.wards_separate:
        # LOG.debug("Processing individual ward replays.")
        start = t.process_time()
        metadata = do_wards_separate(team, r_query, metadata, new_dire,
                                    new_radiant)
        plt.close('all')
        LOG.debug(f"Processed individual wards {t.process_time() - start} ({metadata['name']})")
    tp_bar.update()
    tp_bar.set_description('Positioning')
    if args.pregame_positioning:
        start = t.process_time()
        metadata = do_pregame_routes(team, r_query, metadata, new_dire,
                                     new_radiant, cache=True)
        plt.close('all')
        LOG.debug(f"Processed pre-game positioning in {t.process_time() - start} ({metadata['name']})")
    tp_bar.update()
    tp_bar.set_description('Smoke')
    if args.smoke:
        start = t.process_time()
        metadata = do_smoke(team, r_query, metadata, new_dire, new_radiant)
        plt.close('all')
        LOG.debug(f"Processed smoke in {t.process_time() - start} ({metadata['name']})")
    tp_bar.update()
    tp_bar.set_description('Scans')
    if args.scans:
        start = t.process_time()
        metadata = do_scans(team, r_query, metadata, new_dire, new_radiant)
        plt.close('all')
        LOG.debug(f"Processed scans in {t.process_time() - start} ({metadata['name']})")
    tp_bar.update()
    tp_bar.set_description('Runes')
    if args.runes:
        start = t.process_time()
        # Needed due to parallel plotting
        with matplotlib.rc_context({'figure.max_open_warning': 0}):
            metadata = do_runes(
                team, r_query, metadata, new_dire, new_radiant, reprocess=args.reprocess
                )
        plt.close('all')
        LOG.debug(f"Processed runes in {t.process_time() - start} ({metadata['name']})")
    tp_bar.update()
    tp_bar.set_description('Tormentors')
    if args.tormentors:
        start = t.process_time()
        metadata = do_tormentor_routes(
            team, r_query, metadata, new_dire,
            new_radiant, cache=True)
        metadata = do_tormentor_sentries(team, r_query, metadata)
        LOG.debug(f"Processed tormentors in {t.process_time() - start} ({metadata['name']})")
        plt.close('all')
    tp_bar.update()
    tp_bar.set_description('Twin Gates')
    if args.twin_gates:
        start = t.process_time()
        metadata = do_twin_gates(
            team, r_query, session, metadata)
        plt.close('all')
        LOG.debug(f"Processed twin gates in {t.process_time() - start} ({metadata['name']})")
    tp_bar.update()
    tp_bar.set_description('Summary')
    if args.summary:
        start = t.process_time()
        metadata = do_summary(team, r_query, metadata, r_filter, mintime=time, maxtime=end_time)
        metadata = do_summary(
            team, r_query, metadata, r_filter, mintime=time, maxtime=end_time,
            limit=5, postfix="limit5")
        # metadata = do_summary(team, l_query, metadata, r_filter, postfix="limit5")
        LOG.debug(f"Processed summary in {t.process_time() - start} ({metadata['name']})")
        start = t.process_time()
        metadata = do_player_picks(team, metadata, mintime=time, maxtime=end_time)
        # metadata = do_player_picks(team, metadata, r_filter, limit=5, postfix="limit5",
        #                            mintime=stat_time, maxtime=end_time)
        LOG.debug(f"Processed player picks in {t.process_time() - start} ({metadata['name']})")
        metadata = do_player_pubs(team, metadata, time, end_time)
        LOG.debug(f"Processed player pubs in {t.process_time() - start} ({metadata['name']})")
        start = t.process_time()
        metadata = do_portrait_picks(team, metadata, r_query, min_time=time)
        LOG.debug(f"Processed portrait picks in {t.process_time() - start} ({metadata['name']})")
        start = t.process_time()
        metadata = do_stacks_team(team, r_query, metadata)
        LOG.debug(f"Processed stacks in {t.process_time() - start} ({metadata['name']})")
        plt.close('all')
    tp_bar.update()
    tp_bar.set_description('Priority Picks')
    if args.prioritypicks:
        if new_dire or new_radiant:
            start = t.process_time()
            metadata = do_priority_picks(team, r_query, metadata)
            plt.close('all')
            LOG.debug(f"Processed priority picks in {t.process_time() - start} ({metadata['name']})")
    tp_bar.update()
    tp_bar.set_description('Counters')
    if args.counters:
        if new_dire or new_radiant:
            start = t.process_time()
            metadata = do_counters(team, r_query, metadata)
            LOG.debug(f"Processed counter picks in {t.process_time() - start} ({metadata['name']})")
    tp_bar.update()
    tp_bar.set_description('Reports and misc')
    start = t.process_time()
    metadata['stat_win_rate'] = do_statistics(team, r_query)
    LOG.debug(f"Processed statistics in {t.process_time() - start} ({metadata['name']})")

    LOG.debug("Making PDF report.")
    report_path = Path(PLOT_BASE_PATH) / team.name
    report_path = Path(PLOT_BASE_PATH) / team.name / metadata['name'] / f"{team.name}_{metadata['name']}.pdf"
    mini_report_path = Path(PLOT_BASE_PATH) / team.name / metadata['name'] / f"{team.name}_{metadata['name']}_mini.pdf"
    make_report(team, metadata, report_path)
    make_mini_report(team, metadata, mini_report_path)

    path = store_metadata(team, metadata)

    LOG.debug("Metadata file updated at {}".format(str(path)))
    tp_bar.update()

    return metadata


def get_team(name):
    t_filter = or_(TeamInfo.team_id == name, TeamInfo.name == name)
    team = team_session.query(TeamInfo).filter(t_filter).one_or_none()

    return team


def main(arguments):
    plt.ioff()
    args = arguments.parse_args()
    LOG.debug(args)
    # TIME_CUT = [ImportantTimes['PreviousMonth'], ]
    TIME_CUT = {}
    END_TIME = []

    if args.use_time is not None:
        for time in args.use_time:
            try:
                TIME_CUT[time] = ImportantTimes[time]
            except ValueError:
                LOG.info("--use_time must correspond to a time in ImportantTimes:")
                LOG.info(*(k for k in ImportantTimes.keys()))
                exit()
    if args.custom_time is not None:
        TIME_CUT = {"custom": datetime.utcfromtimestamp(args.custom_time),}
    # Ensure that if we have time limits we have the correct number.
    if args.end_time is not None:
        for time in args.end_time:
            if time not in ImportantTimes:
                LOG.info("--end_time must correspond to a time in ImportantTimes:")
                LOG.info(*(k for k in ImportantTimes.keys()))
                exit()
            END_TIME.append(ImportantTimes[time])
    else:
        END_TIME = [None] * len(TIME_CUT)

    if len(END_TIME) != len(TIME_CUT):
        LOG.info("If defined --end_time must have an end time for all --use_time and the custom time if set.")
        LOG.info(f"{args.end_time}")
        LOG.info(f"{args.use_time} + {args.custom_time}")
        exit()

    if args.scrim_endtime is not None:
        if args.scrim_endtime not in ImportantTimes:
            LOG.info("--end_time must correspond to a time in ImportantTimes:")
            LOG.info(*(k for k in ImportantTimes.keys()))
            exit()
    # if args.use_dataset:
    #     data_set_name = args.use_dataset
    # elif args.use_time:
    #     data_set_name = args.use_time
    # else:
    #     data_set_name = "default"

    default_process = not args.default_off
    if args.draft is None:
        args.draft = default_process
    if args.positioning is None:
        args.positioning = default_process
    if args.wards is None:
        args.wards = default_process
    if args.wards_separate is None:
        args.wards_separate = default_process
    if args.pregame_positioning is None:
        args.pregame_positioning = default_process
    if args.smoke is None:
        args.smoke = default_process
    if args.scans is None:
        args.scans = default_process
    if args.summary is None:
        args.summary = default_process
    if args.counters is None:
        args.counters = default_process
    if args.prioritypicks is None:
        args.prioritypicks = default_process
    if args.runes is None:
        args.runes = default_process
    if args.tormentors is None:
        args.tormentors = default_process
    if args.twin_gates is None:
        args.twin_gates = default_process
    if args.do_global is None:
        args.do_global = default_process

    scims_json = StaticAnalysis.CONFIG['scrims']['SCRIMS_JSON']
    try:
        with open(scims_json) as file:
            SCRIM_REPLAY_DICT = json.load(file)
    except IOError:
        LOG.opt(exception=True).error(f"Failed to read scrim_list {scims_json}")
        raise

    if args.process_teams is not None:
        for proc_team in (team_bar := tqdm(args.process_teams, position=0, desc='Team')):
            if args.extra_stackid is not None and len(args.process_teams) > 1:
                LOG.error("Extra stack id only supported with one team.")
                exit()
            team = get_team(proc_team)
            if team is None:
                LOG.error("Unable to find team {} in database!"
                      .format(proc_team))
                continue
            team_bar.set_description(team.name)

            if args.statistic_time:
                # Add scrims if we have them
                scrim_list = []
                if args.scrim_time and team is not None:
                    team_scrims = SCRIM_REPLAY_DICT.get(str(team.team_id))
                    if team_scrims:
                        scrim_list = list(team_scrims.keys())

                if args.statistic_time in nice_time_names:
                    time_name = nice_time_names[args.statistic_time]
                else:
                    time_name = args.statistic_time
                stat_string = f"Data set - {time_name}<br>\n"
                stat_string += do_general_stats(team, ImportantTimes[args.statistic_time],
                                                args, replay_list=scrim_list)
                store_generalstats(team, stat_string)

            team_scrims = SCRIM_REPLAY_DICT.get(str(team.team_id))
            if team_scrims is not None:
                scrim_list = list(team_scrims.keys())
            else:
                scrim_list = None

            for time, end in (ttime_bar := tqdm(
                list(zip(TIME_CUT, END_TIME)), position=1, desc='Time', leave=False)):
                data_set_name = time
                metadata = get_create_metadata(team, data_set_name)
                ttime_bar.set_description(f'Time {time}')
                LOG.debug(f'{team.name} ({time})')
                metadata['time_cut'] = TIME_CUT[time].timestamp()

                process_team(team, metadata, TIME_CUT[time], args, end_time=end,
                             scrim_list=scrim_list)

            if args.scrim_time:
                done_scrims = True

                if team_scrims is None:
                    LOG.info(f"No scrims for {team.name}. Skipping.")
                else:
                    end_time = None
                    if args.scrim_endtime is not None:
                        end_time = ImportantTimes[args.scrim_endtime]
                    metadata = get_create_metadata(team, "Scrims")
                    metadata['time_cut'] = ImportantTimes[args.scrim_time].timestamp()
                    team_bar.set_description(f'{team.name} (Scrims @ {args.scrim_time})')
                    LOG.debug(f'{team.name} (Scrims @ {args.scrim_time}')
                    process_team(team, metadata, ImportantTimes[args.scrim_time],
                                 args, end_time=end_time, extra_replay_list=scrim_list,
                                 scrim_list=scrim_list)

    if args.do_global:
        LOG.debug(f"Processing global plots for datasets {args.use_time}")
        global_path = Path(StaticAnalysis.CONFIG['output']['SUMMARY_PLOT_PATH']) / "global_plots.json"
        if not global_path.exists():
            global_json = {}
        else:
            with open(global_path, 'r') as jfile:
                global_json = json.load(jfile)
        if args.use_time is not None:
            for t in args.use_time:
                if t in global_json:
                    LOG.debug(f"Loading existing dataset json for {t}")
                    dataset_json = global_json[t]
                else:
                    LOG.debug(f"Creating a new dataset json for {t}")
                    dataset_json = {
                        "name": t,
                        "replays": [],
                        "time_cut": f"{ImportantTimes[t]}"
                    }
                global_json[t] = process_global(dataset_json, ImportantTimes[t], args)
            with open(global_path, 'w') as file:
                json.dump(global_json, file)

    if args.process_all:
        for team in team_session.query(TeamInfo):
            metadata = get_create_metadata(team, data_set_name)
            metadata['time_cut'] = TIME_CUT.timestamp()
            process_team(team, metadata, TIME_CUT, args)

    # if not args.skip_datasummary:
    #     do_datasummary()

if __name__ == "__main__":
    with logging_redirect_tqdm():
        main(arguments)