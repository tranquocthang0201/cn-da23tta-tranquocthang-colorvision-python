"""Không gian phân tích nâng cao. Dùng chung ảnh và mask giữa các công cụ."""
from __future__ import annotations
from pathlib import Path
from tkinter import filedialog, messagebox
import cv2
import numpy as np
import customtkinter as ctk
from core import studio as st, color_engine as ce
from core.imageio import load_image_bgr
from . import theme
from .widgets import ImageCanvas
from .image_page import FILETYPES


class StudioPage(ctk.CTkFrame):
    def __init__(self, master, app):
        super().__init__(master, fg_color='transparent')
        self.app = app
        self.original = self.processed = self.editor = self.palette = None
        self.name = ''
        self.correction = st.CORRECTIONS[0]
        self.segmentation = 'Toàn ảnh'
        self.busy = False
        self.rows = {'batch': [], 'eval': []}
        self.sample_images = [None,None]
        self.samples = [None,None]
        self.sample_names = ['','']
        self.folder = {'batch':'', 'eval':''}
        self.truth = ''
        self.brush_last = None
        self.active = 'Hiệu chỉnh'
        self.grid_columnconfigure(0,weight=1)
        self.grid_rowconfigure(3,weight=1)
        header=ctk.CTkFrame(self,fg_color='transparent');header.grid(row=0,column=0,sticky='ew',padx=20,pady=(16,6))
        ctk.CTkLabel(header,text='ColorVision Studio',font=theme.font(23,'bold')).pack(side='left')
        self.btn(header,'Mở ảnh mới',self.open_image).pack(side='right',padx=3)
        self.btn(header,'Lấy ảnh từ trang nhận diện',self.import_image).pack(side='right',padx=3)
        self.source=ctk.CTkLabel(self,text='Chưa có ảnh. Mở ảnh hoặc lấy ảnh và vùng chọn từ trang nhận diện.',anchor='w',font=theme.font(12),text_color=theme.MUTED)
        self.source.grid(row=1,column=0,sticky='ew',padx=20,pady=4)
        self.nav=ctk.CTkSegmentedButton(self,values=['Hiệu chỉnh','Tách nền','Bảng màu','So sánh màu','Xuất báo cáo','Hàng loạt','Thực nghiệm'],command=self.switch,font=theme.font(13,'bold'))
        self.nav.grid(row=2,column=0,sticky='ew',padx=20,pady=8);self.nav.set(self.active)
        self.body=ctk.CTkFrame(self,fg_color=theme.SURFACE,corner_radius=12);self.body.grid(row=3,column=0,sticky='nsew',padx=20,pady=4)
        self.body.grid_columnconfigure(0,weight=1); self.body.grid_rowconfigure(0,weight=1)
        self.status=ctk.CTkLabel(self,text='Sẵn sàng',anchor='w',font=theme.font(12),text_color=theme.MUTED)
        self.status.grid(row=4,column=0,sticky='ew',padx=20,pady=(4,10))
        self.views={}
        for key,builder in [('Hiệu chỉnh',self.build_correction),('Tách nền',self.build_mask),('Bảng màu',self.build_palette),('So sánh màu',self.build_compare),('Xuất báo cáo',self.build_report),('Hàng loạt',lambda p:self.build_data(p,'batch')),('Thực nghiệm',lambda p:self.build_data(p,'eval'))]:
            p=ctk.CTkFrame(self.body,fg_color='transparent');p.grid(row=0,column=0,sticky='nsew');self.views[key]=p;builder(p)
        self.switch(self.active)

    def btn(self,parent,text,command):
        return ctk.CTkButton(parent,text=text,command=command,height=32,font=theme.font(12,'bold'),width=88)

    def label(self,parent,text,**kwargs):
        return ctk.CTkLabel(parent,text=text,font=theme.font(13),anchor='w',justify='left',**kwargs)

    def tell(self,text): self.status.configure(text=text)
    def error(self,e):
        self.tell(str(e));messagebox.showerror('ColorVision Studio',str(e))
    def ready(self,need_image=True):
        if self.busy:
            self.tell('Đang xử lý, hãy đợi tác vụ hiện tại kết thúc.');return False
        if need_image and self.original is None:
            self.tell('Hãy mở hoặc lấy ảnh trước.');return False
        return True
    def task(self,fn,done):
        if self.busy:return
        self.busy=True;self.tell('Đang xử lý…')
        def finish(result,error):
            self.busy=False
            if error is not None:self.error(error);return
            try:done(result)
            except Exception as e:self.error(e)
        self.app.run_async(fn,finish)

    def switch(self,key):
        if self.busy:
            self.nav.set(self.active);return
        self.active=key;self.views[key].tkraise()
        if key=='Hiệu chỉnh':self.refresh_correction()
        elif key=='Tách nền':self.refresh_mask()
        elif key=='Bảng màu':self.refresh_palette()
        elif key=='Xuất báo cáo':self.refresh_report()

    def set_image(self,img,name,mask=None,segmentation='Toàn ảnh'):
        self.original=img.copy();self.processed=img.copy();self.name=name
        self.correction=st.CORRECTIONS[0];self.correction_menu.set(self.correction)
        self.segmentation=segmentation
        self.editor=st.MaskEditor(mask if mask is not None else np.full(img.shape[:2],255,np.uint8))
        self.palette=None;self.corr_point=None
        self.source.configure(text=f'{name}  •  {img.shape[1]} × {img.shape[0]} px  •  Dùng chung ảnh và mask')
        self.refresh_correction();self.refresh_mask();self.refresh_palette();self.refresh_report();self.tell('Đã nạp ảnh.')

    def open_image(self):
        if not self.ready(False):return
        path=filedialog.askopenfilename(filetypes=FILETYPES)
        if path:
            try:self.set_image(load_image_bgr(path),Path(path).name)
            except Exception as e:self.error(e)
    def import_image(self):
        if not self.ready(False):return
        page=self.app.pages['image']
        if page.orig is None:self.tell('Trang nhận diện chưa có ảnh.');return
        if page._busy:self.tell('Trang nhận diện đang phân tích.');return
        mask=page.result.mask if page.result is not None else None
        name=page.result.method if mask is not None else 'Toàn ảnh'
        if mask is None and page.result is not None and page._last and page._last[0]=='point':
            mask=st.point_mask(page.orig,*page._last[1:],int(page.sl_r.get()));name='Vùng điểm từ trang nhận diện'
        self.set_image(page.orig,page.img_name,mask,name)
        if self.app.settings.wb:self.apply_correction('Gray-World')

    def canvas_pair(self,parent):
        parent.grid_columnconfigure((0,1),weight=1);parent.grid_rowconfigure(1,weight=1)
        a,b=ImageCanvas(parent),ImageCanvas(parent)
        a.grid(row=1,column=0,sticky='nsew',padx=(10,4),pady=5);b.grid(row=1,column=1,sticky='nsew',padx=(4,10),pady=5)
        return a,b
    @staticmethod
    def draw(canvas,img,keep=False):canvas.set_image(cv2.cvtColor(img,cv2.COLOR_BGR2RGB),keep_view=keep)

    # 5.1: cùng điểm/vùng trên ảnh gốc và ảnh hiệu chỉnh
    def build_correction(self,p):
        p.grid_rowconfigure(1,weight=1);p.grid_columnconfigure(0,weight=1)
        bar=ctk.CTkFrame(p,fg_color='transparent');bar.grid(row=0,column=0,sticky='ew',padx=10,pady=10)
        self.label(bar,'Phương pháp:').pack(side='left',padx=5)
        self.correction_menu=ctk.CTkOptionMenu(bar,values=list(st.CORRECTIONS),command=self.apply_correction);self.correction_menu.pack(side='left')
        self.btn(bar,'So sánh theo mask',self.clear_corr_point).pack(side='left',padx=8)
        self.label(bar,'Bấm vào một ảnh để đo cùng điểm (7×7 px).',text_color=theme.MUTED).pack(side='left',padx=4)
        mid=ctk.CTkFrame(p,fg_color='transparent');mid.grid(row=1,column=0,sticky='nsew')
        self.before,self.after= self.canvas_pair(mid)
        self.label(mid,'ẢNH GỐC').grid(row=0,column=0,padx=10,sticky='w');self.label(mid,'ẢNH HIỆU CHỈNH').grid(row=0,column=1,padx=10,sticky='w')
        self.before.on_press=self.after.on_press=self.select_corr_point
        self.corr_point=None
        self.corr_text=self.label(p,'Chưa có dữ liệu',text_color=theme.TEXT);self.corr_text.grid(row=2,column=0,sticky='ew',padx=15,pady=12)
    def apply_correction(self,method):
        if not self.ready():self.correction_menu.set(self.correction);return
        try:
            self.processed=st.correct(self.original,method);self.correction=method;self.correction_menu.set(method);self.palette=None
            self.refresh_correction();self.refresh_mask();self.refresh_palette();self.refresh_report();self.tell('Đã hiệu chỉnh. ΔE chỉ thể hiện thay đổi, không phải độ chính xác.')
        except Exception as e:self.error(e)
    def select_corr_point(self,x,y):
        if self.ready():self.corr_point=(x,y);self.refresh_correction()
    def clear_corr_point(self):
        if self.ready():self.corr_point=None;self.refresh_correction()
    def refresh_correction(self):
        if self.original is None:return
        self.draw(self.before,self.original,True);self.draw(self.after,self.processed,True)
        if self.corr_point is None:
            self.before.clear_marker();self.after.clear_marker()
        try:
            a,b,d=st.comparison(self.original,self.processed,self.editor.mask,self.corr_point)
            if self.corr_point is not None:
                self.before.set_marker(*self.corr_point,a.hex);self.after.set_marker(*self.corr_point,b.hex)
            where=f'Điểm {self.corr_point}' if self.corr_point else 'Cùng mask hiện tại'
            self.corr_text.configure(text=f'{where} • Màu trung bình bền vững\nGốc: {a.hex}   RGB {a.rgb_text}   HSV {a.hsv_text}\nSau: {b.hex}   RGB {b.rgb_text}   HSV {b.hsv_text}\nΔE76: {d[1]:.2f}   |   ΔE2000: {d[2]:.2f}   |   Khoảng cách RGB: {d[0]:.2f}')
        except ValueError as e:self.corr_text.configure(text=str(e))

    # 5.2: chỉnh trực tiếp mặt nạ
    def build_mask(self,p):
        p.grid_columnconfigure(0,weight=1);p.grid_rowconfigure(2,weight=1)
        bar=ctk.CTkFrame(p,fg_color='transparent');bar.grid(row=0,column=0,sticky='ew',padx=10,pady=8)
        for label,fn in [('Tách tự động',self.auto_mask),('Toàn ảnh',self.full_mask),('Hoàn tác',self.undo_mask),('Khôi phục mask',self.reset_mask),('Xuất PNG',self.export_png)]:self.btn(bar,label,fn).pack(side='left',padx=3)
        tools=ctk.CTkFrame(p,fg_color='transparent');tools.grid(row=1,column=0,sticky='ew',padx=10,pady=4)
        self.brush=ctk.CTkSegmentedButton(tools,values=['Giữ vật thể','Xóa nền']);self.brush.set('Giữ vật thể');self.brush.pack(side='left')
        self.radius=ctk.CTkSlider(tools,from_=2,to=100,number_of_steps=98,width=130,command=lambda v:self.radius_label.configure(text=f'Cọ: {int(v)} px'));self.radius.set(20);self.radius.pack(side='left',padx=8)
        self.radius_label=self.label(tools,'Cọ: 20 px');self.radius_label.pack(side='left')
        self.mask_mode=ctk.CTkSegmentedButton(tools,values=['Lớp phủ','Mask trắng đen','Ảnh gốc'],command=lambda _:self.refresh_mask());self.mask_mode.set('Lớp phủ');self.mask_mode.pack(side='right')
        self.mask_canvas=ImageCanvas(p);self.mask_canvas.grid(row=2,column=0,sticky='nsew',padx=10,pady=4)
        self.mask_canvas.on_press=self.stroke_start;self.mask_canvas.on_drag=self.stroke_drag;self.mask_canvas.on_release=self.stroke_end
        self.mask_info=self.label(p,'Tô trắng để giữ, tô đen để bỏ.');self.mask_info.grid(row=3,column=0,sticky='ew',padx=12,pady=6)
    def set_mask(self,mask,name):
        self.editor=st.MaskEditor(mask);self.segmentation=name;self.palette=None;self.refresh_mask();self.refresh_palette();self.refresh_report()
    def auto_mask(self):
        if not self.ready():return
        img=self.processed; k=self.app.settings.k
        def done(res):
            self.set_mask(res.mask,res.method + (' — '+res.note if res.note else ''));self.tell(res.note or 'Đã tách vật thể tự động.')
        self.task(lambda:ce.analyze_auto(img,k),done)
    def full_mask(self):
        if self.ready():self.set_mask(np.full(self.original.shape[:2],255,np.uint8),'Toàn ảnh')
    def refresh_mask(self):
        if self.editor is None:return
        mask=self.editor.mask;mode=self.mask_mode.get()
        if mode=='Mask trắng đen':img=cv2.cvtColor(mask,cv2.COLOR_GRAY2BGR)
        elif mode=='Ảnh gốc':img=self.original
        else:img=ce.overlay_mask(self.processed,mask)
        self.draw(self.mask_canvas,img,True)
        self.mask_info.configure(text=f'{self.segmentation}  |  Tiền cảnh: {np.count_nonzero(mask):,} px ({100*np.count_nonzero(mask)/mask.size:.1f}%)  |  Undo: {len(self.editor.history)}')
    def stroke_start(self,x,y):
        if self.ready():self.editor.begin(x,y,int(self.radius.get()),self.brush.get()=='Giữ vật thể');self.mask_changed()
    def stroke_drag(self,x,y):
        if self.editor is not None and self.editor.last is not None and not self.busy:
            self.editor.paint(x,y,int(self.radius.get()),self.brush.get()=='Giữ vật thể');self.mask_changed()
    def stroke_end(self,x0,y0,x,y):
        if self.editor is not None and self.editor.last is not None:
            self.stroke_drag(x,y);self.editor.end();self.refresh_palette();self.refresh_report()
    def mask_changed(self):
        self.segmentation='Mask chỉnh bằng cọ';self.palette=None;self.refresh_mask()
    def undo_mask(self):
        if self.ready():self.editor.undo();self.mask_changed();self.refresh_palette();self.refresh_report()
    def reset_mask(self):
        if self.ready():self.editor.reset();self.mask_changed();self.refresh_palette();self.refresh_report()
    def export_png(self):
        if not self.ready():return
        path=filedialog.asksaveasfilename(defaultextension='.png',filetypes=[('PNG','*.png')])
        if path:
            try:st.transparent_image(self.processed,self.editor.mask).save(path,format='PNG');self.tell('Đã xuất PNG trong suốt.')
            except Exception as e:self.error(e)

    # 5.3: bản đồ phân cụm và biểu đồ tỷ lệ
    def build_palette(self,p):
        p.grid_columnconfigure((0,1),weight=1);p.grid_rowconfigure(1,weight=1)
        bar=ctk.CTkFrame(p,fg_color='transparent');bar.grid(row=0,column=0,columnspan=2,sticky='ew',padx=10,pady=10)
        self.btn(bar,'Phân tích bảng màu',self.run_palette).pack(side='left');self.label(bar,'K-Means Lab • gán mỗi pixel tiền cảnh vào màu gần nhất',text_color=theme.MUTED).pack(side='left',padx=10)
        self.map_canvas=ImageCanvas(p);self.map_canvas.grid(row=1,column=0,sticky='nsew',padx=10,pady=8)
        self.palette_list=ctk.CTkScrollableFrame(p,fg_color=theme.SURFACE2);self.palette_list.grid(row=1,column=1,sticky='nsew',padx=10,pady=8)
        self.palette_info=self.label(p,'Chưa phân tích.');self.palette_info.grid(row=2,column=0,columnspan=2,sticky='ew',padx=12,pady=8)
    def run_palette(self):
        if not self.ready():return
        img,mask,k=self.processed,self.editor.mask.copy(),self.app.settings.k
        def done(res):self.palette=res;self.refresh_palette();self.refresh_report();self.tell('Đã phân tích bảng màu.')
        self.task(lambda:st.palette_analysis(img,mask,k),done)
    def refresh_palette(self):
        for child in self.palette_list.winfo_children():child.destroy()
        if self.palette is None:
            self.map_canvas.clear_image();self.palette_info.configure(text='Chưa có kết quả cho ảnh/mask hiện tại. Bấm Phân tích bảng màu.');return
        a=self.palette;self.draw(self.map_canvas,a.mapped)
        for i,c in enumerate(a.colors):
            row=ctk.CTkFrame(self.palette_list,fg_color='transparent');row.pack(fill='x',pady=5,padx=5)
            ctk.CTkLabel(row,text=f'{c.percent:.1f}%',fg_color=c.hex,text_color=ce.best_text_color(c.rgb),width=85,height=42,corner_radius=6,font=theme.font(13,'bold')).pack(side='left',padx=(0,8))
            col=ctk.CTkFrame(row,fg_color='transparent');col.pack(side='left',fill='x',expand=True)
            self.label(col,('Chủ đạo' if i==0 else f'Màu phụ {i}')+f' · {c.name_vi} · {c.hex}').pack(fill='x')
            pb=ctk.CTkProgressBar(col,progress_color=c.hex);pb.pack(fill='x',pady=4);pb.set(c.percent/100)
        self.palette_info.configure(text=f'{a.count:,} pixel tiền cảnh • {len(a.colors)} màu • {a.elapsed_ms:.1f} ms • Nền xám không tính vào tỷ lệ')

    # 5.4: hai điểm độc lập, cùng hoặc khác ảnh
    def build_compare(self,p):
        p.grid_columnconfigure((0,1),weight=1);p.grid_rowconfigure(1,weight=1)
        self.compare_canvases=[];self.compare_labels=[]
        for i in range(2):
            bar=ctk.CTkFrame(p,fg_color='transparent');bar.grid(row=0,column=i,sticky='ew',padx=10,pady=8)
            self.label(bar,f'Mẫu {"AB"[i]}').pack(side='left',padx=4)
            self.btn(bar,'Mở ảnh',lambda i=i:self.compare_open(i)).pack(side='left',padx=3)
            self.btn(bar,'Dùng ảnh hiện tại',lambda i=i:self.compare_current(i)).pack(side='left',padx=3)
            canvas=ImageCanvas(p);canvas.grid(row=1,column=i,sticky='nsew',padx=8,pady=4);canvas.on_press=lambda x,y,i=i:self.compare_pick(i,x,y);self.compare_canvases.append(canvas)
            label=self.label(p,'Chọn ảnh và bấm vào điểm màu.');label.grid(row=2,column=i,sticky='ew',padx=10,pady=5);self.compare_labels.append(label)
        self.compare_text=self.label(p,'Chọn đủ hai mẫu để so sánh.');self.compare_text.grid(row=3,column=0,columnspan=2,sticky='ew',padx=10,pady=12)
    def set_sample_image(self,i,img,name):
        self.sample_images[i]=img.copy();self.sample_names[i]=name;self.samples[i]=None;self.draw(self.compare_canvases[i],img);self.compare_labels[i].configure(text=f'{name}\nBấm điểm để lấy mẫu 7×7 px.');self.refresh_compare()
    def compare_open(self,i):
        if not self.ready(False):return
        path=filedialog.askopenfilename(filetypes=FILETYPES)
        if path:
            try:self.set_sample_image(i,load_image_bgr(path),Path(path).name)
            except Exception as e:self.error(e)
    def compare_current(self,i):
        if self.ready():self.set_sample_image(i,self.processed,self.name+' / '+self.correction)
    def compare_pick(self,i,x,y):
        if self.sample_images[i] is None or not self.ready(False):return
        c=ce.analyze_point(self.sample_images[i],x,y,3,with_palette=False).primary;self.samples[i]=c;self.compare_canvases[i].set_marker(x,y,c.hex)
        self.compare_labels[i].configure(text=f'{self.sample_names[i]} · ({x},{y})\n{c.name_vi} · {c.hex} · RGB {c.rgb_text}\nHSV {c.hsv_text}');self.refresh_compare()
    def refresh_compare(self):
        if any(c is None for c in self.samples):self.compare_text.configure(text='Chọn đủ hai mẫu để so sánh.');return
        d=st.distances(self.samples[0].rgb,self.samples[1].rgb);self.compare_text.configure(text=f'Khoảng cách RGB: {d[0]:.3f}  |  ΔE76: {d[1]:.3f}  |  ΔE2000: {d[2]:.3f}\nGiá trị càng nhỏ, hai màu càng gần. Không phải phần trăm độ chính xác.')

    # 5.5: Excel có ảnh và bảng phân tích
    def build_report(self,p):
        self.label(p,'Báo cáo phân tích màu sắc',text_color=theme.TEXT).pack(anchor='w',padx=20,pady=(20,10))
        self.report_text=self.label(p,'Chưa có ảnh.');self.report_text.pack(anchor='w',padx=20,pady=10)
        self.label(p,'Excel (.xlsx) gồm ảnh gốc, ảnh hiệu chỉnh, ảnh PNG tách nền, bản đồ cụm,\nRGB / HEX / HSV, tên màu, tỷ lệ, thuật toán và thời gian xử lý.').pack(anchor='w',padx=20,pady=8)
        self.btn(p,'Xuất báo cáo Excel',self.export_report).pack(anchor='w',padx=20,pady=12)
    def refresh_report(self):
        self.report_text.configure(text=f'Ảnh: {self.name or "Chưa có"}\nHiệu chỉnh: {self.correction}\nVùng: {self.segmentation}\n'+('Bảng màu đã sẵn sàng.' if self.palette else 'Bảng màu sẽ được tính khi xuất.'))
    def export_report(self):
        if not self.ready():return
        path=filedialog.asksaveasfilename(defaultextension='.xlsx',filetypes=[('Excel','*.xlsx')])
        if not path:return
        original,processed,mask=self.original,self.processed,self.editor.mask.copy();k=self.app.settings.k
        name,correction,segmentation=self.name,self.correction,self.segmentation
        def job():
            a=st.palette_analysis(processed,mask,k);st.export_excel(path,original,processed,mask,a,name,correction,segmentation);return a
        def done(a):self.palette=a;self.refresh_report();self.refresh_palette();self.tell('Đã xuất báo cáo: '+path)
        self.task(job,done)

    # 5.6 & 5.7: hàng loạt và thực nghiệm
    def build_data(self,p,kind):
        p.grid_columnconfigure(0,weight=1);p.grid_rowconfigure(2,weight=1)
        bar=ctk.CTkFrame(p,fg_color='transparent');bar.grid(row=0,column=0,sticky='ew',padx=10,pady=8)
        self.btn(bar,'Chọn thư mục ảnh',lambda:self.select_folder(kind)).pack(side='left',padx=3)
        if kind=='eval':
            self.btn(bar,'Chọn CSV chuẩn',self.select_truth).pack(side='left',padx=3)
            self.btn(bar,'Dữ liệu mẫu',self.default_data).pack(side='left',padx=3)
        menu=ctk.CTkOptionMenu(bar,values=list(st.CORRECTIONS),width=155);menu.set(st.CORRECTIONS[0]);menu.pack(side='left',padx=3)
        self.btn(bar,'Chạy',lambda:self.run_data(kind,menu.get())).pack(side='left',padx=3)
        self.btn(bar,'Xuất CSV',lambda:self.export_data(kind)).pack(side='left',padx=3)
        info=self.label(p,'Chưa chọn thư mục.',text_color=theme.MUTED);info.grid(row=1,column=0,sticky='ew',padx=12,pady=4)
        scroll=ctk.CTkScrollableFrame(p,fg_color=theme.SURFACE2);scroll.grid(row=2,column=0,sticky='nsew',padx=10,pady=6)
        if kind=='batch':self.batch_info=info;self.batch_list=scroll
        else:self.eval_info=info;self.eval_list=scroll;self.label(p,'Accuracy tính cả mẫu lỗi; ΔE và thời gian trung bình trên mẫu có kết quả. Vùng dự phòng được ghi riêng.\nMàu chuẩn do người dùng cung cấp; hãy xác minh CSV trước khi kết luận.',text_color=theme.MUTED).grid(row=3,column=0,sticky='ew',padx=12,pady=6)
    def select_folder(self,kind):
        if not self.ready(False):return
        path=filedialog.askdirectory()
        if path:self.folder[kind]=path;self.clear_data(kind);self.update_data_info(kind)
    def select_truth(self):
        if not self.ready(False):return
        path=filedialog.askopenfilename(filetypes=[('CSV','*.csv')])
        if path:self.truth=path;self.clear_data('eval');self.update_data_info('eval')
    def default_data(self):
        if not self.ready(False):return
        root=Path(__file__).resolve().parents[1];self.folder['eval']=str(root/'anh_thuc');self.truth=str(root/'chuan.csv');self.clear_data('eval');self.update_data_info('eval');self.tell('CSV gốc chưa được xác minh màu tham chiếu. Kiểm tra trước khi dùng báo cáo.')
    def clear_data(self,kind):
        self.rows[kind]=[]
        parent=self.batch_list if kind=='batch' else self.eval_list
        for child in parent.winfo_children():child.destroy()
    def update_data_info(self,kind):
        text='Ảnh: '+(self.folder[kind] or 'Chưa chọn')
        if kind=='eval':text+='\nCSV: '+(self.truth or 'Chưa chọn')
        (self.batch_info if kind=='batch' else self.eval_info).configure(text=text)
    def run_data(self,kind,correction):
        if not self.ready(False):return
        folder=self.folder[kind];truth=self.truth;k=self.app.settings.k
        if not folder or (kind=='eval' and not truth):self.tell('Hãy chọn đủ thư mục và dữ liệu chuẩn.');return
        self.clear_data(kind)
        def done(rows):
            self.rows[kind]=rows;self.render_data(kind);self.tell(f'Hoàn thành: {len(rows)} dòng kết quả.' if rows else 'Không tìm thấy ảnh được hỗ trợ.')
        self.task(lambda:st.batch(folder,correction,k) if kind=='batch' else st.evaluate(folder,truth,correction,k),done)
    def render_data(self,kind):
        parent=self.batch_list if kind=='batch' else self.eval_list
        for child in parent.winfo_children():child.destroy()
        rows=self.rows[kind]
        if kind=='eval':
            self.label(parent,'TỔNG HỢP THEO PHƯƠNG PHÁP',text_color=theme.MUTED).pack(fill='x',pady=5)
            fmt=lambda x:'—' if x is None else f'{x:.2f}'
            for r in st.summarize(rows):
                self.label(parent,f"{r['phuong_phap']}  |  Đúng nhóm {r['accuracy']:.1f}%  |  ΔE00 TB {fmt(r['mean_de'])}  |  {fmt(r['mean_ms'])} ms\n{r['thanh_cong']}/{r['n']} có kết quả • {r['loi']} lỗi • {r['du_phong']} dự phòng").pack(fill='x',pady=5,padx=6)
                pb=ctk.CTkProgressBar(parent);pb.pack(fill='x',padx=6,pady=(0,5));pb.set(r['accuracy']/100)
            self.label(parent,'THEO ĐIỀU KIỆN ÁNH SÁNG',text_color=theme.MUTED).pack(fill='x',pady=8)
            for r in st.summarize(rows,True):self.label(parent,f"{r['dieu_kien']} / {r['phuong_phap']}  |  {r['accuracy']:.1f}%  |  ΔE00 {fmt(r['mean_de'])}  |  {fmt(r['mean_ms'])} ms").pack(fill='x',padx=6,pady=2)
        self.label(parent,'KẾT QUẢ CHI TIẾT (tối đa 200 dòng hiển thị; CSV chứa toàn bộ)',text_color=theme.MUTED).pack(fill='x',pady=10)
        for r in rows[:200]:
            color=r.get('hex',r.get('hex_do',''));text=f"{r['file']}  |  {r.get('phuong_phap','')}  |  {color}  |  {r.get('ms','—')} ms  |  {r['trang_thai']}"
            if kind=='eval':text+=f"  |  ΔE {r.get('dE00','—')}  |  đúng nhóm: {r['dung_nhom']}"
            if r.get('ghi_chu'):text+='\n'+r['ghi_chu']
            line=ctk.CTkFrame(parent,fg_color=theme.SURFACE);line.pack(fill='x',pady=3,padx=4)
            if color:ctk.CTkLabel(line,text='',fg_color=color,width=24,height=24).pack(side='left',padx=6)
            self.label(line,text).pack(side='left',padx=4,pady=5)
    def export_data(self,kind):
        if not self.ready(False):return
        if not self.rows[kind]:self.tell('Chưa có kết quả.');return
        path=filedialog.asksaveasfilename(defaultextension='.csv',filetypes=[('CSV','*.csv')])
        if path:
            try:
                st.write_csv(path,self.rows[kind])
                if kind=='eval':
                    summary=Path(path).with_name(Path(path).stem+'_tonghop.csv');st.write_csv(summary,st.summarize(self.rows[kind])+st.summarize(self.rows[kind],True))
                self.tell('Đã xuất CSV'+(' và CSV tổng hợp.' if kind=='eval' else '.'))
            except Exception as e:self.error(e)
