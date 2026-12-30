"""Kiểm thử lõi của 7 tính năng mới. python -m unittest discover -s tests -p test_studio.py"""
import csv
import tempfile
import unittest
from pathlib import Path
import cv2
import numpy as np
from PIL import Image
from openpyxl import load_workbook
from core import studio as s, color_engine as ce


class StudioTests(unittest.TestCase):
    def setUp(self):
        self.img=np.zeros((60,100,3),np.uint8)
        self.img[:,:60]=(0,0,255);self.img[:,60:]=(255,255,255)
        self.mask=np.full(self.img.shape[:2],255,np.uint8)

    def test_correction_same_region(self):
        a,b,d=s.comparison(self.img,s.correct(self.img,s.CORRECTIONS[0]),self.mask,point=(10,10))
        self.assertEqual(a.hex,'#FF0000');self.assertEqual(a.hex,b.hex);self.assertEqual(d,(0,0,0))
        dark=np.full_like(self.img,60)
        a,b,d=s.comparison(dark,s.correct(dark,'Gamma 0.7'),self.mask)
        self.assertGreater(b.rgb[0],a.rgb[0]);self.assertGreater(d[2],0)
        for method in s.CORRECTIONS:
            self.assertEqual(s.correct(dark,method).shape,dark.shape)

    def test_mask_brush_undo_and_png(self):
        e=s.MaskEditor(self.mask);e.begin(10,10,5,False);e.paint(30,10,5,False);e.end()
        self.assertEqual(e.mask[10,20],0);self.assertEqual(e.mask[30,20],255)
        e.begin(20,10,3,True);e.end();self.assertEqual(e.mask[10,20],255)
        e.undo();self.assertEqual(e.mask[10,20],0)
        rgba=np.array(s.transparent_image(self.img,e.mask));self.assertEqual(rgba[10,20,3],0);self.assertEqual(rgba[30,20,3],255)
        e.undo();np.testing.assert_array_equal(e.mask,self.mask)

    def test_palette_areas_and_map(self):
        p=s.palette_analysis(self.img,self.mask,5)
        self.assertEqual([c.hex for c in p.colors],['#FF0000','#FFFFFF'])
        np.testing.assert_allclose([c.percent for c in p.colors],[60,40]);self.assertEqual(p.count,6000)
        self.assertTrue(np.all(p.labels[:,:60]==0));self.assertTrue(np.all(p.labels[:,60:]==1))
        m=self.mask.copy();m[:10]=0;p=s.palette_analysis(self.img,m,5)
        self.assertTrue(np.all(p.labels[:10]==-1));self.assertEqual(p.count,5000)
        with self.assertRaises(ValueError):s.palette_analysis(self.img,np.zeros_like(m))

    def test_color_distance(self):
        d=s.distances((255,0,0),(0,0,255));self.assertAlmostEqual(d[0],360.624458,places=4)
        self.assertGreater(d[1],0);self.assertAlmostEqual(d[2],52.8814,places=2)
        np.testing.assert_allclose(d,s.distances((0,0,255),(255,0,0)))

    def test_report(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/'báo cáo.xlsx';a=s.palette_analysis(self.img,self.mask)
            s.export_excel(p,self.img,self.img,self.mask,a,'ảnh thử','Không hiệu chỉnh','Toàn ảnh')
            wb=load_workbook(p);self.assertEqual(wb['Phan tich']['B10'].value,'#FF0000')
            self.assertEqual(len(wb['Hinh anh']._images),4);wb.close()

    def test_batch_and_eval(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp);img=np.zeros((80,80,3),np.uint8);img[:]=(0,0,255)
            Image.fromarray(img[:,:,::-1]).save(p/'đỏ.png');(p/'bad.jpg').write_text('not an image')
            rows=s.batch(p);self.assertEqual(len(rows),2);self.assertEqual(sum(r['trang_thai']=='Lỗi' for r in rows),1)
            truth=p/'truth.csv';s.write_csv(truth,[{'file':'đỏ.png','hex_chuan':'#FF0000','dieu_kien':'Ngày'},{'file':'missing.png','hex_chuan':'#FF0000','dieu_kien':'Ngày'}])
            rows=s.evaluate(p,truth);self.assertEqual(len(rows),8)
            for r in s.summarize(rows):
                self.assertEqual(r['accuracy'],50);self.assertEqual(r['loi'],1);self.assertEqual(r['mean_de'],0)
            s.write_csv(p/'out.csv',rows)
            with open(p/'out.csv',encoding='utf-8-sig') as f:self.assertEqual(len(list(csv.DictReader(f))),8)

    def test_small_and_neutral(self):
        img=np.zeros((1,1,3),np.uint8);self.assertEqual(ce.analyze_auto(img).primary.hex,'#000000')
        p=ce.dominant_colors(self.img);self.assertEqual(len(p),2)

if __name__=='__main__':unittest.main()
