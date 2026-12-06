"""Illustrative sandbox cards; values are abstractions, not official game statistics."""
from dataclasses import dataclass
@dataclass(frozen=True)
class Card:
    name:str; cost:int; role:str; hp:float=0; damage:float=0; speed:float=1; range:float=1; splash:bool=False; air:bool=False
CARDS={
"knight":Card("Knight",3,"tank",620,58),"archers":Card("Archers",3,"ranged",190,48,1,3.5,air=True),"giant":Card("Giant",5,"win_condition",1500,95,.65),"fireball":Card("Fireball",4,"spell",damage=260,range=3,splash=True,air=True),"skeletons":Card("Skeletons",1,"swarm",100,25,1.5),"musketeer":Card("Musketeer",4,"ranged",360,82,1,4,air=True),"mini_pekka":Card("Mini P.E.K.K.A",4,"tank_killer",650,190,1.1),"bomber":Card("Bomber",2,"splash",260,68,1,3,splash=True),"valkyrie":Card("Valkyrie",4,"splash",720,90,.9,1.2,splash=True),"baby_dragon":Card("Baby Dragon",4,"air_splash",560,72,.9,3,splash=True,air=True),"hog_rider":Card("Hog Rider",4,"win_condition",720,115,1.7),"cannon":Card("Cannon",3,"building",700,75,0,4),"zap":Card("Zap",2,"spell",damage=95,range=2.5,splash=True,air=True),"goblins":Card("Goblins",2,"swarm",230,48,1.4),"giant_snowball":Card("Giant Snowball",2,"spell",damage=75,range=3,splash=True,air=True),"wizard":Card("Wizard",5,"splash",480,105,.9,3.5,splash=True,air=True)}
STARTER_DECK=["knight","archers","giant","fireball","skeletons","musketeer","mini_pekka","zap"]
