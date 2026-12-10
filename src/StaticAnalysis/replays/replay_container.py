'''
Container for replays for a data section.
'''
from collections.abc import Generator
from datetime import datetime
from itertools import chain
from typing import Generic, TypeVar

from propubs.model.team_info import TeamPlayer
from sqlalchemy.orm import Query
from sqlalchemy.orm.session import Session

from StaticAnalysis import LOG
from StaticAnalysis.lib.team_info import TeamInfo
from StaticAnalysis.replays.Player import PlayerStatus
from StaticAnalysis.replays.Replay import Replay, Team
from StaticAnalysis.replays.Rune import Rune
from StaticAnalysis.replays.TeamSelections import PickBans

T = TypeVar("T")

class SelectionContext(Generic[T]):
    def __init__(self, item: T, on_team: bool, new_replay: bool) -> None:
        self.item = item
        self.on_team = on_team
        self.new_replay = new_replay


class ReplayContainer:

    def __init__(
        self, r_query: Query[Replay], dataset: str, team: TeamInfo,
        min_time: datetime, max_time: datetime | None = None
        ):
        # Ensure replay ID descending
        self.team = team
        self.r_query = r_query.order_by(Replay.replayID.desc())
        self.replays: list[Replay] = []
        self.dire: list[Replay] = []
        self.radiant: list[Replay] = []
        for r in self.r_query:
            self.replays.append(r)
            side = r.get_side(team)
            if side == Team.DIRE:
                self.dire.append(r)
            elif side == Team.RADIANT:
                self.radiant.append(r)
            else:
                LOG.warning(f"{r.replayID} missing main team {team.name}/{team.team_id}")

    def hero_selections(self, limit: int | None = None, side: Team | None = None) -> Generator[SelectionContext[PickBans]]:
        if side == Team.DIRE:
            replays = self.dire
        elif side == Team.RADIANT:
            replays = self.radiant
        else:
            replays = self.replays
        new_replay = True
        for r in replays[:limit]:
            # If we set the team side we dont need to determine it again.
            r_side = r.get_side(self.team) if side is None else side

            for sel in chain(r.teams[0].draft, r.teams[1].draft):
                yield SelectionContext(sel, r_side == sel.team, new_replay)
                new_replay = False
            # Reset new_replay for the next one
            new_replay = True

    def replay_playerstatus(
        self, min_time: int, max_time: int | None, player: TeamPlayer,
        session: Session,
        limit: int | None = None, side: Team | None = None,
        ) -> Generator[PlayerStatus]:

        # Setup the subquery
        if side is not None:
            subquery = self.r_query.filter(
                Replay.get_side_filter(self.team, side)
            )
        else:
            subquery = self.r_query
        if limit is not None:
            subquery = subquery.limit(limit).subquery()
        else:
            subquery = subquery.subquery()

        # Setup the PlayerStatus requirements
        p_filter = (PlayerStatus.steamID == player.player_id)
        if max_time is None:
            t_filter = (PlayerStatus.game_time >= min_time)
        else:
            t_filter = (PlayerStatus.game_time.between(min_time, max_time))

        p_query = session.query(PlayerStatus).filter(p_filter).filter(t_filter).join(subquery)
        yield from p_query

    def team_selections(self, limit: int | None = None) -> Generator[PickBans]:
        for r in self.replays[:limit]:
            side = r.get_side(self.team)
            if side == Team.DIRE:
                yield from r.get_team_dict()[Team.DIRE].draft
            elif side == Team.RADIANT:
                yield from r.get_team_dict()[Team.RADIANT].draft
            else:
                LOG.warning(
                    f"{r.replayID} missing main team {self.team.name}/{self.team.team_id}"
                    )

    def opp_selections(self, limit: int | None = None) -> Generator[PickBans]:
        for r in self.replays[:limit]:
            side = r.get_side(self.team)
            if side == Team.DIRE:
                yield from r.get_team_dict()[Team.RADIANT].draft
            elif side == Team.RADIANT:
                yield from r.get_team_dict()[Team.DIRE].draft
            else:
                LOG.warning(
                    f"{r.replayID} missing main team {self.team.name}/{self.team.team_id} so opposition undefined."
                    )

    def order_team_selections(self, limit: int | None = None) -> Generator[tuple[bool, PickBans]]:
        for r in self.replays[:limit]:
            side = r.get_side(self.team)
            if side == Team.DIRE:
                is_first = r.get_team_dict()[Team.DIRE].firstPick
                for p in r.get_team_dict()[Team.DIRE].draft:
                    yield (is_first, p)
            elif side == Team.RADIANT:
                is_first = r.get_team_dict()[Team.RADIANT].firstPick
                for p in r.get_team_dict()[Team.RADIANT].draft:
                    yield (is_first, p)
            else:
                LOG.warning(
                    f"{r.replayID} missing main team {self.team.name}/{self.team.team_id} so opposition undefined."
                    )

    def runes(self, limit: int | None = None) -> Generator[tuple[bool, Rune]]:
        for rep in self.replays[:limit]:
            # Team info in replay
            side = rep.get_side(self.team)
            rune: Rune
            for rune in rep.runes:
                yield (rune.team == side, rune)

    def replay_ids(self, side: Team | None = None) -> list[int]:
        if side == Team.DIRE:
            r_col = self.dire
        elif side == Team.RADIANT:
            r_col = self.radiant
        else:
            r_col = self.replays

        return [r.replayID for r in r_col]
