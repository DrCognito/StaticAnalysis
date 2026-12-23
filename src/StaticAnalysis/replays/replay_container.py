'''
Container for replays for a data section.
'''
from collections import defaultdict
from collections.abc import Generator
from datetime import datetime
from itertools import chain, repeat
from typing import Generic, TypeVar

from propubs.libs.util import convert_to_64_bit
from propubs.model.team_info import TeamPlayer
from sqlalchemy import and_, or_, select
from sqlalchemy.orm import Query
from sqlalchemy.orm.session import Session

from StaticAnalysis import LOG
from StaticAnalysis.lib.team_info import TeamInfo
from StaticAnalysis.replays.Player import PlayerStatus
from StaticAnalysis.replays.Replay import Replay, Team
from StaticAnalysis.replays.Rune import Rune
from StaticAnalysis.replays.Stacks import PlayerStack
from StaticAnalysis.replays.TeamSelections import PickBans
from functools import singledispatchmethod, cache
import numpy as np

T = TypeVar("T")

class ReplayContext(Generic[T]):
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
        self._match_count_cache: dict[int,int] = {}
        for r in self.r_query:
            self.replays.append(r)
            side = r.get_side(team)
            if side == Team.DIRE:
                self.dire.append(r)
            elif side == Team.RADIANT:
                self.radiant.append(r)
            else:
                LOG.warning(f"{r.replayID} missing main team {team.name}/{team.team_id}")

    def hero_selections(self, limit: int | None = None, side: Team | None = None) -> Generator[ReplayContext[PickBans]]:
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
                yield ReplayContext(sel, r_side == sel.team, new_replay)
                new_replay = False
            # Reset new_replay for the next one
            new_replay = True


    def player_stacks(
        self, limit: int | None = None, side: Team | None = None
        ) -> Generator[ReplayContext[PlayerStack]]:
            if side == Team.DIRE:
                replays = self.dire
            elif side == Team.RADIANT:
                replays = self.radiant
            else:
                replays = self.replays

            for r in replays[:limit]:
                new_replay = True
                r_side = r.get_side(self.team) if side is None else side
                for s in r.player_stacks:
                    if s.team != r_side:
                         continue
                    yield ReplayContext(s, True, new_replay)
                    new_replay = False

    def replay_playerstatus(
        self, min_time: int, max_time: int | None, player: TeamPlayer | list[TeamPlayer],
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
        try:
            steamIDs = { p.player_id for p in player }
            p_filter = PlayerStatus.steamID.in_(steamIDs)
        except TypeError:
            p_filter = (PlayerStatus.steamID == player.player_id)

        if max_time is None:
            t_filter = (PlayerStatus.game_time >= min_time)
        else:
            t_filter = (PlayerStatus.game_time.between(min_time, max_time))

        p_query = session.query(PlayerStatus).filter(p_filter).filter(t_filter).join(subquery)
        yield from p_query

    def replay_playerstatus2(
        self, min_time: int, max_time: int | None, player: list[TeamPlayer],
        session: Session,
        limit: int | None = None, side: Team | None = None,
        ) -> Generator[PlayerStatus]:
        if side is None:
            replays = self.replays
        elif side == Team.DIRE:
            replays = self.dire
        elif side == Team.RADIANT:
            replays = self.radiant
        else:
            raise ValueError("Invalid side specificed")

        # Get the relevant replayIDs for each player
        player_rids = {p.player_id:set() for p in player}
        for r in replays[:limit]:
            if side is not None:
                r_side = side
            else:
                r_side = r.get_side(self.team)
            valid_players = {p.steamID for p in  r.players if p.team == r_side}
            for p in player:
                if p.player_id in valid_players:
                    player_rids[p.player_id].add(r.replayID)
        # Convert this to replayIDs:playerIDs to compress the number of or_ queries
        replay_pids = defaultdict(list)
        for p,r in player_rids.items():
            replay_pids[tuple(r)].append(p)
        # Build the player filter
        if len(replay_pids) == 1:
            p_filter = and_(
                PlayerStatus.replayID.in_(next(iter(replay_pids.keys()))),
                PlayerStatus.steamID.in_(next(iter(replay_pids.values())))
            )
        else:
            p_filter = or_(
                and_(PlayerStatus.replayID.in_(r), PlayerStatus.steamID.in_(p))
                for r,p in replay_pids.items()
            )

        # Time filter
        if max_time is None:
            t_filter = (PlayerStatus.game_time >= min_time)
        else:
            t_filter = (PlayerStatus.game_time.between(min_time, max_time))

        p_query = session.query(PlayerStatus).filter(p_filter).filter(t_filter)
        yield from p_query

    def replay_playerstatus3(
        self, min_time: int, max_time: int | None, player: TeamPlayer | list[TeamPlayer],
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
        try:
            steamIDs = { p.player_id for p in player }
            p_filter = PlayerStatus.steamID.in_(steamIDs)
        except TypeError:
            p_filter = (PlayerStatus.steamID == player.player_id)

        if max_time is None:
            t_filter = (PlayerStatus.game_time >= min_time)
        else:
            t_filter = (PlayerStatus.game_time.between(min_time, max_time))

        dire_query = select(PlayerStatus).where(
            PlayerStatus.replayID.in_([r.replayID for r in self.dire]),
            p_filter,
            t_filter,
            PlayerStatus.team == Team.DIRE,
        )
        radiant_query = select(PlayerStatus).where(
            PlayerStatus.replayID.in_([r.replayID for r in self.radiant]),
            p_filter,
            t_filter,
            PlayerStatus.team == Team.RADIANT
        )
        if side is None:
            yield from session.scalars(dire_query)
            yield from session.scalars(radiant_query)
        elif side == Team.RADIANT:
            yield from session.scalars(radiant_query)
        elif side == Team.DIRE:
            yield from session.scalars(dire_query)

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

    def team_side_replay(self, replay_id: int) -> Team | None:
        for r in self.replays:
            if r.replayID == replay_id:
                return r.get_side(self.team)

        return None

    @singledispatchmethod
    def player_match_count(self, steam_id: int | np.int64 | np.int32, side: Team | None = None) -> int:
        # Make sure we have the right sort of ID
        steam_id = convert_to_64_bit(steam_id)
        # Setup the itterator for the right team(s) and team match indicator.
        if side is None:
            _itt = chain(zip(self.dire, repeat(Team.DIRE)), zip(self.radiant, repeat(Team.RADIANT)))
        elif side == Team.DIRE:
            _itt = zip(self.dire, repeat(Team.DIRE))
        elif side == Team.RADIANT:
            _itt = zip(self.radiant, repeat(Team.RADIANT))
        if self._match_count_cache.get((steam_id, side)) is None:
            count = 0
            for r, s in _itt:
                for p in r.players:
                    if p.team != s:
                        continue
                    if p.steamID == steam_id:
                        count += 1
                        break
            self._match_count_cache[(steam_id, side)] = count

        return self._match_count_cache[(steam_id, side)]

    @player_match_count.register
    def _(self, steam_id: TeamPlayer, side: Team | None = None) -> int:
        return self.player_match_count(steam_id.player_id, side)
