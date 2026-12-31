"""Synthetic eligibility, signal, risk, execution and paired-account checks."""
from dataclasses import replace
from pathlib import Path
import sys
import unittest

import numpy as np

sys.path.insert(0,str(Path(__file__).resolve().parent))
from m1_lab import DAY, engine
from m1_execution_data import frames
from m1_stability import (CODES, Context, features, options, parent, prepare,
                          reject, f)
from m1_stability_history import rank
from m1_stability_summary import stats
from test_m1_adds_rules import CASES, OPEN, clock, plan, step
from test_m1_lab_rules import MONDAY, synthetic


def account(code, *, atr=2., kind="original", strong=True, **opts):
    name,kw = options(code)
    cls = kw.pop("book_type")
    info = {OPEN+j*60:Context("trend",1.,kind,atr,1,0.,1.) for j in range(22)}
    return cls(name,info,CASES["L21"],f.pace.S06,set(),set(info) if strong else set(),
               lambda _:atr,**kw,**opts)


def entry(b,j=0,side=1,bid=100.,low=None):
    when = OPEN+60*j
    ctx = b.info[when]
    setup = replace(plan(bid,side,21 if ctx.kind=="pullback" else 1),atr=ctx.atr)
    b.step(when,bid,round(bid+.2,2),setup,bid,low=bid if low is None else low,high=bid)


class Signals(unittest.TestCase):
    def test_only_closed_prices_in_sma_and_directional_efficiency(self):
        m = np.zeros(40,dtype=[("time","i8"),("close","f8")])
        m["time"] = OPEN+np.arange(len(m))*60
        m["close"] = 100.+np.arange(len(m))
        m["close"][24] -= 4.
        context = f.Features("trend",1.1,"original",2.,1)
        result = features(m,25,context)
        self.assertAlmostEqual(result.distance,120.-(112.-4./25))
        self.assertAlmostEqual(result.efficiency,11./17)
        m["close"][25:] += 500.
        self.assertEqual(features(m,25,context),result)
        m["close"][:] = 100.
        self.assertEqual(features(m,25,context).efficiency,0.)
        m["time"][0] -= 60
        with self.assertRaises(ValueError):
            features(m,25,context)

    def test_current_and_later_prices_cannot_change_prepared_inputs(self):
        raw = synthetic()
        def inputs(rows):
            return prepare(engine(frames(rows,MONDAY),MONDAY+2*DAY))
        m,data = inputs(raw)
        self.assertTrue(data["U01"][1])
        for i in (min(data["U01"][1]),max(data["U01"][1])):
            cut = int(m["time"][i])
            k = raw["time"].searchsorted(cut)
            other = raw.copy()
            for key in ("open","high","low","close"):
                other[key][k:] += 90.
            for altered in (other,other[:k+1]):
                _,changed = inputs(altered)
                for code,(args,plans,ctx) in data.items():
                    new,group,info = changed[code]
                    self.assertEqual({j:p for j,p in plans.items() if j<=i},
                                     {j:p for j,p in group.items() if j<=i})
                    self.assertEqual({t:v for t,v in ctx.items() if t<=cut},
                                     {t:v for t,v in info.items() if t<=cut})
                    for pos in (2,3):
                        self.assertEqual({t for t in args[pos] if t<=cut},{t for t in new[pos] if t<=cut})

    def test_symmetric_thresholds_and_signal_scope(self):
        for s in (1,-1):
            ctx = Context("trend",1.,"original",2.35,s,2.5*2.35*s,.20*s)
            bracket = (100.,100.-s*3.76,100.+s*10)
            def check(n,x=ctx,period=1,spread=.2):
                return reject(n,x,s,period,False,0,0,spread,bracket)
            for n in (5,8,9,10):
                self.assertIsNone(check(n))
            self.assertEqual(check(5,spread=.21),"cost_atr")
            self.assertEqual(check(10,spread=.21),"cost_stop")
            self.assertEqual(check(8,replace(ctx,distance=6.*s)),"extended")
            self.assertEqual(check(9,replace(ctx,efficiency=.19*s)),"direction")
            self.assertIsNone(check(9,replace(ctx,efficiency=-s),21))

    def test_net_reward_includes_both_fill_costs_and_fee(self):
        ctx = Context("trend",1.,"original",2.,1,0.,1.)
        for side in (1,-1):
            for n,ratio in ((3,1.5),(4,2.),(11,1.5)):
                def check(change,streak):
                    bracket = (100.,100.-side*1.73,100.+side*(ratio*2.+.27+change))
                    return reject(n,ctx,side,1,True,streak,0,.2,bracket)
                self.assertIsNone(check(0.,1))
                self.assertEqual(check(-.01,1),"reward")
                self.assertEqual(check(-.01,0),None if n==11 else "reward")


