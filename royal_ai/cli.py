from .match import simulate
def main():
 s=simulate();print("ROYAL AI — LOCAL SANDBOX");print("Result:",s.winner or "unfinished","| time:",s.time_left)
 for side in ("blue","red"):print(side,"elixir",round(s.players[side].elixir,1),"plays",s.players[side].played,"towers",{l:round(s.towers[(side,l)].hp) for l in ("left","right")})
 print("\n".join(s.log[-30:]))
if __name__=="__main__":main()
