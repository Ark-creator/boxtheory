"""Closed-bar, sizing, dispatch and candidate selection checks on synthetic data."""
from dataclasses import replace
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
from m1_frontier import CODES, Features, FrontierBook, prepare, pace
from m1_frontier_history import impacts, rank
from test_m1_adds_rules import OPEN, clock, plan, step
from test_m1_climate_signals import fixture


def cases():
    study, _, _, _ = fixture("pullback", 1)
    _, data = prepare(study)
    return {code:args[0] for code,(args,_,_) in data.items()}


CASES = cases()


def book(code, *, strong=True, hot=False, kind="original", atr=2., m30=1, **opts):
    info = {OPEN+60*j:Features("trend",1.,kind,atr,m30) for j in range(14)}
    return FrontierBook(code,info,CASES[code],pace.S06,set(info) if hot else set(),
                        set(info) if strong else set(),lambda _:atr,**opts)


def bar(b, offset=0, bid=100., side=1, distance=None):
    context = b.info[OPEN+60*offset]
    p = replace(plan(bid,side,21 if context.kind=="pullback" else 1),atr=context.atr)
    ask = round(bid+.20,2)
    if distance is not None:
        p = replace(p,stop=(ask if side==1 else bid)-side*distance)
    b.step(OPEN+60*offset,bid,ask,p,bid,low=bid,high=bid)


class FrontierOrders(unittest.TestCase):
    def test_freeze_order_at_dispatch_not_at_fill(self):
        # 1.50 lots exactly at the cap. Sizing again at arrival would reduce it to 1.49.
        for code in ("U01","T01"):
            for side in (1,-1):
                with self.subTest(code=code,side=side):
                    tape = clock((0,3999.8),(151,4000.),(400,4000.6),(401,4001.))
                    b = book(code,pre=150,wire=250,clock=tape)
                    step(b,signal=plan(3999.8,side))
                    p, = b.active
                    q, = b.requests
                    self.assertEqual((q["status"],q["arrival_ms"],p.entry_ms),("filled",400,400))
                    self.assertEqual((p.lots,q["lots"]),(1.50,1.50))
                    self.assertEqual((p.stop,p.target),(q["stop"],q["target"]))
                    self.assertAlmostEqual(p.gross,6.)
                    self.assertAlmostEqual(p.entry,q["quote"]+.80+side*.10)
                    self.assertLess(p.tier,p.original_tier)
                    self.assertAlmostEqual(p.tier,q["planned_pct"])

    def test_refresh_recalculates_once_and_preserves_parent_tolerance(self):
        for side in (1,-1):
            for code,move,filled in (("T01",.04,True),("T01",.07,False),("U01",.07,True)):
                tape = clock((0,3999.8),(150,3999.8+move),(400,3999.7))
                b = book(code,pre=150,wire=250,clock=tape)
                step(b,signal=plan(3999.8,side))
                self.assertEqual((b.requests[0]["status"],b.requests[0]["lots"]),("quote_changed",1.5))
                self.assertEqual(len(b.requests),1+int(filled))
                self.assertEqual(len(b.active),int(filled))
                if filled:
                    self.assertTrue(b.requests[1]["refresh"])
                    self.assertEqual(b.active[0].lots,1.49)
                else:
                    self.assertEqual(b.trace[0]["gate"],"outside_tolerance")

    def test_gross_cap_reserves_all_prior_lots(self):
        for code,limit,start in (("U01",6,1500.),("T02",10,2300.),("U13",10,2300.),
                                 ("T14",6,1500.)):
            for side in (1,-1):
                b = book(code,strong=False)
                bar(b,0,start,side)
                bid = start+side*2
                bar(b,1,bid,side)
                first,added = b.active
                self.assertLess(added.tier,first.tier)
                self.assertTrue(added.added)
                lots = first.lots+added.lots
                self.assertAlmostEqual(added.gross,lots*(bid+.2)/added.basis)
                self.assertLessEqual(added.gross,limit)
                self.assertGreater((lots+.01)*(bid+.2)/added.basis,limit)

    def test_optional_cap_never_increases_risk(self):
        for code in ("B02","U04","T04"):
            b = book(code,kind="pullback",atr=1.59,gross_limit=6.)
            bar(b,bid=3999.8)
            p, = b.active
            self.assertLessEqual(p.gross,6.)
            self.assertLessEqual(p.tier,2. if code=="B02" else 1.)
        for code,limit in (("U04",0),("T01",6)):
            with self.assertRaises(ValueError):
                book(code,gross_limit=limit)

    def test_low_atr_only_on_pullbacks_and_below_threshold(self):
        for code in ("U04","T04","U14"):
            for kind,atr,scale in (("pullback",1.59,.5),("pullback",1.60,1.),
                                   ("original",1.59,1.)):
                for losses,base in ((0,2.),(1,.75),(2,.5)):
                    b = book(code,kind=kind,atr=atr)
                    b.streak = losses
                    bar(b)
                    p, = b.active
                    self.assertEqual((p.original_tier,p.tier),(base,base*scale))
        b = book("U04",kind="pullback",atr=1.59,strong=False)
        bar(b)
        b.info[OPEN+60] = replace(b.info[OPEN+60],kind="original")
        bar(b,1,102.)
        self.assertEqual([p.tier for p in b.active],[.5,1.])

    def test_drawdown_ladder_and_cost_threshold(self):
        for code in ("U03","T13"):
            for balance,tier in ((970.01,2.),(970.,1.5),(940.01,1.5),(940.,1.)):
                b = book(code)
                b.balance = balance
                bar(b)
                self.assertEqual(b.active[0].tier,tier)
        for side in (1,-1):
            for distance,tier in ((1.87,1.),(1.88,2.)):
                b = book("T12")
                bar(b,side=side,distance=distance)
                self.assertEqual(b.active[0].tier,tier)

    def test_m30_confirmation_and_opposition_are_distinct(self):
        for side in (1,-1):
            st,i,x,_ = fixture("pullback",side)
            for direction in (0,1,-1):
                st.model.body[30][x] = direction
                _,data = prepare(st)
                for parent,child in (("B02","U10"),("B18","T10")):
                    self.assertEqual(data[parent][1][i].period,21)
                    self.assertEqual(i in data[child][1],direction==side)
                    for j,p in data[parent][1].items():
                        if p.period!=21:
                            self.assertEqual(data[child][1][j],p)
                b = book("U06",strong=False,m30=direction)
                bar(b,side=side)
                self.assertEqual(b.active[0].tier,.5 if direction==-side else 1.)

    def test_reward_cap_honors_hot_override(self):
        for code in ("U08","T09","U13","T14"):
            for strong in (False,True):
                for hot in (False,True):
                    b = book(code,strong=strong,hot=hot)
                    bar(b)
                    p, = b.active
                    cap = 3 if hot else 5 if strong or code in ("T09","U13") else 4
                    self.assertAlmostEqual(p.target-100.20,cap*(100.20-p.stop))

    def test_loss_pauses_and_open_ticket_cap(self):
        b = book("T05")
        b.step(OPEN,100.,100.2,None,100.,low=100.,high=100.)
        b.losses = 2
        bar(b,1)
        self.assertEqual(b.skips["two_losses"],1)
        b = book("U07")
        b.previous_loss = OPEN
        bar(b,9)
        bar(b,10)
        self.assertEqual(b.skips["cooldown"],1)
        self.assertEqual(b.active[0].opened,OPEN+600)
        b = book("T11",strong=False)
        for j in range(3):
            bar(b,j,100.+j*2)
        self.assertEqual((len(b.active),b.skips["ticket_cap"]),(2,1))


