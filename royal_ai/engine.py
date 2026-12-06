from .cards import CARDS
from .models import Action,Unit

PLACEMENT_PROGRESS = {
    "back": 0.05,
    "middle": 0.28,
    "bridge": 0.58,
    "defensive": 0.18,
    "spell_cluster": 0.0,
}

class BattleEngine:
 """Deterministic local sandbox; never connects to or controls the official game."""
 def apply(self,state,side,action):
  if state.winner or side not in state.players:return False
  p=state.players[side]
  if action.kind=="wait":return True
  if action.kind!="play" or action.card not in p.hand or action.card not in CARDS or action.lane not in ("left","right"):return False
  if action.placement not in PLACEMENT_PROGRESS:return False
  c=CARDS[action.card]
  if p.elixir<c.cost:return False
  p.elixir-=c.cost;p.hand.remove(action.card)
  if p.draw_pile:p.hand.append(p.draw_pile.pop(0))
  p.played+=1
  if c.role=="spell":
   targets=[u for u in state.units if u.side!=side and u.lane==action.lane]
   for u in targets:u.hp-=c.damage
   state.log.append(f"{side}: {c.name} hit {len(targets)} target(s) in {action.lane}")
  else:
   progress=PLACEMENT_PROGRESS[action.placement]
   state.units.append(Unit(c.name,side,action.lane,c.hp,c.hp,c.damage,c.speed,c.range,c.role,c.splash,c.air,progress,0))
   state.log.append(f"{side}: {c.name} deployed {action.placement} in {action.lane}")
  state.units=[u for u in state.units if u.hp>0]
  return True

 def tick(self,state,seconds=1):
  for _ in range(max(0,seconds)):
   if state.winner:return
   state.time_left=max(0,state.time_left-1)
   for p in state.players.values():p.elixir=min(10,p.elixir+(.2 if state.time_left<60 else .1))
   # Troops advance, fight opposing troops, then attack the enemy tower.
   for side in ("blue","red"):
    enemy="red" if side=="blue" else "blue"
    for lane in ("left","right"):
     own=[u for u in state.units if u.side==side and u.lane==lane]
     foes=[u for u in state.units if u.side==enemy and u.lane==lane]
     for u in own:
      u.cooldown=max(0,u.cooldown-1)
      if foes:
       target=min(foes,key=lambda x:abs(x.progress-u.progress))
       if u.cooldown<=0:
        target.hp-=u.damage*(2 if u.splash and len(foes)>1 else 1)
        u.cooldown=1
      else:
       if u.progress<1:u.progress=min(1,u.progress+u.speed*.08)
       else:
        tower=state.towers[(enemy,lane)]
        tower.hp=max(0,tower.hp-u.damage)
   # Crown towers defend against troops that have reached their lane.
   for side in ("blue","red"):
    enemy="red" if side=="blue" else "blue"
    for lane in ("left","right"):
     tower=state.towers[(side,lane)]
     tower.cooldown=max(0,tower.cooldown-1)
     threats=[u for u in state.units if u.side==enemy and u.lane==lane and u.progress>=0.65]
     if threats and tower.cooldown<=0:
      target=max(threats,key=lambda u:u.damage)
      target.hp-=tower.damage
      tower.cooldown=1
   state.units=[u for u in state.units if u.hp>0]
   blue=sum(t.hp for (s,_),t in state.towers.items() if s=="blue")
   red=sum(t.hp for (s,_),t in state.towers.items() if s=="red")
   if blue<=0 or red<=0:state.winner="red" if blue<=0 else "blue"
   elif state.time_left==0:state.winner="blue" if blue>red else "red" if red>blue else "draw"
