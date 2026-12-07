from pathlib import Path

from StaticAnalysis import CONFIG
from StaticAnalysis.analysis.draft_vis import replay_draft_image
from StaticAnalysis.replays.replay_container import ReplayContainer

PLOT_BASE_PATH = CONFIG['output']['PLOT_OUTPUT']

def do_draft(
    team_res: ReplayContainer, metadata: dict, per_side_limit=None, scrim_list: list | None = None,
    update_dire: bool = True, update_radiant: bool = True):
    '''Produces draft images from the replays in r_query.
       Will only proceed for sides with update = True.
    '''
    if not update_dire and not update_radiant:
        return metadata


    team_path = Path(PLOT_BASE_PATH) / team_res.team.name / metadata['name']
    team_path.mkdir(parents=True, exist_ok=True)
    (team_path / 'dire').mkdir(parents=True, exist_ok=True)
    (team_path / 'radiant').mkdir(parents=True, exist_ok=True)

    def _save_store(drafts: list, file_stem: str):
        outputs = []
        for count, d in enumerate(drafts):
            output = team_path / f"{file_stem}_{count}.png"

            # d = d.convert("RGB")
            d.save(output, dpi=(50, 50), optimize=True)

            relpath = str(output.relative_to(Path(PLOT_BASE_PATH)))
            outputs.append(relpath)

        return outputs

    def _clean_up_plots(paths: list):
        """Assumes the path is saved as a relative path"""
        if not paths:
            return
        if type(paths) is not list:
            paths = [paths, ]
        for p in paths:
            plot_path: Path = Path(PLOT_BASE_PATH) / p
            try:
                plot_path.unlink()
            except FileNotFoundError:
                LOG.warning(f"Plot not found! {plot_path}")

    if update_dire:
        # Double the limit when we have one side, make sure we do not throw with None.
        replays = team_res.dire[:2*per_side_limit] if per_side_limit else team_res.dire
        dire_drafts = replay_draft_image(
            replays,
            team_res.team,
            team_res.team.name,
            scrim_list=scrim_list)
        _clean_up_plots(metadata.get('plot_dire_drafts'))
        if dire_drafts is not None:
            metadata['plot_dire_drafts'] = _save_store(dire_drafts, 'dire/drafts')

    if update_radiant:
        # Double the limit when we have one side, make sure we do not throw with None.
        replays = team_res.radiant[:2*per_side_limit] if per_side_limit else team_res.radiant
        radiant_drafts = replay_draft_image(
            replays,
            team_res.team,
            team_res.team.name,
            scrim_list=scrim_list)
        _clean_up_plots(metadata.get('plot_radiant_drafts'))
        if radiant_drafts is not None:
            metadata['plot_radiant_drafts'] = _save_store(radiant_drafts, 'radiant/drafts')

    if update_radiant or update_dire:
        replays = team_res.replays[:per_side_limit]
        drafts_first = replay_draft_image(
            replays,
            team_res.team,
            team_res.team.name,
            second_pick=False,
            scrim_list=scrim_list)
        _clean_up_plots(metadata.get('plot_drafts_first'))
        if drafts_first is not None:
            metadata['plot_drafts_first'] = _save_store(drafts_first, 'drafts_first')

        drafts_second = replay_draft_image(
        replays,
        team_res.team,
        team_res.team.name,
        first_pick=False,
        scrim_list=scrim_list)
        _clean_up_plots(metadata.get('plot_drafts_second'))
        if drafts_second is not None:
            metadata['plot_drafts_second'] = _save_store(drafts_second, 'drafts_second')

        drafts_all = replay_draft_image(
            replays,
            team_res.team,
            team_res.team.name,
            scrim_list=scrim_list)
        _clean_up_plots(metadata.get('plot_drafts_all'))
        if drafts_all is not None:
            metadata['plot_drafts_all'] = _save_store(drafts_all, 'drafts_all')

    return metadata