class EntryRules(unittest.TestCase):
    def test_parent_inheritance_and_pullbacks(self):
        for prefix,policy,rule in (("J","E3","A"),("K","E0","B")):
            for suffix,strong,wanted in (("01",True,0),("02",False,0),("02",True,1)):
                b = account(prefix+suffix,kind="pullback",strong=strong)
                self.assertEqual((b.policy,b.rule,b.limit),(policy,rule,6))
                entry(b)
                self.assertEqual(len(b.active),wanted)
                self.assertEqual(b.skips["pullback"],1-wanted)
            b = account(prefix+"01",strong=False)
            entry(b)
            self.assertTrue(b.active)

    def test_first_complete_five_minute_interval_after_loss(self):
        for minute in (0,1,4,5,9):
            b = account("K06")
            entry(b,minute,low=96.)
            self.assertFalse(b.active)
            self.assertEqual(b.previous_loss,OPEN+60*minute)
            allowed = 10 if minute<5 else 15
            entry(b,allowed-1)
            self.assertFalse(b.active)
            self.assertEqual(b.skips["m5_pause"],1)
            entry(b,allowed)
            self.assertEqual(b.active[0].opened,OPEN+60*allowed)
            self.assertEqual(b.active[0].tier,.75)

    def test_two_session_losses_allow_only_strong_signals(self):
        b = account("J07",strong=False)
        b.step(OPEN,100.,100.2,None,100.,low=100.,high=100.)
        b.losses = 2
        entry(b,1)
        self.assertEqual(b.skips["daily_losses"],1)
        b.strong.add(OPEN+120)
        entry(b,2)
        self.assertEqual(len(b.active),1)

    def test_half_size_after_notional_cap_on_each_side(self):
        for family in ("J","K"):
            for side in (1,-1):
                for atr in (2.,2.35):
                    code = family+"12"
                    original,half = [account(name,atr=atr) for name in (parent(code),code)]
                    for b in (original,half):
                        entry(b,side=side,bid=3999.8)
                        self.assertLessEqual(b.active[0].gross,6.)
                    self.assertEqual(original.active[0].lots,1.5)
                    self.assertEqual(half.active[0].lots,.75 if atr<2.35 else 1.5)

    def test_reconsider_on_refresh_then_freeze_half_size_through_arrival(self):
        for code in ("J12","K12"):
            for side in (1,-1):
                # Initial spread .20, refreshed .24, restored .20 by arrival.
                tape = clock((0,3999.8),(150,3999.8,4000.04),(400,3999.8))
                b = account(code,atr=2.4,pre=150,wire=250,clock=tape)
                step(b,signal=replace(plan(3999.8,side),atr=2.4))
                first,second = b.requests
                self.assertEqual((first["status"],second["status"]),("quote_changed","filled"))
                self.assertEqual(first["lots"],1.5)
                self.assertEqual(second["lots"],.74)
                self.assertEqual((second["decision_ms"],second["arrival_ms"]),(150,400))
                self.assertEqual((b.active[0].lots,b.active[0].entry_ms),(.74,400))


class Selection(unittest.TestCase):
    @staticmethod
    def development():
        return [dict(code=c,phase=p,cost=cost,block=block,trades=30,net=100.,dd_pct=8.)
                for c in CODES for p in ("older","early") for cost in ("base","stress")
                for block in ("whole","first","second")]

    def test_two_weakest_halves_and_eligibility_within_each_family(self):
        rows = self.development()
        for t in rows:
            code = t["code"]
            if code=="J01":
                t["net"] = 120.
            if code=="J02":
                t["net"] = 1000. if t["phase"]=="early" or t["cost"]=="base" else 101.
            if code in ("J03","J04","J05"):
                t["net"] = 1200.
                if t["block"]=="whole" and t["cost"]=="base":
                    t.update({"J03":{"trades":29},"J04":{"dd_pct":15.},"J05":{"net":0.}}[code])
            if code=="K02":
                t["net"] = -5. if t["block"]=="whole" and t["cost"]=="stress" else 110.
        result = {t["code"]:t for t in rank(rows)}
        self.assertEqual({k for k,t in result.items() if t["selected"]},{"J01","K02"})
        self.assertTrue(result["K02"]["eligible"])
        self.assertEqual(result["J02"]["score"],.1)
        self.assertEqual(result["J02"]["typical"],90.)
        self.assertTrue(all(not result[k]["eligible"] for k in ("J03","J04","J05","K01")))
        self.assertFalse(result["K01"]["changed"])
        with self.assertRaises(ValueError):
            rank(rows[:-1])

    def test_fallback_rejects_identical_candidates(self):
        rows = self.development()
        for t in rows:
            if t["code"] in ("J01","K10"):
                t["trades"] = 29
                t["net"] -= 10.
        chosen = [r for r in rank(rows) if r["selected"]]
        self.assertEqual([r["code"] for r in chosen],["J01","K10"])
        self.assertFalse(any(r["eligible"] for r in chosen))

    def test_match_by_key_and_require_both_strict_improvements(self):
        ref = {i:dict(net=i-7,dd_pct=8.,trades=5,first_hit_day=0) for i in range(15)}
        sample = {k:dict(ref[k]) for k in reversed(ref)}
        sample[0].update(net=-6,dd_pct=7.)
        sample[1].update(net=-5)
        sample[2].update(dd_pct=6.)
        sample[3].update(net=3000.,first_hit_day=5)
        out = stats("omit","J12",sample,ref)
        self.assertEqual((out["ahead"],out["lower_dd"],out["joint"]),(3,2,1))
        self.assertEqual((out["profitable"],out["flat"],out["touched"],out["finished"]),(8,1,1,1))
        sample[20] = sample.pop(14)
        with self.assertRaises(ValueError):
            stats("omit","J12",sample,ref)


if __name__=="__main__":
    unittest.main()
