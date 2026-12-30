"""VMRX desktop controller 0.1.5."""
from __future__ import annotations

from ui_i18n import tr, bi, set_language, language, translate_widgets

import os
from pathlib import Path
import queue
import subprocess
import sys
import threading
from datetime import datetime
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

from node_process import find_bundled_daemon, launch_node
from rpc_client import RpcError, VMRXRpc, valid_mining_address
from wallet_ui import WalletPanel, URL

ROOT = Path(getattr(sys, "_MEIPASS", Path(__file__).parent))
BG, SURFACE, SURFACE2 = "#0c1420", "#172332", "#1d2d3d"
TEXT, MUTED, CYAN, GREEN, AMBER = "#e8f2fa", "#a2b5c6", "#2ed7dc", "#63dab5", "#ffcb79"


class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title(bi("VMRX · Node, Miner & Wallet (Beta)", "VMRX · Node, Miner & Wallet (beta)"))
        self.geometry("1120x800")
        self.minsize(790, 580)
        self.configure(bg=BG)
        self.work_queue: queue.Queue = queue.Queue()
        self.child: subprocess.Popen | None = None
        self.poll_pending = False
        self._last_info = None
        self._last_mining = None
        self.last_checked = tk.StringVar(value="—")
        self.connection_detail = tk.StringVar(value=tr("Nicht geprüft"))
        self.rpc_port = tk.StringVar(value="29781")
        self.p2p_port = tk.StringVar(value="29780")
        self.peer = tk.StringVar(value="31.70.81.5:29780")
        self.node_exe = tk.StringVar(value=find_bundled_daemon())
        self.node_dir = tk.StringVar(value=str(Path.home() / ".vmrx-node"))
        self.address = tk.StringVar(value="")
        self.threads = tk.IntVar(value=1)
        self.background_mining = tk.BooleanVar(value=False)
        self.fields = {key: tk.StringVar(value="—") for key in
                       ("height", "difficulty", "peers", "sync", "mining", "speed", "hash", "node", "goal", "remaining", "connections")}
        self.status = tk.StringVar(value=tr("Lokale Verbindung wird geprüft …"))
        self._style()
        self.step = tk.StringVar(value=tr("Verbindung prüfen"))
        self.tip = tk.StringVar(value=tr("Warte auf den lokalen Node …"))
        self.progress = tk.DoubleVar()
        self._build()
        self.rpc_port.trace_add("write", lambda *_: self._display())
        self.after(150, self._drain)
        self.after(300, self._refresh_tick)
        self.protocol("WM_DELETE_WINDOW", self._close)

    def _style(self):
        s = ttk.Style(self)
        s.theme_use("clam")
        s.configure("TNotebook", background=BG, borderwidth=0)
        s.configure("TNotebook.Tab", background=SURFACE, foreground=MUTED,
                    padding=(16, 11), font=("Segoe UI", 10, "bold"))
        s.map("TNotebook.Tab", background=[("selected", SURFACE2)], foreground=[("selected", CYAN)])
        s.configure("TFrame", background=BG)
        s.configure("Surface.TFrame", background=SURFACE)
        s.configure("TLabel", background=BG, foreground=TEXT, font=("Segoe UI", 10))
        s.configure("Muted.TLabel", background=BG, foreground=MUTED, font=("Segoe UI", 10))
        s.configure("Header.TLabel", background=BG, foreground=TEXT, font=("Segoe UI Semibold", 22))
        s.configure("Subheader.TLabel", background=BG, foreground=CYAN, font=("Segoe UI", 11, "bold"))
        s.configure("TEntry", padding=6, foreground="#102232", fieldbackground="#eef7fb")
        s.configure("TButton", padding=(12, 8), font=("Segoe UI", 10))
        s.configure("TCheckbutton", background=BG, foreground=TEXT)
        s.map("TCheckbutton", foreground=[("disabled", MUTED)])

        s.configure("TButton", background=SURFACE2, foreground=TEXT, borderwidth=0)
        s.map("TButton", background=[("active", "#35516a")], foreground=[("disabled", MUTED)])
        s.configure("Primary.TButton", background=CYAN, foreground=BG, font=("Segoe UI", 10, "bold"))
        s.map("Primary.TButton", background=[("active", GREEN)])
        s.configure("Horizontal.TProgressbar", background=CYAN, troughcolor=SURFACE2, borderwidth=0)
        s.map("TCheckbutton", background=[("active", SURFACE2)])

    def _page(self, title):
        page = ttk.Frame(self.tabs)
        self.tabs.add(page, text=title)
        canvas = tk.Canvas(page, bg=BG, highlightthickness=0)
        scroll = ttk.Scrollbar(page, command=canvas.yview)
        scroll.pack(side="right", fill="y")
        canvas.configure(yscrollcommand=scroll.set)
        canvas.pack(fill="both", expand=True)
        body = ttk.Frame(canvas)
        window = canvas.create_window(0, 0, window=body, anchor="nw")
        canvas.bind("<Configure>", lambda e: canvas.itemconfigure(window, width=e.width))
        body.bind("<Configure>", lambda e: canvas.configure(scrollregion=canvas.bbox("all")))
        return body

    def _wheel(self, event):
        widget = event.widget
        while isinstance(widget, tk.Misc) and widget != self:
            if isinstance(widget, (tk.Text, ttk.Spinbox)):
                return
            if isinstance(widget, tk.Canvas):
                if widget.yview() != (0.0, 1.0):
                    widget.yview_scroll(-1 if event.num == 4 or event.delta > 0 else 1, "units")
                return
            widget = widget.master

    def _build(self):
        bar = tk.Frame(self, bg=BG)
        bar.pack(fill="x", padx=28, pady=(21, 15))
        try:
            self.app_icon = tk.PhotoImage(file=str(ROOT / "assets" / "vmrx-logo.png"))
            self.brand_icon = self.app_icon.subsample(
                max(1, (self.app_icon.width() + 51) // 52),
                max(1, (self.app_icon.height() + 51) // 52),
            )
            tk.Label(bar, image=self.brand_icon, bg=BG).pack(side="left", padx=(0, 14))
            self.iconphoto(True, self.app_icon)
        except tk.TclError:
            tk.Label(bar, text="◆", fg=CYAN, bg=BG, font=("Segoe UI", 30, "bold")).pack(side="left", padx=(0, 14))
        titles = tk.Frame(bar, bg=BG)
        titles.pack(side="left")
        tk.Label(titles, text="VMRX", fg=TEXT, bg=BG, font=("Segoe UI", 25, "bold")).pack(anchor="w")
        tk.Label(titles, text="VARGAMESH RX  /  RANDOMX MAINNET", fg=CYAN, bg=BG,
                 font=("Segoe UI", 9, "bold")).pack(anchor="w")
        right = tk.Frame(bar, bg=BG)
        right.pack(side="right")
        tk.Label(right, text=tr("GUI v0.1.5 · Wallet Beta"), bg=SURFACE, fg=CYAN,
                 font=("Segoe UI", 9, "bold"), padx=12, pady=7).pack(side="top", anchor="e")
        self.lang_choice = ttk.Combobox(right, values=("Deutsch", "English"), state="readonly", width=12)
        self.lang_choice.set("Deutsch" if language()=="de" else "English")
        self.lang_choice.pack(side="top", anchor="e", pady=(6,0))
        self.lang_choice.bind("<<ComboboxSelected>>", self._change_language)
        self.tabs = ttk.Notebook(self)
        self.tabs.pack(fill="both", expand=True, padx=24)
        dashboard = self._page(tr("Übersicht"))
        node = self._page(tr("Node"))
        mining = self._page(tr("CPU-Mining"))
        wallet = ttk.Frame(self.tabs)
        self.tabs.add(wallet, text=tr("Wallet (Beta)"))
        about = self._page(tr("Anleitung & Hilfe"))
        for event in ("<MouseWheel>", "<Button-4>", "<Button-5>"):
            self.bind(event, self._wheel)
        self._dashboard(dashboard)
        self._mining(mining)
        self._node(node)
        self.wallet_panel = WalletPanel(wallet, self.address, self.rpc_port)
        self.wallet_panel.pack(fill="both", expand=True)
        self._about(about)
        bottom = tk.Frame(self, bg=BG)
        bottom.pack(fill="x", padx=30, pady=12)
        tk.Label(bottom, textvariable=self.status, bg=BG, fg=MUTED,
                 wraplength=700, anchor="w", justify="left",
                 font=("Segoe UI", 9)).pack(side="left", fill="x", expand=True)
        ttk.Button(bottom, text=tr("Aktualisieren"), command=self.refresh).pack(side="right")

    def _change_language(self, _event=None):
        set_language("en" if self.lang_choice.get()=="English" else "de")
        translate_widgets(self)
        self.title(bi("VMRX · Node, Miner & Wallet (Beta)", "VMRX · Node, Miner & Wallet (beta)"))
        self.wallet_panel.retranslate()
        self._display(self._last_info, self._last_mining)

    def _heading(self, parent, title, text):
        tk.Label(parent, text=title, bg=BG, fg=TEXT,
                 font=("Segoe UI", 16, "bold")).pack(anchor="w", padx=14, pady=(23, 5))
        tk.Label(parent, text=text, bg=BG, fg=MUTED,
                 font=("Segoe UI", 10), wraplength=690, justify="left").pack(anchor="w", padx=14)

    def _card(self, parent, title, variable, color=TEXT):
        frame = tk.Frame(parent, bg=SURFACE, padx=16, pady=14, highlightbackground="#2b4357", highlightthickness=1)
        tk.Label(frame, text=title, bg=SURFACE, fg=MUTED,
                 font=("Segoe UI", 9, "bold")).pack(anchor="w")
        tk.Label(frame, textvariable=variable, bg=SURFACE, fg=color,
                 font=("Segoe UI", 19, "bold"), wraplength=230).pack(anchor="w", pady=(9, 0))
        return frame

    def _dashboard(self, frame):
        # Primary state and next recommended action, independent of wallet or miner.
        panel = tk.Frame(frame, bg=SURFACE, padx=22, pady=18, highlightbackground="#325567", highlightthickness=1)
        panel.pack(fill="x", padx=20, pady=(20, 0))
        top = tk.Frame(panel, bg=SURFACE); top.pack(fill="x")
        tk.Label(top, text=tr("STATUS"), bg=SURFACE, fg=CYAN, font=("Segoe UI", 9,"bold")).pack(side="left")
        tk.Label(top, text=tr("Live-Daten · alle 5 Sekunden"), bg=SURFACE, fg=MUTED, font=("Segoe UI",9)).pack(side="right")
        tk.Label(panel, textvariable=self.step, fg=TEXT, bg=SURFACE, font=("Segoe UI", 19, "bold"), wraplength=680, justify="left").pack(anchor="w", pady=(6,4))
        tk.Label(panel, textvariable=self.tip, fg=MUTED, bg=SURFACE, wraplength=650, justify="left").pack(anchor="w", pady=(0,12))
        ttk.Progressbar(panel, variable=self.progress, maximum=100, length=200).pack(fill="x", pady=(0,8))
        actions=tk.Frame(panel,bg=SURFACE);actions.pack(fill="x")
        self.next_button = ttk.Button(actions, style="Primary.TButton", text=tr("Zum Node"), command=lambda: self.tabs.select(1))
        self.next_button.pack(side="right")
        tk.Label(actions,textvariable=self.connection_detail,bg=SURFACE,fg=CYAN,wraplength=430,justify="left").pack(side="left",fill="x",expand=True)
        cards = tk.Frame(frame, bg=BG); cards.pack(fill="both", expand=False, padx=14, pady=(14,6))
        for i,(label,key,color) in enumerate([
            ("Blockhöhe","height",TEXT),("Synchronisierung","sync",GREEN),("Peers","peers",CYAN),
            ("Zielhöhe","goal",TEXT),("Fehlende Blöcke","remaining",TEXT),("Eingehend / ausgehend","connections",CYAN),
            ("Schwierigkeit","difficulty",TEXT),("CPU-Mining","mining",TEXT),("Hashrate","speed",CYAN)]):
            card=self._card(cards,tr(label),self.fields[key],color)
            card.grid(row=i//3,column=i%3,sticky="nsew",padx=7,pady=6)
        for c in range(3): cards.grid_columnconfigure(c,weight=1,uniform="stats")
        details=tk.Frame(frame,bg=SURFACE,padx=16,pady=12);details.pack(fill="x",padx=20,pady=(4,9))
        tk.Label(details,text=tr("Node-Verwaltung"),bg=SURFACE,fg=MUTED).grid(row=0,column=0,sticky="w")
        tk.Label(details,textvariable=self.fields["node"],bg=SURFACE,fg=TEXT).grid(row=0,column=1,sticky="w",padx=14)
        tk.Label(details,text=tr("Letzte Prüfung"),bg=SURFACE,fg=MUTED).grid(row=1,column=0,sticky="w")
        tk.Label(details,textvariable=self.last_checked,bg=SURFACE,fg=TEXT).grid(row=1,column=1,sticky="w",padx=14)
        tk.Label(details,text=tr("LETZTER BLOCKHASH"),bg=SURFACE,fg=MUTED,font=("Segoe UI",9,"bold")).grid(row=2,column=0,columnspan=2,sticky="w",pady=(10,0))
        tk.Label(details,textvariable=self.fields["hash"],fg=CYAN,bg=SURFACE,font=("Consolas",10),wraplength=670,justify="left").grid(row=3,column=0,columnspan=2,sticky="w")
        tk.Label(frame,text=tr("ERSTE SCHRITTE"),fg=MUTED,bg=BG,font=("Segoe UI",9,"bold")).pack(anchor="w",padx=22,pady=(10,4))
        steps=tk.Frame(frame,bg=BG);steps.pack(fill="x",padx=20,pady=(0,18))
        for i,(text,tab) in enumerate((("1. Node starten",1),("2. Synchronisieren",0),("3. Wallet sichern",3),("4. Mining starten",2))):
            ttk.Button(steps,text=tr(text),command=lambda n=tab:self.tabs.select(n)).grid(row=i//2,column=i%2,sticky="ew",padx=3,pady=3)
        for c in range(2):steps.grid_columnconfigure(c,weight=1)

    def _field(self, parent, row, text, variable, browse=None):
        tk.Label(parent, text=text, bg=BG, fg=MUTED, font=("Segoe UI", 10)).grid(
            row=row, column=0, sticky="w", pady=10)
        entry = ttk.Entry(parent, textvariable=variable, width=24)
        entry.grid(row=row, column=1, sticky="ew", padx=(16, 8), pady=10)
        if browse is not None:
            ttk.Button(parent, text=tr("Auswählen"), command=browse).grid(row=row, column=2, padx=5)
        parent.columnconfigure(1, weight=1)

    def _mining(self, frame):
        self._heading(frame, tr("CPU-Mining"), tr("Beginne mit einem Thread. Prüfe deine vollständige Empfangsadresse und die Wiederherstellung deiner Wallet vor dem Start."))
        tk.Label(frame, textvariable=self.tip, fg=CYAN, bg=BG, wraplength=700, justify="left").pack(anchor="w", padx=14, pady=8)
        form = tk.Frame(frame, bg=BG)
        form.pack(fill="x", padx=18, pady=22)
        self._field(form, 0, tr("VMRX-Empfangsadresse"), self.address)
        tk.Label(form, text=tr("CPU-Threads"), bg=BG, fg=MUTED).grid(row=1, column=0, sticky="w", pady=12)
        spin = ttk.Spinbox(form, from_=1, to=min(os.cpu_count() or 1, 64), width=8, textvariable=self.threads)
        spin.grid(row=1, column=1, sticky="w", padx=16, pady=10)
        ttk.Checkbutton(form, text=tr("Hintergrundmodus des Nodes verwenden"), variable=self.background_mining).grid(
            row=2, column=1, sticky="w", padx=16, pady=10)
        buttons = tk.Frame(frame, bg=BG)
        buttons.pack(anchor="w", padx=18)
        self.start_mining_button=ttk.Button(buttons, style="Primary.TButton", text=tr("Mining starten"), command=self.start_mining, state="disabled")
        self.start_mining_button.pack(side="left", padx=(0, 12))
        ttk.Button(buttons, text=tr("Mining stoppen"), command=self.stop_mining).pack(side="left")
        tk.Label(frame, text=tr("Mining ist kein garantierter Ertrag.")+"\n"+tr("Mining läuft im Node und kann viel Strom verbrauchen. Stopp beendet sämtliches Mining auf diesem Node."),
                 bg=BG, fg=AMBER, justify="left", wraplength=700).pack(anchor="w", padx=18, pady=24)

    def _node(self, frame):
        self._heading(frame, tr("Lokaler Node"), tr("Wähle einen separat geprüften VMRX Core (vmrxd). Ist er eingetragen? Dann kannst du mit den Vorgaben starten. Ändere Ports und Peer nur bei Bedarf."))
        form = tk.Frame(frame, bg=BG)
        form.pack(fill="x", padx=18, pady=(14, 6))
        self._field(form, 0, tr("RPC-Port (lokal)"), self.rpc_port)
        self._field(form, 1, tr("Node-Programm"), self.node_exe,
                    browse=lambda: self._browse_file(self.node_exe))
        self._field(form, 2, tr("Datenordner"), self.node_dir,
                    browse=lambda: self._browse_dir(self.node_dir))
        self._field(form, 3, tr("P2P-Port (lokal)"), self.p2p_port)
        self._field(form, 4, tr("VMRX-Peer (optional)"), self.peer)
        actions = tk.Frame(frame, bg=BG)
        actions.pack(anchor="w", padx=18, pady=14)
        ttk.Button(actions, style="Primary.TButton", text=tr("Node starten"), command=self.start_node).pack(side="left", padx=(0, 12))
        ttk.Button(actions, text=tr("Eigenen Node stoppen"), command=self.stop_node).pack(side="left")
        tk.Label(frame, text=tr("Ein leeres Peer-Feld isoliert den Node. RPC und P2P lauschen nur lokal. "
                 "Bevorzugte Peers sind 31.70.81.5:29780 und 217.154.93.20:29780. Verfügbarkeit ohne Gewähr."),
                 bg=BG, fg=AMBER, justify="left", wraplength=690).pack(anchor="w", padx=18, pady=10)

    def _about(self, frame):
        for heading, body in (
            (tr("01   Node verbinden"), tr("Unter Node → Node starten wählen. Fehlt das Programm, den separat geprüften VMRX Core auswählen: vmrxd.exe oder vmrxd. Nur ein eigenes VMRX-Datenverzeichnis verwenden.")),
            (tr("02   Synchronisierung abwarten"), tr("Die Übersicht aktualisiert sich alle fünf Sekunden. Bei 0 Peers Internet und Peer-Feld prüfen. Bei Offline den RPC-Port (29781) und vmrx-node.log im Datenordner prüfen. Die Blockhöhe mit einer unabhängigen VMRX-Quelle abgleichen.")),
            (tr("03   Wallet absichern"), tr("Wallet (Beta) → Dienst starten → Neu. Seed offline aufschreiben, verschlüsselte Dateien sichern und unter neuem Namen ab Höhe 0 wiederherstellen. Adressen vollständig vergleichen. Seeds und Passwörter niemals weitergeben.")),
            (tr("04   Mining steuern"), tr("Geprüfte Adresse übernehmen, Threads wählen und Start bestätigen. Bei BUSY die Synchronisierung abwarten. Zum Beenden Mining stoppen, Wallet schließen, Dienst stoppen und den eigenen Node stoppen.")),
            (tr("Wallet-Beta · Risiken"), tr("Kein unabhängiges Audit. Echte Zahlungstests und die Wiederherstellung der Gründer-Wallet sind ungeklärt. Keine größeren Beträge einzahlen. Überweisungen sind endgültig.")),
            (tr("VMRX · RandomX"), tr("Eigenständiges Netzwerk, getrennt von Monero und VMESH. Blockziel 120 Sekunden. Block 1 enthält 200.000 VMRX Gründeranteil. Die Grundbelohnung sinkt bis zur späteren Untergrenze von 0,6 VMRX. Keine feste Obergrenze. Mining-Ausgaben reifen nach 60 Blöcken.")),
        ):
            self._heading(frame, heading, body)
        import webbrowser
        ttk.Button(frame, text=tr("Projektseite im Browser öffnen"),
                   command=lambda: webbrowser.open_new_tab(URL)).pack(anchor="w", padx=14, pady=18)

    def _browse_file(self, var):
        value = filedialog.askopenfilename(title=tr("Choose VMRX daemon (vmrxd/monerod)"))
        if value:
            var.set(value)

    def _browse_dir(self, var):
        value = filedialog.askdirectory(title=tr("Choose VMRX blockchain data directory"))
        if value:
            var.set(value)

    def _task(self, name, func):
        def wrapped():
            try:
                self.work_queue.put((name, True, func()))
            except Exception as exc:
                self.work_queue.put((name, False, str(exc)))
        threading.Thread(target=wrapped, daemon=True).start()

    def _refresh_tick(self):
        self.refresh()
        self.after(5000, self._refresh_tick)

    def refresh(self):
        if self.poll_pending:
            return
        try:
            endpoint = self.rpc_port.get().strip()
            port = int(endpoint)
            client = VMRXRpc(port)
        except ValueError as exc:
            self.status.set(bi(f"Ungültiger RPC-Port: {exc}",f"Invalid RPC port: {exc}"))
            return
        self.poll_pending = True
        def read():
            client.verify_identity()
            info = client.info()
            try:
                mining = client.mining_status()
            except RpcError:
                mining = {}
            return endpoint, info, mining
        self._task("poll", read)

    def _display(self, info=None, mining=None):
        self._last_info, self._last_mining = info, mining
        for field in self.fields.values():
            field.set("—")
        self.progress.set(0)
        port = self.rpc_port.get()
        target_tab, action = 1, tr("Zum Node")
        self.start_mining_button.configure(state="disabled")
        self.connection_detail.set(tr("Keine Verbindung"))
        self.fields["node"].set(tr("Eigener Node") if self.child and self.child.poll() is None else tr("Nicht geprüft"))
        if info is None:
            owned = self.child and self.child.poll() is None
            title = tr("Node startet oder antwortet noch nicht") if owned else tr("Node nicht erreichbar")
            tip = tr("Prüfe den RPC-Port und bei Bedarf vmrx-node.log.") if owned else tr("Öffne den Node-Bereich und starte den lokalen VMRX Core.")
            self.status.set(f"{tr('Offline')}   ·   127.0.0.1:{port}")
        else:
            peers = sum(int(info.get(k + "_connections_count") or 0) for k in ("incoming", "outgoing"))
            height = int(info.get("height") or 0)
            goal = int(info.get("target_height") or 0)
            ready = peers > 0 and bool(info.get("synchronized")) and not bool(info.get("busy_syncing"))
            self.connection_detail.set(tr("Nur Mainnet · Genesis geprüft"))
            self.fields["goal"].set(str(goal) if goal > 0 else "—")
            self.fields["remaining"].set(str(max(0,goal-height)) if goal > 0 else ("0" if ready else "—"))
            self.fields["connections"].set(f"{info.get('incoming_connections_count',0)} / {info.get('outgoing_connections_count',0)}")
            self.fields["node"].set(tr("Eigener Node") if self.child and self.child.poll() is None else tr("Externer Node"))
            if ready:self.start_mining_button.configure(state="normal")
            self.fields["height"].set(str(height))
            self.fields["peers"].set(str(peers))
            self.fields["difficulty"].set(str(info.get("difficulty", "—")))
            self.fields["hash"].set(str(info.get("top_block_hash", "—")))
            if mining and "active" in mining:
                self.fields["mining"].set(tr("Aktiv") if mining["active"] else tr("Inaktiv"))
                self.fields["speed"].set(f"{mining.get('speed', 0)} H/s")
            self.status.set(f"{tr('Verbunden')}   ·   127.0.0.1:{port}")
            if not peers:
                title, tip = tr("Keine Peers"), tr("Mining gesperrt. Prüfe Internet und Peer-Eintrag im Node-Bereich.")
                sync = tr("Isoliert")
            elif not ready:
                title = tr("Blockchain wird synchronisiert")
                tip = bi(f"{height} von {goal} Blöcken geladen.",f"{height} of {goal} blocks loaded.") if goal > height else tr("Warte auf die Bestätigung durch den Node.")
                sync = tr("Läuft")
                if goal > height:
                    self.progress.set(min(99.9, height * 100 / goal))
                    sync = f"{self.progress.get():.1f} %"
                target_tab, action = 4, tr("Zur Anleitung")
            else:
                self.progress.set(100)
                sync = tr("Synchron")
                target_tab, action = 2, tr("Zum Mining")
                title, tip = tr("Node synchron"), tr("Prüfe Blockhöhe und Empfangsadresse vor dem Mining.")
                if mining and mining.get("active"):
                    title, tip = tr("Mining läuft"), tr("Im Mining-Bereich kannst du das CPU-Mining stoppen.")
            self.fields["sync"].set(sync)
        self.step.set(title)
        self.tip.set(tip)
        self.next_button.configure(text=action, command=lambda: self.tabs.select(target_tab))

    def _drain(self):
        try:
            while True:
                task, ok, data = self.work_queue.get_nowait()
                if task == "poll":
                    self.poll_pending = False
                    self.last_checked.set(datetime.now().strftime("%H:%M:%S"))
                    if ok and data[0] == self.rpc_port.get().strip():
                        self._display(*data[1:])
                    else:
                        self._display()
                        if not ok and "genesis" in str(data).lower():
                            self.tip.set(tr("Kein verifizierter VMRX-Mainnet Node. RPC prüfen."))
                else:
                    if ok:
                        self.status.set(tr(str(data)))
                        messagebox.showinfo("VMRX", tr(str(data)))
                        self.refresh()
                    else:
                        self.status.set(tr("Fehler")+": " + str(data)[:110])
                        messagebox.showerror("VMRX", str(data))
        except queue.Empty:
            pass
        self.after(150, self._drain)

    def start_mining(self):
        address = self.address.get().strip()
        if not valid_mining_address(address):
            messagebox.showerror("VMRX", tr("Ungültiges Format. Prüfe die vollständige VMRX-Adresse."))
            return
        try:
            threads = int(self.threads.get())
            port = int(self.rpc_port.get())
            if not (1 <= threads <= min(os.cpu_count() or 1, 64)):
                raise ValueError(tr("Invalid CPU thread count"))
        except (ValueError, tk.TclError):
            messagebox.showerror("VMRX", tr("Bitte CPU-Threads und RPC-Port prüfen."))
            return
        if not messagebox.askyesno(tr("CPU-Mining starten?"), bi(f"Mit {threads} Thread(s) für diese Adresse minen?\n{address}\nAdresse prüfen. CPU-Last und Stromverbrauch können stark steigen.", f"Mine with {threads} thread(s) to this address?\n{address}\nCheck address. CPU load and electricity consumption can increase substantially.")):
            return
        background = bool(self.background_mining.get())
        def job():
            rpc = VMRXRpc(port)
            rpc.verify_identity()
            info = rpc.info()
            peers = int(info.get("incoming_connections_count") or 0) + int(info.get("outgoing_connections_count") or 0)
            if peers < 1:
                raise RpcError("VMRX node is ISOLATED (0 peers); refusing to mine without a confirmed mainnet peer")
            if not info.get("synchronized") or info.get("busy_syncing"):
                raise RpcError("Daemon is not synchronized with VMRX mainnet; mining would return BUSY")
            rpc.start_mining(address, threads, background)
            return "CPU mining started successfully"
        self._task("action", job)

    def stop_mining(self):
        if not messagebox.askyesno(tr("Mining stoppen?"), tr("CPU-Mining auf dem verbundenen Node stoppen?\nDas betrifft alle Miner auf diesem Node.")):
            return
        try:
            port = int(self.rpc_port.get())
        except ValueError:
            return
        def job():
            rpc=VMRXRpc(port);rpc.verify_identity();rpc.stop_mining();return tr("Mining gestoppt")
        self._task("action", job)

    def start_node(self):
        if self.child and self.child.poll() is None:
            messagebox.showinfo("VMRX", tr("Der eigene Node läuft bereits."))
            return
        try:
            rpc_port, p2p_port = int(self.rpc_port.get()), int(self.p2p_port.get())
            # This app never launches remote-access RPC.
            self.child = launch_node(self.node_exe.get(), self.node_dir.get(),
                                     rpc_port, p2p_port, self.peer.get())
            self.status.set(bi(f"VMRX-Node gestartet (PID {self.child.pid})",f"VMRX local node launched (PID {self.child.pid})"))
            self.tabs.select(0)
            self._display()
            self.refresh()
        except Exception as e:
            messagebox.showerror("VMRX", bi(f"Node konnte nicht starten: {e}",f"Node failed to start: {e}"))

    def stop_node(self):
        if not self.child or self.child.poll() is not None:
            messagebox.showinfo("VMRX", tr("Kein eigener Node aktiv. Externe Dienste werden nicht gestoppt."))
            return
        if not messagebox.askyesno(tr("Node stoppen?"), tr("Den von dieser Anwendung gestarteten Node stoppen?")):
            return
        child = self.child
        self._task("action", lambda: self._terminate_owned(child))

    @staticmethod
    def _terminate_owned(child: subprocess.Popen) -> str:
        child.terminate()
        try:
            child.wait(timeout=12)
            return tr("Eigener Node gestoppt")
        except subprocess.TimeoutExpired:
            return tr("Daemon did not stop within 12 seconds. Inspect logs; no forced kill was performed.")

    def _close(self):
        if self.child and self.child.poll() is None:
            messagebox.showwarning("VMRX", tr("Bitte zuerst unter Node den eigenen Node stoppen."))
            return
        try:
            self.wallet_panel.shutdown()
        except Exception as exc:
            messagebox.showerror("VMRX Wallet", bi(f"Wallet-Dienst konnte nicht sicher beendet werden: {exc}",f"Wallet engine did not stop safely: {exc}"))
            return
        self.destroy()


def self_test():
    """Smoke real Tk widgets and bilingual switching without starting node or wallet RPC."""
    set_language("de")
    ui=App();ui.withdraw()
    try:
        ui.update_idletasks()
        assert ui.tabs.tab(0,"text")=="Übersicht"
        assert ui.child is None and ui.wallet_panel.service.child is None
        ui._display({"height":50,"target_height":100,"outgoing_connections_count":2,"incoming_connections_count":0,"synchronized":False},{"active":False,"speed":0})
        assert ui.fields["remaining"].get()=="50"
        assert "disabled" in ui.start_mining_button.state()
        ui._display({"height":100,"target_height":0,"incoming_connections_count":1,"outgoing_connections_count":2,"synchronized":True},{"active":False,"speed":0})
        assert "disabled" not in ui.start_mining_button.state()
        original_wallet=ui.wallet_panel.service
        ui.lang_choice.set("English");ui._change_language();ui.update_idletasks()
        assert ui.tabs.tab(0,"text")=="Overview"
        assert ui.fields["sync"].get()=="Synced"
        assert ui.wallet_panel.service is original_wallet
        ui._display()
        assert "disabled" in ui.start_mining_button.state()
        ui.lang_choice.set("Deutsch");ui._change_language();ui.update_idletasks()
        assert ui.tabs.tab(0,"text")=="Übersicht"
        assert ui.child is None and ui.wallet_panel.service.child is None
    finally:
        ui.destroy();set_language("de")


if __name__ == "__main__":
    if "--self-test" in sys.argv:
        self_test()
    else:
        App().mainloop()
