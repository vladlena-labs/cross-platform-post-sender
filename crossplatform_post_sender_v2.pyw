# -*- coding: utf-8 -*-
import json, mimetypes, platform, queue, threading, urllib.parse, urllib.request, uuid
from pathlib import Path
import tkinter as tk
from tkinter import ttk, filedialog

CONFIG_DIR = Path.home() / ".crossplatform_post_sender"
CONFIG_PATH = CONFIG_DIR / "config.json"
DRAFT_PATH = CONFIG_DIR / "draft.txt"

DEFAULT = {
    "telegram_enabled": True, "telegram_bot_token": "", "telegram_chat_id": "",
    "discord_enabled": True, "discord_webhook_url": "",
    "clear_after_send": True, "save_draft": True
}

def load_cfg():
    c = DEFAULT.copy()
    try:
        if CONFIG_PATH.exists():
            c.update(json.loads(CONFIG_PATH.read_text(encoding="utf-8")))
    except Exception:
        pass
    return c

def save_cfg(c):
    CONFIG_DIR.mkdir(parents=True, exist_ok=True)
    CONFIG_PATH.write_text(json.dumps(c, ensure_ascii=False, indent=2), encoding="utf-8")

def split_text(text, limit):
    text=(text or "").strip()
    if not text: return []
    out=[]
    while len(text)>limit:
        cut=max(text.rfind("\n",0,limit), text.rfind(" ",0,limit))
        if cut < limit//3: cut=limit
        out.append(text[:cut].strip())
        text=text[cut:].lstrip()
    if text: out.append(text)
    return out

def multipart(fields, files):
    boundary="----CrossPlatform"+uuid.uuid4().hex
    b=bytearray()
    for name,val in fields:
        b += f"--{boundary}\r\nContent-Disposition: form-data; name=\"{name}\"\r\n\r\n{val}\r\n".encode()
    for field, path in files:
        p=Path(path); data=p.read_bytes()
        mime=mimetypes.guess_type(str(p))[0] or "application/octet-stream"
        b += f"--{boundary}\r\nContent-Disposition: form-data; name=\"{field}\"; filename=\"{p.name}\"\r\nContent-Type: {mime}\r\n\r\n".encode()
        b += data + b"\r\n"
    b += f"--{boundary}--\r\n".encode()
    return bytes(b), f"multipart/form-data; boundary={boundary}"

def post(url, data, headers, timeout=60):
    req=urllib.request.Request(url,data=data,headers=headers,method="POST")
    with urllib.request.urlopen(req, timeout=timeout) as r:
        body=r.read().decode("utf-8",errors="replace")
        if not 200 <= r.status < 300:
            raise RuntimeError(f"HTTP {r.status}: {body}")

def tg_text(token, chat, text):
    for chunk in split_text(text,4096):
        data=urllib.parse.urlencode({"chat_id":chat,"text":chunk}).encode()
        post(f"https://api.telegram.org/bot{token}/sendMessage",data,{"Content-Type":"application/x-www-form-urlencoded"})

def tg_image(token, chat, path, caption=""):
    p=Path(path); mime=mimetypes.guess_type(str(p))[0] or ""
    method="sendPhoto" if mime in ("image/jpeg","image/png","image/webp") else "sendDocument"
    field="photo" if method=="sendPhoto" else "document"
    fields=[("chat_id",chat)]
    if caption: fields.append(("caption",caption[:1024]))
    data,ct=multipart(fields,[(field,path)])
    post(f"https://api.telegram.org/bot{token}/{method}",data,{"Content-Type":ct})

def send_tg(cfg,text,images):
    token=cfg["telegram_bot_token"].strip(); chat=cfg["telegram_chat_id"].strip()
    if not token: raise ValueError("Не указан Telegram Bot Token")
    if not chat: raise ValueError("Не указан Telegram Chat ID / @канал")
    if images:
        tg_image(token,chat,images[0],text[:1024] if text else "")
        if len(text)>1024: tg_text(token,chat,text[1024:].lstrip())
        for p in images[1:]: tg_image(token,chat,p)
    else:
        tg_text(token,chat,text)

