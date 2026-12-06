from .cards import CARDS
from .models import Action,Unit
class BattleEngine:
 """Deterministic local sandbox; never connects to or controls the official game."""
 def apply(self,state,side,action):
  if state.winner or side not in state.players:return False
  p=state.players[side]
  if action.kind=="wait":return True
  if action.kind!="play" or action.card not in p.hand or action.card not in CARDS or action.lane not in ("left","right"):return False
  c=CARDS[action.card]
  if p.elixir<c.cost:return False
  p.elixir-=c.cost;p.hand.remove(action.card)
  if p.draw_pile:p.hand.append(p.draw_pile.pop(0))
  p.played+=1
  if c.role=="spell":
   for u in state.units:
    if u.side!=side and u.lane==action.lane:u.hp-=c.damage
   state.log.append(f"{side}: {c.name} cast in {action.lane}")
  else:
   state.units.append(Unit(c.name,side,action.lane,c.hp,c.hp,c.damage,c.speed,c.range,c.role,c.splash,c.air));state.log.append(f"{side}: {c.name} deployed in {action.lane}")
  state.units=[u for u in state.units if u.hp>0];return True
 def tick(self,state,seconds=1):
  for _ in range(max(0,seconds)):
   if state.winner:return
   state.time_left=max(0,state.time_left-1)
   for p in state.players.values():p.elixir=min(10,p.elixir+(.2 if state.time_left<60 else .1))
   for side in ("blue","red"):
    for lane in ("left","right"):
     own=[u for u in state.units if u.side==side and u.lane==lane];foes=[u for u in state.units if u.side!=side and u.lane==lane]
     for u in own:
      if foes:
       target=min(foes,key=lambda x:abs(x.progress-u.progress));target.hp-=u.damage
      else:
       tower=state.towers[("red" if side=="blue" else "blue",lane)]
       if u.progress>=1:tower.hp-=u.damage
       else:u.progress+=u.speed*.08
   state.units=[u for u in state.units if u.hp>0]
   blue=sum(t.hp for (s,_),t in state.towers.items() if s=="blue");red=sum(t.hp for (s,_),t in state.towers.items() if s=="red")
   if blue<=0 or red<=0:state.winner="red" if blue<=0 else "blue"
   elif state.time_left==0:state.winner="blue" if blue>red else "red" if red>blue else "draw"
