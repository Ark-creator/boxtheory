"""Purely synthetic archives and temporary files. No terminal or account access."""
from datetime import datetime, timezone
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import numpy as np

sys.path.insert(0,str(Path(__file__).resolve().parent))
import m1_j18guard_forward as f
from m1_history_extension import DTYPE, aggregate

capture = f.forward.observer
NOW = datetime(2027,4,1,tzinfo=timezone.utc)
LOCK = dict(frozen_utc="2026-12-27T10:00:00+00:00", first_broker_date="2026-12-28",
            lock_sha256="synthetic-test",
            settings=dict(codes=["J18-P35","J12D1-P35","G15D4-P35","K03-P35"]))


def fixture(folder, start="2026-12-28", count=1):
    """Write a flat quote tape in the version 1 archive format without a collector."""
    folder.mkdir()
    day = f.label(start)
    dates = np.arange(day-capture.WARMUP,day+(2*count+7)*f.DAY,f.DAY)
    dates = dates[(dates//f.DAY+3)%7<5]
    sessions = dates[dates>=day][:count+1]
    dates = dates[dates<sessions[-1]]
    times = (dates[:,None]+np.arange(60,1438)*60).ravel()
    minutes = np.zeros(len(times),dtype=DTYPE)
    minutes["time"],minutes["tick_volume"],minutes["spread"] = times,1,20
    for name in ("open","high","low","close"):
        minutes[name] = 3123.
    bars = {tf:aggregate(minutes,k) for tf,k in capture.PERIOD.items()}
    np.save(folder/"daily.npy",bars["D1"],allow_pickle=False)
    np.save(folder/"warmup.npy",minutes[times<day],allow_pickle=False)
    labels = list(map(capture.date_label,sessions))
    for t,d in zip(sessions[:-1],labels[:-1]):
        rows = {k:a[(a["time"]>=t)&(a["time"]<t+f.DAY)] for k,a in bars.items()}
        tick = np.empty(len(rows["M1"]),dtype=capture.TICK_TYPE)
        tick["time_msc"],tick["bid"],tick["ask"] = rows["M1"]["time"]*1000,3123.,3123.20
        np.savez(folder/(d+".npz"),ticks=tick,**rows)
    hashes = {p.name:capture.digest(p) for p in folder.iterdir()}
    manifest = dict(version=1,demo=True,symbol=capture.SPEC,captured_utc="2027-03-31T20:00:00+00:00",
                    clock="Broker calendar labels, no UTC shift",latest_d1=labels[-1],
                    days=labels[:-1],sha256=hashes)
    (folder/"manifest.json").write_text(json.dumps(manifest),encoding="utf8")
    return manifest


class ForwardTests(unittest.TestCase):
    def setUp(self):
        work = TemporaryDirectory()
        self.addCleanup(work.cleanup)
        self.root = Path(work.name)

    def test_pending_skips_only_old_or_unfinished_archives(self):
        fixture(self.root/"old","2026-12-24")
        (self.root/"unfinished").mkdir()
        with patch.object(capture,"OUTPUT",self.root):
            result = f.checkpoint(LOCK,replay=True)
        self.assertEqual(result["status"],"pending")
        self.assertNotIn("results",result)
        with self.assertRaisesRegex(ValueError,"pre-freeze"):
            f.load_saved(LOCK,[self.root/"old"],NOW)

    def test_invalid_or_ambiguous_source(self):
        folder = self.root/"one"
        meta = fixture(folder)
        for changes in [dict(demo=False),dict(captured_utc=LOCK["frozen_utc"]),
                        dict(captured_utc="2028-04-01T00:00:00+00:00"),
                        dict(clock="local"),dict(latest_d1=meta["days"][0])]:
            with self.subTest(changes=changes),self.assertRaises(ValueError):
                (folder/"manifest.json").write_text(json.dumps(meta|changes),encoding="utf8")
                f.load_saved(LOCK,[folder],NOW)
        (folder/"manifest.json").write_text(json.dumps(meta),encoding="utf8")
        with self.assertRaisesRegex(ValueError,"overlapping"):
            f.load_saved(LOCK,[folder,folder],NOW)
        with (folder/"warmup.npy").open("ab") as stream:
            stream.write(b"changed")
        with self.assertRaisesRegex(ValueError,"Checksum mismatch"):
            f.load_saved(LOCK,[folder],NOW)

    def test_locked_inputs_and_no_replacement(self):
        with patch.object(f,"LOCK",self.root/"lock.json"),patch.object(f,"configuration",return_value={"x":1}):
            record = f.freeze_or_verify(True)
            self.assertEqual(record,f.freeze_or_verify())
            with self.assertRaises(FileExistsError):
                f.freeze_or_verify(True)
            with patch.object(f,"configuration",return_value={"x":2}),self.assertRaisesRegex(ValueError,"changed"):
                f.freeze_or_verify()
            record["first_broker_date"] = "2026-12-24"
            f.LOCK.write_text(json.dumps(record),encoding="utf8")
            with self.assertRaisesRegex(ValueError,"checksum"):
                f.freeze_or_verify()

    def test_checkpoint_preserves_the_original_start_and_rejects_changed_prefix(self):
        fake = (None,None,[{"date":str(i)} for i in range(53)],None,None)
        with patch.object(f,"load_saved",return_value=(fake,["fixture"])):
            with patch.object(f,"simulate",return_value=([],{})) as run:
                result = f.checkpoint(LOCK,replay=True)
                self.assertEqual([call.args[2] for call in run.call_args_list],[21,42])
                self.assertEqual(list(result["results"]),["21","42"])
            with patch.object(f,"simulate",side_effect=[([],{}),([],{"changed":True})]):
                with self.assertRaisesRegex(ValueError,"Later data changed"):
                    f.checkpoint(LOCK,replay=True)

    def test_continuous_21_and_42_sessions_preserve_early_quotes_and_flat_days(self):
        folder = self.root/"test"
        fixture(folder,count=42)
        bundle,hashes = f.load_saved(LOCK,[folder],NOW)
        self.assertEqual(len(hashes),1)
        times = bundle[0]["M1"]["time"]
        self.assertEqual(f.delays(times[:32],5),dict(list(f.delays(times,5).items())[:32]))
        rows,short = f.simulate(bundle,LOCK["settings"]["codes"],21,draws=1)
        final,longer = f.simulate(bundle,LOCK["settings"]["codes"],42,draws=1)
        self.assertEqual(short,longer)
        self.assertEqual((len(rows),len(final)),(8,8))
        self.assertTrue(all(x["main"]["net"]==0 and x["main"]["trades"]==0 and
                            x["variable"]["inactive"]==1 for x in rows+final))
        self.assertTrue(all(x["main"]["second_net"] is None for x in rows))
        self.assertTrue(all(x["main"]["second_net"]==0 for x in final))
        self.assertNotIn("MetaTrader5",sys.modules)


if __name__=="__main__":
    unittest.main()
