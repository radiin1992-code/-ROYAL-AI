from dataclasses import dataclass,field
from typing import Dict,List,Optional

@dataclass
class Unit:
 name:str; side:str; lane:str; hp:float; max_hp:float; damage:float; speed:float; attack_range:float; role:str; splash:bool=False; air:bool=False; progress:float=0; cooldown:float=0; screen_x:Optional[float]=None; screen_y:Optional[float]=None; velocity_x:Optional[float]=None; velocity_y:Optional[float]=None

@dataclass
class Tower:
 side:str; lane:str; hp:float=1800; max_hp:float=1800; damage:float=95; attack_range:float=3.5; cooldown:float=0

@dataclass
class PlayerState:
 elixir:float=5; hand:List[str]=field(default_factory=list); draw_pile:List[str]=field(default_factory=list); played:int=0

@dataclass
class BattleState:
 time_left:int=180; players:Dict[str,PlayerState]=field(default_factory=dict); towers:Dict[tuple,Tower]=field(default_factory=dict); units:List[Unit]=field(default_factory=list); winner:Optional[str]=None; log:List[str]=field(default_factory=list)
 def __post_init__(self):
  if not self.players:self.players={s:PlayerState() for s in ("blue","red")}
  if not self.towers:self.towers={(s,l):Tower(s,l) for s in ("blue","red") for l in ("left","right")}

@dataclass(frozen=True)
class Action:
 kind:str
 card:Optional[str]=None
 lane:Optional[str]=None
 placement:str="middle"