class FrontierSelection(unittest.TestCase):
    @staticmethod
    def rows():
        return [dict(code=c,phase=phase,cost=cost,net=100.,dd_pct=8.,trades=40)
                for c in CODES for phase in ("older","early") for cost in (1,2)]

    def test_minimum_parent_improvement_and_each_eligibility_gate(self):
        rows = self.rows()
        for r in rows:
            code = r["code"]
            if code=="B18" or code.startswith("T"):
                r["net"] = 60.
            if code=="T04":
                r.update(net=70.,dd_pct=6.)
            if code=="U04":
                r["net"] = 120. if r["phase"]=="older" and r["cost"]==2 else 500.
            if code in ("U01","U02","U03"):
                r["net"] = 900.
                if r["phase"]=="early" and r["cost"]==2:
                    r.update({"U01":{"net":0.},"U02":{"dd_pct":20.},"U03":{"trades":39}}[code])
        result = {r["code"]:r for r in rank(rows)}
        self.assertEqual([k for k,v in result.items() if v["selected"]],["T04"])
        self.assertEqual(result["T04"]["score"],3.)
        self.assertEqual(result["U04"]["score"],2.)
        self.assertTrue(all(not result[c]["eligible"] for c in ("U01","U02","U03")))
        with self.assertRaises(ValueError):
            rank(rows[:-1])

    def test_tie_prefers_single_rule_and_fallback_is_marked(self):
        rows = self.rows()
        for r in rows:
            r["trades"] = 39
            if r["code"] in ("T13","U04"):
                r["net"] += 100.
        chosen, = [r for r in rank(rows) if r["selected"]]
        self.assertEqual((chosen["code"],chosen["eligible"]),("U04",False))

    def test_joint_improvement_requires_both_measures(self):
        rows = [dict(code=c,phase=phase,net=110. if c in ("U01","T02") else 100.,
                     dd_pct=7. if c in ("U01","U03") else 8.)
                for c in CODES for phase in ("older","early","late","base","wide","stress")]
        result = impacts(rows)
        self.assertEqual(len(result),6*28)
        self.assertEqual([r["code"] for r in result if r["joint"]],["U01"]*6)


if __name__=="__main__":
    unittest.main()
