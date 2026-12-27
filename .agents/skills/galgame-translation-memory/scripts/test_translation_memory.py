"""Original branching dialogue. No game or network dependencies."""
import tempfile
import unittest
from pathlib import Path

import translation_memory as tm
from translation_memory import cs


class MemoryTests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name)

    def doc(self, name, lines, speaker="n", context=""):
        p=self.root/(name+".txt")
        native=[]
        for i,line in enumerate(lines):
            src,dst = (line,line) if isinstance(line,str) else line
            native.append(cs.StarRecord(f"k{i}",src,dst))
        cs.write_star_file(native,p)
        return cs.document(p,p.name,"kag",route=name,
                           annotate=lambda k,s: dict(speaker=speaker,context=context))

    def library(self,docs,terms=(),profiles=()):
        b,_=cs.reconcile(docs,"sample")
        tm.initialize(b,self.root/"library",terms,profiles)
        return b,tm.Library(self.root/"library",b)

    def test_single_changed_word(self):
        left=self.doc("north",["雨が降る","赤い橋","駅へ行く"])
        right=self.doc("south",["雨が降る","青い橋","駅へ行く"])
        b,lib=self.library([left,right])
        routes=tm.by_route(b)
        counts,delta=tm.compare(routes["north"],routes["south"])
        self.assertEqual((counts["equal"],counts["replace"]),(2,1))
        self.assertEqual(delta[0][2]["source"],"青い橋")
        plan=tm.plan(b,lib,self.root/"plan",branches=[["north","south"]])
        self.assertEqual(plan["assigned"],4)
        values=cs.read_return(self.root/"plan/work",[r for r in cs.records(b)
            if r["id"] not in ("0000004","0000006")])
        self.assertIn("青い橋",values.values())
        self.assertIn("赤い橋",values.values())

    def test_replay_preserves_destination_controls(self):
        a=self.doc("main",["[v id=1]雪が降る","傘はない","駅に戻る[p]\\"])
        b=self.doc("extra",["[v id=1]雪が降る","傘はない","駅に戻る[r]"])
        bundle,lib=self.library([a,b])
        plan=tm.plan(bundle,lib,self.root/"plan")
        self.assertEqual(plan["reused"],3)
        f=next((self.root/"plan/work").glob("*.txt"))
        txt=f.read_text(encoding="utf-8").replace("☆☆0000003☆☆ 駅に戻る","☆☆0000003☆☆ 回车站")
        f.write_text(txt,encoding="utf-8")
        tm.expand(bundle,lib,self.root/"plan/plan.json",f,self.root/"expanded")
        text=lambda name:(self.root/"expanded/native"/name).read_text(encoding="utf-8")
        self.assertIn("回车站[p]\\",text("main.txt"))
        self.assertIn("回车站[r]",text("extra.txt"))
        self.assertNotIn("回车站[p]",text("extra.txt"))

    def test_same_words_other_speaker(self):
        a=self.doc("a",["分かった"],speaker="father")
        b=self.doc("b",["分かった"],speaker="child")
        bundle,lib=self.library([a,b])
        plan=tm.plan(bundle,lib,self.root/"plan",branches=[["a","b"]])
        self.assertEqual(plan["assigned"],2)
        hint=lib.hint("0000001")
        self.assertFalse(hint["exact"])
        self.assertEqual(len(hint["other_context"]),1)
        self.assertEqual(tm.diff_export(bundle,"a","b",self.root/"diff")["context"],1)

    def test_short_answer_and_diverging_targets(self):
        a=self.doc("a",["はい",("同じ言葉","等一下")])
        b=self.doc("b",["はい",("同じ言葉","先等等")])
        bundle,lib=self.library([a,b])
        self.assertEqual(tm.plan(bundle,lib,self.root/"plan")["assigned"],4)
        plan=tm.plan(bundle,lib,self.root/"review",branches=[["a","b"]])
        self.assertEqual((plan["reused"],plan["conflicts"]),(1,2))

    def test_protected_memory_and_context(self):
        docs=[self.doc(name,["静かな道"],context="scene" if name!="c" else "other") for name in "abc"]
        b,lib=self.library(docs)
        targets={k:"静かな道" for k in lib.table}
        targets["0000001"]="安静的小路"
        tm.learn(b,lib,targets,self.root/"next","locked","editor",{"0000001"})
        next_lib=tm.Library(self.root/"next",b)
        p=tm.plan(b,next_lib,self.root/"review")
        self.assertEqual((p["protected"],p["assigned"]),(2,1))
        self.assertEqual(p["decisions"]["approved-exact"],1)
        self.assertEqual(next_lib.search("小路")["hits"][0]["state"],"locked")
        self.assertEqual(lib.memory["0000001"]["state"],"source")
        targets["0000001"]="别的句子"
        with self.assertRaisesRegex(cs.Error,"locked"):
            tm.learn(b,next_lib,targets,self.root/"bad","reviewed","other",{"0000001"})

    def test_terms_and_style(self):
        b,lib=self.library([self.doc("a",["切符"])],
            [dict(source="切符",target="车票|票",mode="require",forbidden="票据",speaker="n")],
            [dict(speaker="n",name="駅員",avoid="阁下")])
        self.assertEqual(len(lib.hint("0000001")["terms"]),1)
        rows=cs.records(b)
        self.assertEqual(list(tm.review_issues(rows,{"0000001":"车票"},lib)),[])
        problems=list(tm.review_issues(rows,{"0000001":"阁下的票据"},lib))
        self.assertEqual({x["level"] for x in problems},{"forbidden","style"})
        with self.assertRaisesRegex(cs.Error,"term violations"):
            tm.verify_and_write(b,lib,{"0000001":"纸条"},self.root/"bad")
        self.assertFalse((self.root/"bad").exists())

    def test_partial_edits_and_simultaneous_edits(self):
        b,lib=self.library([self.doc("a",["春","夏"]),self.doc("b",["春","冬"])])
        rows=cs.records(b)
        tm.diff_export(b,"a","b",self.root/"d")
        batch=cs.load_json(self.root/"d/assignment.json")
        self.assertEqual(batch["ids"],["0000004"])
        cs.write_clean(self.root/"all",rows)
        cs.write_clean(self.root/"part",rows[3:],{"0000004":"冬天"})
        tm.merge_part(b,lib,self.root/"all",batch,self.root/"part",self.root/"merged")
        dest=cs.read_return(self.root/"merged/full",rows)
        self.assertEqual(list(dest.values()),["春","夏","春","冬天"])
        dest["0000004"]="寒冬"
        cs.write_clean(self.root/"concurrent",rows,dest)
        with self.assertRaisesRegex(cs.Error,"simultaneous edit"):
            tm.merge_part(b,lib,self.root/"concurrent",batch,self.root/"part",self.root/"bad")

    def test_drift_or_changed_assignment(self):
        a=self.doc("a",["朝","夜"])
        b,lib=self.library([a])
        tm.plan(b,lib,self.root/"plan")
        p=self.root/"plan/plan.json"
        val=cs.load_json(p)
        val["owner"]["0000001"]="0000002"
        cs.save_json(self.root/"altered.json",val)
        with self.assertRaisesRegex(cs.Error,"untrusted plan"):
            tm.expand(b,lib,self.root/"altered.json",self.root/"plan/work",self.root/"bad")
        other,_=cs.reconcile([self.doc("x",["朝"])],"different")
        with self.assertRaisesRegex(cs.Error,"wrong memory"):
            tm.Library(self.root/"library",other)

    def test_approved_inline_requires_positions(self):
        b,lib=self.library([self.doc("a",["赤[r]空"])])
        translations={"0000001":"绯红天空"}
        with self.assertRaisesRegex(cs.Error,"anchors"):
            tm.learn(b,lib,translations,self.root/"refused","locked","ed",set(translations))
        tm.learn(b,lib,translations,self.root/"approved","locked","ed",set(translations),
                 {"0000001":["绯红","天空"]})
        approved=tm.Library(self.root/"approved",b)
        self.assertEqual(approved.memory["0000001"]["state"],"locked")

    def test_different_voices_do_not_share_a_context(self):
        b,lib=self.library([self.doc("a",['[playsev storage="one"]朝'],context="indoor"),
                            self.doc("b",['[playsev storage="two"]朝'],context="indoor")])
        self.assertEqual(tm.plan(b,lib,self.root/"plan")["assigned"],2)

    def test_migrate_approved_and_retire(self):
        b,lib=self.library([self.doc("a",["朝","昼","夜"])])
        t={"0000001":"早上","0000002":"中午","0000003":"晚上"}
        tm.learn(b,lib,t,self.root/"review","reviewed","editor",set(t))
        next_lib=tm.Library(self.root/"review",b)
        v2,_=cs.reconcile([self.doc("a",["霧","朝","夜"])],"sample",b)
        result=tm.migrate(b,v2,next_lib,self.root/"migrated")
        self.assertEqual((result["protected"],result["retired"]),(2,1))
        self.assertEqual(tm.Library(self.root/"migrated",v2).memory["0000003"]["target"],"晚上")
        self.assertIn("中午",(self.root/"migrated/retired.tsv").read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
