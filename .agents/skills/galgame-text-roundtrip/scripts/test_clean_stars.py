"""Self-authored fixtures for lossless handoff, parser correction and damaged returns."""
import json
import tempfile
import unittest
from pathlib import Path

import clean_stars as cs


def pair(key, raw, target=None):
    value = target if target is not None else raw
    return f"★★{key}★★ {raw}\r\n☆☆{key}☆☆ {value}\r\n\r\n"


class CleanStarsTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)

    def document(self, lines, name="scene.txt", **kwargs):
        path = self.root / name
        path.write_bytes(("# local only\r\n"+lines).encode())
        return cs.document(path, name, "kag", **kwargs)

    def example(self):
        doc = self.document(pair("a","[voice id='a]b']「朝だ」[p]\\","[voice id='a]b']「早啊」[p]\\")+
                            pair("b","　石[[一[r]","　石[[壹[r]"))
        second = self.document(pair("a","空[p]"),"other.txt")
        path = self.root/"export"
        cs.export([doc,second],"demo",path,group_size=1)
        b = cs.load_bundle(path)
        return path,b,cs.records(b)

    def test_ids_and_renamed_split_merge(self):
        path, b, rows = self.example()
        self.assertEqual([r["id"] for r in rows],["0000001","0000002","0000003"])
        self.assertEqual(rows[0]["source"],"「朝だ」")
        self.assertEqual(rows[1]["source"],"　石[一")
        self.assertEqual(cs.read_return(path/"source",rows),{r["id"]:r["source"] for r in rows})
        merged = self.root/"remixed.TXT"
        merged.write_text("\n".join(f.read_text(encoding="utf-8") for f in
                                    reversed(sorted((path/"working").glob("*.txt")))), encoding="utf-8-sig")
        data = cs.read_return(merged,rows)
        result = cs.rebuild(b,data,self.root/"out")
        self.assertTrue(all(entry["identical"] for entry in result))
        self.assertEqual((self.root/"scene.txt").read_bytes(),(self.root/"out/scene.txt").read_bytes())

    def test_damage_across_files(self):
        path,b,rows = self.example()
        folder = path/"working"
        first = sorted(folder.glob("*.txt"))[0]
        text = first.read_text(encoding="utf-8")
        extra = folder/"copy.txt"
        extra.write_bytes(first.read_bytes())
        with self.assertRaisesRegex(cs.Error,"duplicate"):
            cs.read_return(folder,rows)
        extra.unlink()
        first.unlink()
        with self.assertRaisesRegex(cs.Error,"missing IDs"):
            cs.read_return(folder,rows)
        for changed in (text.replace("朝だ","昼だ"),text.replace("☆☆0000001","☆☆0000004"),
                        text.replace("0000001","0009999"),text.replace("「早啊」",""),
                        text.replace("「早啊」","[jump x]"),text.replace("「早啊」","@eval"),
                        text.replace("「早啊」","𠮷\\a"),text.splitlines()[0],
                        text.replace("☆☆","\n☆☆",1),"# ignore\n"+text):
            first.write_text(changed,encoding="utf-8")
            with self.assertRaises(cs.Error,msg=changed):
                cs.read_return(folder,rows)

    def test_legacy_key_drift_and_invalid_source(self):
        src = self.root/"base.txt"
        src.write_bytes(pair("x","元").encode())
        with self.assertRaisesRegex(cs.Error,"source drift"):
            self.document(pair("x","新"),baseline=src)
        for line in ("[open text='a]","[foo [nested]]","x\\cmd"):
            with self.assertRaises(cs.Error):
                self.document(pair("x",line))
        with self.assertRaisesRegex(cs.Error,"control drift"):
            self.document(pair("x","[wait]朝","[jump]早"))

    def test_inline_pins_or_fail(self):
        doc = self.document(pair("a",'今日[ruby text="ひ"]日[p]','今天[ruby text="ひ"]日[p]'))
        b,_ = cs.reconcile([doc],"demo")
        k="0000001"
        target={k:"明天一日"}
        for invalid in (None,{k:["明天","日"]},{k:["","明天一日"]},{"0000009":["明天","一日"]}):
            with self.assertRaises(cs.Error):
                cs.rebuild(b,target,self.root/"bad",invalid)
            self.assertFalse((self.root/"bad").exists())
        cs.rebuild(b,target,self.root/"ok",{k:["明天一","日"]})
        self.assertIn('明天一[ruby text="ひ"]日[p]',(self.root/"ok/scene.txt").read_text(encoding="utf-8"))

    def test_protect_snapshot_and_destination(self):
        path,b,rows=self.example()
        with self.assertRaisesRegex(cs.Error,"already exists"):
            cs.rebuild(b,cs.read_return(path/"working",rows),path)
        with (path/"registry.json").open("ab") as f:
            f.write(b" ")
        with self.assertRaisesRegex(cs.Error,"registry changed"):
            cs.load_bundle(path)
        for bad in ("../file","/file","a/../b","con","C:relative","a\\b","a/./b"):
            with self.assertRaises(cs.Error):
                cs.safe_name(bad)

    def test_inserted_removed_and_new_controls(self):
        old,_=cs.reconcile([self.document(pair("1","朝[p]")+pair("2","昼[p]")+pair("3","夜[p]"))],"scene")
        values={"0000001":"早上","0000002":"中午","0000003":"晚上"}
        doc=self.document(pair("1","序")+pair("2","朝[r]")+pair("3","夜[p]"))
        new,report=cs.reconcile([doc],"scene",old,values)
        self.assertEqual([(r["id"],r["seed"]) for r in cs.records(new)],
                         [("0000004","序"),("0000001","早上"),("0000003","晚上")])
        self.assertEqual(report["retired"][0]["target"],"中午")
        self.assertEqual(cs.restore_line(cs.records(new)[1],"早上"),"早上[r]")
        doc=self.document(pair("3","夜[p]")+pair("4","追加"))
        newer,_=cs.reconcile([doc],"scene",new)
        self.assertEqual(cs.records(newer)[1]["id"],"0000005")
        with self.assertRaises(cs.Error):
            cs.reconcile([doc],"other",new)

    def test_repeated_ambiguous_recovery_is_reviewed(self):
        old,_=cs.reconcile([self.document(pair("a","はい","是")+pair("b","はい","好"))],"demo")
        doc=self.document(pair("x","はい"))
        new,delta=cs.reconcile([doc],"demo",old)
        self.assertEqual(delta["review"][0]["candidates"],["0000001","0000002"])
        self.assertEqual(cs.records(new)[0]["seed"],"はい")
        doc=self.document(pair("x","はい"))
        b,_=cs.reconcile([doc],"demo",old,links=[dict(file="scene.txt",key="x",**{"from":"0000002"})])
        self.assertEqual(cs.records(b)[0]["seed"],"好")

    def test_changed_speaker_cannot_reuse(self):
        a,_=cs.reconcile([self.document(pair("1","[call target=*name_a]声","[call target=*name_a]声音"))],"demo")
        b,_=cs.reconcile([self.document(pair("1","[call target=*name_b]声"))],"demo",a)
        self.assertEqual(cs.records(b)[0]["id"],"0000002")

    def test_stable_ids_over_sixty_records(self):
        a,_=cs.reconcile([self.document("".join(pair(str(i), str(i)) for i in range(60))),
                          self.document(pair("a","新旅程"),"second.txt")],"demo")
        self.assertEqual(cs.records(a)[60]["id"],"0000061")

    def test_conflicting_edit_not_published(self):
        a,_=cs.reconcile([self.document(pair("1","青","蓝"))],"demo")
        b,report=cs.reconcile([self.document(pair("1","青","青色"))],"demo",a,{"0000001":"蓝色"})
        self.assertEqual(len(report["conflicts"]),1)
        with self.assertRaisesRegex(cs.Error,"conflict"):
            cs.rebuild(b,{"0000001":"蓝色"},self.root/"out")


if __name__ == "__main__":
    unittest.main()
