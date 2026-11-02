'''
Container for replays for a data section.
'''
from sqlalchemy.orm import Query, Session
from StaticAnalysis.replays.Replay import Replay, Team
from StaticAnalysis.replays.Rune import Rune
from StaticAnalysis.replays.TeamSelections import TeamSelections, PickBans
from StaticAnalysis.lib.team_info import TeamInfo
from StaticAnalysis import LOG
from datetime import datetime
from typing import Generator
from itertools import chain

class ReplayContainer():
    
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
