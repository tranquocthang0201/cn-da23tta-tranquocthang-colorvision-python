"""Kiểm thử kết nối Studio với giao diện giả lập (không thay thế kiểm tra GUI thật)."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from tests.test_gui_logic import make_app, drain
import tempfile
import time
import numpy as np
from PIL import Image
from openpyxl import load_workbook
from core import studio as st
import ui.studio_page as page_module


def wait(app,p):
    end=time.monotonic()+20
    while p.busy and time.monotonic()<end:
        time.sleep(.01);app._poll()
    assert not p.busy, 'Tác vụ chưa hoàn thành'


def main():
    app=make_app();ip=app.pages['image']
    img=np.zeros((100,120,3),np.uint8);img[:,:72]=(0,0,255);img[:,72:]=(255,255,255)
    ip.set_image(img,'Ảnh thử');app.show_page('studio');p=app.pages['studio'];p.import_image()
    assert np.array_equal(p.original,img)
    p.select_corr_point(10,10);assert '#FF0000' in p.corr_text.cget('text')
    p.apply_correction('Gamma 0.7');assert p.correction=='Gamma 0.7'
    print('[OK] Import, hiệu chỉnh, đo cùng điểm')
    p.switch('Tách nền');p.brush._cfg['_value']='Xóa nền';p.radius._cfg['_value']=5;p.stroke_start(10,10);p.stroke_drag(20,10);p.stroke_end(10,10,20,10)
    assert p.editor.mask[10,15]==0;p.undo_mask();assert p.editor.mask[10,15]==255
    print('[OK] Cọ và hoàn tác')
    p.switch('Bảng màu');p.run_palette();wait(app,p);assert len(p.palette.colors)==2
    print('[OK] Bảng màu và bản đồ')
    p.switch('So sánh màu');p.compare_current(0);p.compare_current(1);p.compare_pick(0,10,10);p.compare_pick(1,100,10)
    assert 'ΔE2000' in p.compare_text.cget('text')
    print('[OK] So sánh hai điểm')
    with tempfile.TemporaryDirectory() as tmp:
        root=Path(tmp);xlsx=root/'report.xlsx';png=root/'cut.png'
        old=page_module.filedialog.asksaveasfilename
        page_module.filedialog.asksaveasfilename=lambda **kwargs:str(png);p.export_png();assert Image.open(png).mode=='RGBA'
        p.switch('Xuất báo cáo');page_module.filedialog.asksaveasfilename=lambda **kwargs:str(xlsx);p.export_report();wait(app,p);assert xlsx.exists();wb=load_workbook(xlsx);assert len(wb['Hinh anh']._images)==4;wb.close()
        print('[OK] Xuất PNG và Excel')
        Image.fromarray(img[:,:,::-1]).save(root/'sample.png');truth=root/'truth.csv';st.write_csv(truth,[dict(file='sample.png',hex_chuan='#FF0000',x=20,y=20)])
        # PNG đã xuất cũng là một ảnh trong thư mục batch.
        p.switch('Hàng loạt');p.folder['batch']=tmp;p.run_data('batch',st.CORRECTIONS[0]);wait(app,p);assert len(p.rows['batch'])==2
        p.switch('Thực nghiệm');p.folder['eval']=tmp;p.truth=str(truth);p.run_data('eval',st.CORRECTIONS[0]);wait(app,p);assert len(p.rows['eval'])==4
        out=root/'eval.csv';page_module.filedialog.asksaveasfilename=lambda **kwargs:str(out);p.export_data('eval');assert out.exists() and (root/'eval_tonghop.csv').exists()
        page_module.filedialog.asksaveasfilename=old
        print('[OK] Batch, đánh giá, CSV chi tiết và tổng hợp')
    app.show_page('image');assert app.current_page=='image';app.show_page('studio');assert app.pages['studio'] is p
    print('[OK] Điều hướng giữ trạng thái Studio')

if __name__=='__main__':main()