def discord_one(url,text,images):
    if "?" in url: url += "&wait=true"
    else: url += "?wait=true"
    fields=[("payload_json",json.dumps({"content":text or "","allowed_mentions":{"parse":[]}},ensure_ascii=False))]
    files=[(f"files[{i}]",p) for i,p in enumerate(images)]
    data,ct=multipart(fields,files)
    post(url,data,{"Content-Type":ct})

def send_dc(cfg,text,images):
    url=cfg["discord_webhook_url"].strip()
    if not url: raise ValueError("Не указан Discord Webhook URL")
    tchunks=split_text(text,2000) if text else []
    ibatches=[images[i:i+10] for i in range(0,len(images),10)]
    if not tchunks and not ibatches: return
    discord_one(url,tchunks[0] if tchunks else "",ibatches[0] if ibatches else [])
    for t in tchunks[1:]: discord_one(url,t,[])
    for batch in ibatches[1:]: discord_one(url,"",batch)

class App:
    def __init__(self,root):
        self.root=root; self.cfg=load_cfg(); self.images=[]; self.q=queue.Queue(); self.busy=False
        root.title("Cross-platform Post Sender v2 "); root.geometry("760x760"); root.minsize(620,600)
        self.v={}
        for k in ("telegram_bot_token","telegram_chat_id","discord_webhook_url"):
            self.v[k]=tk.StringVar(value=self.cfg.get(k,""))
        for k in ("telegram_enabled","discord_enabled","clear_after_send","save_draft"):
            self.v[k]=tk.BooleanVar(value=bool(self.cfg.get(k,False)))
        self.ui()
        if self.v["save_draft"].get() and DRAFT_PATH.exists():
            try:self.text.insert("1.0",DRAFT_PATH.read_text(encoding="utf-8"))
            except:pass
        root.bind_all("<Control-Return>",lambda e:self.send())
        root.bind_all("<Command-Return>",lambda e:self.send())
        root.after(150,self.poll); root.protocol("WM_DELETE_WINDOW",self.close)

    def ui(self):
        o=ttk.Frame(self.root,padding=16); o.pack(fill="both",expand=True)
        ttk.Label(o,text=" Cross-platform Post Sender v2",font=("Arial",20,"bold")).pack(anchor="w")
        ttk.Label(o,text="Один пост + картинки → Telegram + Discord").pack(anchor="w",pady=(0,10))
        box=ttk.LabelFrame(o,text="Пост",padding=8); box.pack(fill="both",expand=True)
        self.text=tk.Text(box,height=14,wrap="word",font=("Arial",12),undo=True); self.text.pack(fill="both",expand=True)
        ib=ttk.LabelFrame(o,text="Картинки",padding=8); ib.pack(fill="x",pady=8)
        r=ttk.Frame(ib); r.pack(fill="x")
        ttk.Button(r,text="＋ Добавить картинки",command=self.add_images).pack(side="left")
        ttk.Button(r,text="Удалить выбранные",command=self.remove_images).pack(side="left",padx=6)
        ttk.Button(r,text="Очистить",command=self.clear_images).pack(side="left")
        self.count=ttk.Label(r,text="0 файлов"); self.count.pack(side="right")
        self.list=tk.Listbox(ib,height=4,selectmode="extended"); self.list.pack(fill="x",pady=(8,0))
        d=ttk.LabelFrame(o,text="Куда отправлять",padding=8); d.pack(fill="x")
        ttk.Checkbutton(d,text="Telegram",variable=self.v["telegram_enabled"]).pack(side="left")
        ttk.Checkbutton(d,text="Discord",variable=self.v["discord_enabled"]).pack(side="left",padx=20)
        a=ttk.Frame(o); a.pack(fill="x",pady=8)
        self.sendbtn=ttk.Button(a,text="🚀 Отправить пост",command=self.send); self.sendbtn.pack(side="left",fill="x",expand=True)
        ttk.Button(a,text="Очистить всё",command=self.clear_all).pack(side="left",padx=(8,0))
        s=ttk.LabelFrame(o,text="Настройки",padding=8); s.pack(fill="x")
        ttk.Label(s,text="Telegram Bot Token").pack(anchor="w"); ttk.Entry(s,textvariable=self.v["telegram_bot_token"],show="•").pack(fill="x")
        ttk.Label(s,text="Telegram Chat ID / @канал").pack(anchor="w",pady=(6,0)); ttk.Entry(s,textvariable=self.v["telegram_chat_id"]).pack(fill="x")
        ttk.Label(s,text="Discord Webhook URL").pack(anchor="w",pady=(6,0)); ttk.Entry(s,textvariable=self.v["discord_webhook_url"],show="•").pack(fill="x")
        opts=ttk.Frame(s); opts.pack(fill="x",pady=(8,0))
        ttk.Checkbutton(opts,text="Очищать после успешной отправки",variable=self.v["clear_after_send"]).pack(anchor="w")
        ttk.Checkbutton(opts,text="Сохранять незаконченный текст",variable=self.v["save_draft"]).pack(anchor="w")
        ttk.Button(s,text="Сохранить настройки",command=self.save).pack(anchor="w",pady=(8,0))
        self.status=ttk.Label(o,text="Готово.",relief="sunken",anchor="w",padding=7); self.status.pack(fill="x",pady=(8,0))

    def cfg_now(self):
        return {k:(v.get().strip() if isinstance(v,tk.StringVar) else bool(v.get())) for k,v in self.v.items()}

    def save(self):
        self.cfg=self.cfg_now(); save_cfg(self.cfg); self.status.config(text="✓ Настройки сохранены")

    def add_images(self):
        paths=filedialog.askopenfilenames(title="Выбери картинки",filetypes=[("Изображения","*.png *.jpg *.jpeg *.webp *.gif"),("Все файлы","*.*")])
        for p in paths:
            if p not in self.images:self.images.append(p)
        self.refresh()

    def remove_images(self):
        for i in reversed(self.list.curselection()): self.images.pop(i)
        self.refresh()

    def clear_images(self): self.images=[]; self.refresh()

    def refresh(self):
        self.list.delete(0,"end")
        for p in self.images:self.list.insert("end",Path(p).name)
        self.count.config(text=f"{len(self.images)} файлов")

    def clear_all(self):
        self.text.delete("1.0","end"); self.clear_images()
        try:
            if DRAFT_PATH.exists():DRAFT_PATH.unlink()
        except:pass

    def send(self):
        if self.busy:return "break"
        text=self.text.get("1.0","end-1c").strip(); imgs=list(self.images); cfg=self.cfg_now()
        if not text and not imgs:
            self.status.config(text="⚠ Добавь текст и/или картинки"); return "break"
        if not cfg["telegram_enabled"] and not cfg["discord_enabled"]:
            self.status.config(text="⚠ Выбери Telegram и/или Discord"); return "break"
        save_cfg(cfg); self.busy=True; self.sendbtn.config(state="disabled"); self.status.config(text="Отправляю…")
        def worker():
            ok=[]; err=[]
            if cfg["telegram_enabled"]:
                try: send_tg(cfg,text,imgs); ok.append("Telegram")
                except Exception as e: err.append("Telegram: "+str(e))
            if cfg["discord_enabled"]:
                try: send_dc(cfg,text,imgs); ok.append("Discord")
                except Exception as e: err.append("Discord: "+str(e))
            self.q.put((ok,err,cfg["clear_after_send"]))
        threading.Thread(target=worker,daemon=True).start()
        return "break"

    def poll(self):
        try:
            while True:
                ok,err,clear=self.q.get_nowait(); self.busy=False; self.sendbtn.config(state="normal")
                if ok and not err:
                    self.status.config(text="✓ Отправлено: "+", ".join(ok))
                    if clear:self.clear_all()
                else:self.status.config(text="⚠ "+" | ".join(err))
        except queue.Empty:pass
        self.root.after(150,self.poll)

    def close(self):
        cfg=self.cfg_now(); save_cfg(cfg)
        if cfg["save_draft"]:
            CONFIG_DIR.mkdir(parents=True,exist_ok=True)
            DRAFT_PATH.write_text(self.text.get("1.0","end-1c"),encoding="utf-8")
        self.root.destroy()

root=tk.Tk(); App(root); root.mainloop()
