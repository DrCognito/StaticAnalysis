from collections.abc import Generator
from datetime import datetime
from itertools import chain, islice

from sqlalchemy import ColumnElement, and_, or_, select
from sqlalchemy.orm import Query, Session

from StaticAnalysis import LOG
from StaticAnalysis.lib.team_info import TeamInfo
from StaticAnalysis.replays.Player import Player, PlayerStatus
from StaticAnalysis.replays.Replay import Replay, Team
from StaticAnalysis.replays.Rune import Rune
from StaticAnalysis.replays.TeamSelections import PickBans, TeamSelections
from typing import Generic, TypeVar

T = TypeVar("T")

class PlayerContext(Generic[T]):
    def __init__(self, item: T, player: Player, team: TeamInfo) -> None:
        self.item = item
        self.player = player
        self.team = team
        # Properties
        self.__on_team: bool | None = None
        self._win: bool | None = None
        self._time: datetime | None = None

    @property
    def on_team(self):
        if self.__on_team is None:
            team_side = self.player.replay.get_side(self.team)
            if team_side is None:
                LOG.debug(
                    f"Player {self.player.steamID} @ {self.player.replayID} missing main team {self.team.name}/{self.team.team_id}"
                    )
            self.__on_team = team_side == self.player.team

        return self.__on_team

    @on_team.setter
    def on_team(self, on_team: bool):
        self.__on_team = on_team

    @property
    def win(self):
        if self._win is None:
            self._win = self.player.team == self.player.replay.winner

        return self._win

    @win.setter
    def win(self, win: bool):
        self._win = win

    @property
    def time(self) -> datetime:
        if self._time is None:
            self._time = self.player.replay.endTimeUTC

        return self._time

    def __repr__(self) -> str:
        return f"Player {self.player.steamID} @ {self.player.replayID}, team {self.team.name}"


class PlayerContainer:

    def __init__(
        self, session: Session, filter: ColumnElement[bool], team: TeamInfo
        ):
        self.p_query = session.scalars(
            select(Player).where(
                filter
            )
        )
        self.players = list(self.p_query)
        self.team = team

    def heroes(self) -> Generator[PlayerContext]:
        for p in self.players:
            yield PlayerContext(p.hero, p, self.team)

    def positioning(self,
        min_time: int, max_time: int,
        side: Team | None = None, limit: int | None = None) -> Generator[PlayerContext[PlayerStatus]]:
        if side is not None:
            p_filtered = filter(lambda x: x.team == side, self.players)
        else:
            p_filtered = self.players

        if limit is not None:
            p_filtered = islice(p_filtered, limit)

        for p in p_filtered:
            for pos in p.get_position_range(min_time, max_time):
                yield PlayerContext(pos, p, self.team)


class TeamPlayerContainer:

    def __init__(
        self, team: TeamInfo, session: Session,
        min_time: datetime, max_time: datetime | None = None) -> None:

        self.team = team
        self.session = session

        self.min_time = min_time
        self.max_time = max_time
        if max_time is None:
            self.filter = Player.endGameTime >= min_time
        else:
            self.filter = Player.endGameTime.between(min_time, max_time)

        # [] temps for initing players later
        self._player: list[PlayerContainer | None] = [None] * 5

    def __getitem__(self, key):
        if key > 4:
            raise KeyError("Attempt to get player beyond 5th.")

        if self._player[key] is None:
            try:
                tp = self.team.players[key]
            except KeyError:
                LOG.error(
                    f"Expected TeamPlayer @{key} missing in team info."
                )
            filter = and_(self.filter, Player.steamID == tp.player_id)
            self._player[key] = PlayerContainer(self.session, filter, self.team)

        return self._player[key]

    @property
    def players(self):
        for i in range(5):
            for p in self[i].players:
                yield PlayerContext(p, p, self.team)
