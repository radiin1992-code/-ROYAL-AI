"""Compact sandbox combat profiles. These are abstractions, not live balance stats."""
from dataclasses import dataclass

from .knowledge import CARD_CATALOG

@dataclass(frozen=True)
class Card:
    name: str
    cost: int
    role: str
    hp: float = 0
    damage: float = 0
    speed: float = 1
    range: float = 1
    splash: bool = False
    air: bool = False

CARDS = {
    "knight": Card("Knight",3,"tank",620,58),
    "archers": Card("Archers",3,"ranged",190,48,1,3.5,air=True),
    "giant": Card("Giant",5,"win_condition",1500,95,.65),
    "fireball": Card("Fireball",4,"spell",damage=260,range=3,splash=True,air=True),
    "skeletons": Card("Skeletons",1,"swarm",100,25,1.5),
    "musketeer": Card("Musketeer",4,"ranged",360,82,1,4,air=True),
    "mini_pekka": Card("Mini P.E.K.K.A",4,"tank_killer",650,190,1.1),
    "bomber": Card("Bomber",2,"splash",260,68,1,3,splash=True),
    "valkyrie": Card("Valkyrie",4,"splash",720,90,.9,1.2,splash=True),
    "baby_dragon": Card("Baby Dragon",4,"air_splash",560,72,.9,3,splash=True,air=True),
    "hog_rider": Card("Hog Rider",4,"win_condition",720,115,1.7),
    "cannon": Card("Cannon",3,"building",700,75,0,4),
    "zap": Card("Zap",2,"spell",damage=95,range=2.5,splash=True,air=True),
    "goblins": Card("Goblins",2,"swarm",230,48,1.4),
    "skeleton_army": Card("Skeleton Army",3,"swarm",320,65,1.5),
    "bats": Card("Bats",2,"air_splash",160,45,1.6,2,air=True),
    "minions": Card("Minions",3,"ranged",320,70,1.2,3,air=True),
    "giant_snowball": Card("Giant Snowball",2,"spell",damage=75,range=3,splash=True,air=True),
    "wizard": Card("Wizard",5,"splash",480,105,.9,3.5,splash=True,air=True),
    "pekka": Card("P.E.K.K.A",7,"tank_killer",1800,360,.65),
    "inferno_tower": Card("Inferno Tower",5,"building",1100,230,0,5),
    "inferno_dragon": Card("Inferno Dragon",4,"tank_killer",650,220,.8,3,air=True),
    "guards": Card("Guards",3,"swarm",260,55,1.2),
    "hunter": Card("Hunter",4,"ranged",650,180,.9,3,air=True),
    "tesla": Card("Tesla",4,"building",800,120,0,4,air=True),
    "bomb_tower": Card("Bomb Tower",4,"building",900,95,0,4,splash=True),
    "tombstone": Card("Tombstone",3,"building",500,0,0,0),
    "arrows": Card("Arrows",3,"spell",damage=150,range=3,splash=True,air=True),
    "the_log": Card("The Log",2,"spell",damage=110,range=4,splash=True),
    "barbarian_barrel": Card("Barbarian Barrel",2,"spell",damage=90,range=3,splash=True),
    "poison": Card("Poison",4,"spell",damage=180,range=3,splash=True,air=True),
    "tornado": Card("Tornado",3,"spell",damage=30,range=3,splash=True,air=True),
    "electro_wizard": Card("Electro Wizard",4,"ranged",550,90,1,3.5,air=True),
    "electro_dragon": Card("Electro Dragon",5,"air_splash",700,90,.7,3,splash=True,air=True),
    "electro_spirit": Card("Electro Spirit",1,"swarm",120,45,1.5,2,splash=True,air=True),
    "minion_horde": Card("Minion Horde",5,"air_splash",500,100,1.2,3,splash=True,air=True),
}
# Fill the catalogue with conservative profiles for cards whose full combat
# statistics are not yet modeled. Unknown spells are deliberately excluded by
# the policy rather than cast without an effect model.
for _key, _ref in CARD_CATALOG.items():
    if _key in CARDS or _ref.elixir is None:
        continue
    if _ref.kind == "spell":
        _role = "unsupported_spell"
    elif _ref.kind == "building":
        _role = "building"
    else:
        _role = "generic"
    # Unknown non-spell cards still need a viable conservative sandbox profile;
    # zero-HP placeholders vanished immediately and made matchup tests fake.
    if _role == "building":
        CARDS[_key] = Card(_ref.name, _ref.elixir, _role, 700, 55, 0, 4)
    elif _role == "generic":
        CARDS[_key] = Card(_ref.name, _ref.elixir, _role, 400, 55, 1, 1)
    else:
        CARDS[_key] = Card(_ref.name, _ref.elixir, _role)

# Evolution detector classes remain distinct labels but use the base card profile.
CARDS["giant_snowball_evo"] = CARDS["giant_snowball"]

STARTER_DECK = ["knight","archers","giant","fireball","skeletons","musketeer","mini_pekka","zap"]
