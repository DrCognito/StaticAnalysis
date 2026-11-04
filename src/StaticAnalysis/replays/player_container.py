from sqlalchemy.orm import Query, Session
from sqlalchemy import or_, ColumnElement, select, and_
from StaticAnalysis.replays.Replay import Replay, Team
from StaticAnalysis.replays.Rune import Rune
from StaticAnalysis.replays.TeamSelections import TeamSelections, PickBans
from StaticAnalysis.replays.Player import Player
from StaticAnalysis.lib.team_info import TeamInfo
from StaticAnalysis import LOG
from datetime import datetime
from typing import Generator
from itertools import chain

class PlayerContext():
    def __init__(self, item, player: Player, team: TeamInfo) -> None:
        self.item = item
        self.player = player
        self.team = team
        # Properties
        self.__on_team = None
    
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
    
    def __repr__(self) -> str:
        return f"Player {self.player.steamID} @ {self.player.replayID}, team {self.team.name}"


class PlayerContainer():
    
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
            

class TeamPlayerContainer():
    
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
