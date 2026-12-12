import pathlib,tempfile,sys,unittest
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[1]))
from repro.umls_subset import prepare_subset
ROOT=pathlib.Path(__file__).resolve().parents[1]
class SubsetTests(unittest.TestCase):
    def setUp(self):
        (ROOT/"runs/test_tmp").mkdir(parents=True,exist_ok=True)
        self.tmp=tempfile.TemporaryDirectory(dir=ROOT/"runs/test_tmp");self.p=pathlib.Path(self.tmp.name)
        def con(cui,name,suppress="N",source="TEST"):
            r=[""]*18;r[0]=cui;r[1]="ENG";r[6]="Y";r[7]="A_TEST";r[11]=source;r[13]="TEST";r[14]=name;r[16]=suppress;return r
        self.write("MRCONSO.RRF",[con("C0000001","TEST_CONCEPT_A"),con("C0000002","TEST_CONCEPT_B"),con("C0000003","SUPPRESSED","Y")])
        self.write("MRDEF.RRF",[["C0000001","A_TEST","","","TEST","SYNTHETIC FORMAT FIXTURE","N",""]])
        self.write("MRSTY.RRF",[["C0000001","T_TEST","A1","TEST_TYPE","",""]])
        r=[""]*16;r[0]="C0000001";r[3]="RO";r[4]="C0000002";r[8]="R_TEST";r[10]="TEST";r[11]="TEST";r[14]="N"
        self.write("MRREL.RRF",[r])
    def tearDown(self):self.tmp.cleanup()
    def write(self,name,rs):(self.p/name).write_text("".join("|".join(r)+"|\n" for r in rs),encoding="utf-8")
    def test_preserves_ids_definitions_and_raw_relationship(self):
        d=prepare_subset(self.p,["C0000001","C0000002"],["TEST"],"FORMAT_TEST_ONLY")
        self.assertEqual(d["status"],"subset_prepared");self.assertEqual(len(d["raw_relations"]),1)
        self.assertEqual(d["raw_relations"][0]["cui1"],"C0000001")
        self.assertEqual(d["concepts"][0]["definitions"][0]["source"],"TEST")
    def test_suppressed_concepts_not_imported(self):
        d=prepare_subset(self.p,["C0000003"],["TEST"],"FORMAT_TEST_ONLY")
        self.assertEqual(d["concepts"],[]);self.assertEqual(d["status"],"subset_incomplete")
    def test_source_filter_prevents_unselected_vocabularies(self):
        d=prepare_subset(self.p,["C0000001"],["OTHER"],"FORMAT_TEST_ONLY")
        self.assertEqual(d["concepts"],[])
    def test_malformed_rows_fail_instead_of_shifted_fields(self):
        self.write("MRREL.RRF",[["BAD"]])
        with self.assertRaises(ValueError):prepare_subset(self.p,["C0000001"],["TEST"],"FORMAT_TEST_ONLY")
    def test_definitions_file_is_optional(self):
        (self.p/"MRDEF.RRF").unlink()
        d=prepare_subset(self.p,["C0000001"],["TEST"],"FORMAT_TEST_ONLY")
        self.assertEqual(d["status"],"subset_prepared")
        self.assertEqual(d["concepts"][0]["definitions"],[])
        self.assertEqual(d["missing_optional_files"],["MRDEF.RRF"])
    def test_requires_explicit_scope(self):
        with self.assertRaises(ValueError):prepare_subset(self.p,[],["TEST"],"FORMAT_TEST_ONLY")
if __name__=="__main__":unittest.main()
