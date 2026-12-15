"""Mouse and keyboard guides drawn over, never into, the GPU frame."""
from copy import deepcopy
import tkinter as tk
from PIL import Image, ImageTk
import desktop_engine
import edge_bounds


class Preview(tk.Canvas):
    def __init__(self, parent, host):
        super().__init__(parent, bg="#101215", bd=0, highlightthickness=0, takefocus=1,
                         width=400, height=270)
        self.host = host
        self.photo = self.frame = self.drag = self.box = None
        self.handles = {}
        self.fit = 1
        self.resize_job = None
        self.bind("<Configure>", self.resized)
        self.bind("<Motion>", self.hover)
        self.bind("<ButtonPress-1>", self.down)
        self.bind("<B1-Motion>", self.move)
        self.bind("<ButtonRelease-1>", self.up)
        for direction in ("Left", "Right", "Up", "Down"):
            self.bind("<"+direction+">", self.nudge)
            self.bind("<Shift-"+direction+">", self.nudge)

    def resized(self, _event):
        if self.resize_job:
            self.after_cancel(self.resize_job)
        self.resize_job = self.after(45, self.redraw)

    def show(self, image):
        self.frame = image
        self.redraw()

    def stamp(self, x, y, text, bg, fg):
        item = self.create_text(x+7,y+3,anchor="nw",text=text,font=("Microsoft YaHei UI",9),
                                fill=fg,tags="guide")
        l,t,r,b = self.bbox(item)
        back = self.create_rectangle(l-6,t-3,r+6,b+3,width=0,fill=bg,tags="guide")
        self.tag_lower(back,item)

    def redraw(self):
        self.resize_job = None
        self.delete("all")
        w,h = self.winfo_width(), self.winfo_height()
        if self.frame is None:
            self.create_text(w/2,h/2,text="正在准备预览…",fill="#b8b09f",font=("Microsoft YaHei UI",11))
            return
        iw,ih = self.frame.size
        self.fit = max(.01,min((w-6)/iw,(h-6)/ih))
        rw,rh = round(self.fit*iw),round(self.fit*ih)
        self.ox,self.oy = (w-rw)//2,(h-rh)//2
        self.photo = ImageTk.PhotoImage(self.frame.resize((rw,rh), Image.Resampling.LANCZOS))
        self.create_image(self.ox,self.oy,anchor="nw",image=self.photo)
        self.create_rectangle(self.ox,self.oy,self.ox+rw,self.oy+rh,width=2,outline="#e8585d")
        self.guides()

    def guides(self):
        self.delete("guide")
        self.handles = {}
        self.box = None
        if self.frame is None:
            return
        s = self.host.current
        edge = s["mode"]=="edge"
        w,h = self.frame.size
        f = self.fit
        try:
            cx,cy,rx,ry,pad = desktop_engine.bounds(s,w,h)
        except (OSError, ValueError):
            return
        l,r = self.ox+(cx-rx-pad)*f, self.ox+(cx+rx+pad)*f
        t,b = self.oy+(cy-ry-pad)*f, self.oy+(cy+ry+pad)*f
        bottom = not edge and l < self.ox+95 and t < self.oy+30
        self.stamp(self.ox+1,self.oy+(round(h*f)-27 if bottom else 1),"游戏窗口","#57282b","#ffd0ca")
        if edge and not self.host.guide.get():
            return
        if rx<=0 or ry<=0:
            return
        self.box = l,t,r,b
        if not edge:
            return
        self.create_rectangle(l,t,r,b,outline="#dcb87a",dash=(4,3),tags="guide")
        title = "导航渲染范围"
        if self.drag:
            title += f"   {round(2*(rx+pad))} × {round(2*(ry+pad))}"
        self.stamp(l+12,t-26 if t>26 else b+1,title,"#413427","#f7d59d")
        self.handles = {"nw":(l,t),"ne":(r,t),"sw":(l,b),"se":(r,b),
                        "n":((l+r)/2,t-6),"s":((l+r)/2,b+6),
                        "e":(r+6,(t+b)/2),"w":(l-6,(t+b)/2)}
        for x,y in self.handles.values():
            self.create_rectangle(x-4,y-4,x+4,y+4,outline="#edc783",fill="#362b1e",tags="guide")

    def hit(self, e):
        if self.box and self.frame and self.frame.size==self.host.size:
            for key,(x,y) in self.handles.items():
                if max(abs(x-e.x),abs(y-e.y))<10:
                    return key
            l,t,r,b = self.box
            if l<=e.x<=r and t<=e.y<=b:
                return "move"
        return ""

    def hover(self, e):
        key = self.hit(e)
        cursors = {"n":"size_ns","s":"size_ns","w":"size_we","e":"size_we",
                   "nw":"size_nw_se","se":"size_nw_se","ne":"size_ne_sw","sw":"size_ne_sw",
                   "move":"fleur"}
        self.configure(cursor=cursors.get(key,""))

    def down(self, e):
        self.focus_set()
        key = self.hit(e)
        if key and not self.host.exporting:
            self.drag = (key,e.x,e.y,deepcopy(self.host.current),self.fit)

    def move(self, e):
        if not self.drag:
            return
        key,x,y,s,f = self.drag
        dx,dy = (e.x-x)/f,(e.y-y)/f
        w,h = self.host.size
        if key=="move":
            a,b = ("offsetX","offsetY") if s["mode"]=="edge" else ("x","y")
            changes = {a:s[a]+round(1000*dx/w),b:s[b]+round(1000*dy/h)}
        else:
            _,_,rx,ry = edge_bounds.geometry(s,w,h)
            mx,my = int("e" in key)-int("w" in key),int("s" in key)-int("n" in key)
            changes = dict(rangeX=round(s["rangeX"]*(1+dx*mx/rx)),
                           rangeY=round(s["rangeY"]*(1+dy*my/ry)),
                           offsetX=s["offsetX"],offsetY=s["offsetY"])
        self.host.adjust(changes,"drag",defer=True)

    def up(self, _event):
        if self.drag:
            self.drag = None
            self.host.last_change = None
            self.guides()
            self.host.schedule(0)

    def nudge(self, e):
        if not self.box:
            return
        axis = "X" if e.keysym in ("Left","Right") else "Y"
        s = self.host.current
        key = (("range" if e.state & 1 else "offset")+axis) if s["mode"]=="edge" else axis.lower()
        self.host.adjust({key:s[key]+(1 if e.keysym in ("Down","Right") else -1)}, key)
