"""Experimental wallet tab for the VMRX Node & Miner Tk desktop controller.

Wallet cryptography is delegated to a locally launched fork-specific Core
wallet-RPC. Never enter real funds before an independently verified recovery.
"""
from __future__ import annotations

from ui_i18n import tr, bi, set_language, language, translate_widgets

import queue
import threading
from decimal import Decimal
import tkinter as tk
from tkinter import filedialog, messagebox, simpledialog, ttk
import webbrowser

from wallet_backend import WalletError, WalletService, find_wallet_binary, ATOMIC_UNITS
from rpc_client import VMRXRpc, RpcError

URL = "https://randomx.vargamesh.com/"
BG, SURFACE, TEXT, MUTED, CYAN = "#0c1420", "#172332", "#e8f2fa", "#a2b5c6", "#2ed7dc"


def coins(value):
    return f"{Decimal(int(value)) / ATOMIC_UNITS:.12f}".rstrip("0").rstrip(".") or "0"


class WalletPanel(ttk.Frame):
    def __init__(self, parent, mining_address, daemon_port):
        super().__init__(parent)
        self.mining_address = mining_address
        self.daemon_port = daemon_port
        self.service = WalletService()
        self.name = tk.StringVar()
        self.binary = tk.StringVar(value=find_wallet_binary())
        self.wallet_dir = tk.StringVar(value=str(__import__("pathlib").Path.home() / ".vmrx-node" / "wallets"))
        self.active = False
        self.address = tk.StringVar(value=tr("Keine Wallet geöffnet"))
        self.balance = tk.StringVar(value="—")
        self.unlocked = tk.StringVar(value="—")
        self._last_wallet_data = None
        self._last_transfers = {}
        self.height = tk.StringVar(value="—")
        self.status = tk.StringVar(value=tr("Experimentell · Vor jeder Einzahlung die Wiederherstellung testen. Keine größeren Beträge verwenden."))
        self.to_address = tk.StringVar()
        self.to_amount = tk.StringVar()
        self.allow_send = tk.BooleanVar(value=False)
        self.results = queue.Queue()
        self.busy = False
        self._build()
        self.after(120, self._drain)

    def _build(self):
        canvas = tk.Canvas(self, bg=BG, highlightthickness=0)
        scrollbar = ttk.Scrollbar(self, orient="vertical", command=canvas.yview)
        canvas.configure(yscrollcommand=scrollbar.set)
        scrollbar.pack(side="right", fill="y")
        canvas.pack(side="left", fill="both", expand=True)
        body = tk.Frame(canvas, bg=BG)
        canvas.create_window((0, 0), window=body, anchor="nw", tags="content")
        body.bind("<Configure>", lambda e: canvas.configure(scrollregion=canvas.bbox("all")))
        canvas.bind("<Configure>", lambda e: canvas.itemconfigure("content", width=e.width))

        tk.Label(body, text=tr("VMRX Wallet · experimentell"), font=("Segoe UI", 16, "bold"),
                 fg=TEXT, bg=BG).pack(anchor="w", padx=16, pady=(12, 3))
        tk.Label(body, text=tr("Nur lokale VMRX-Wallet-RPC verwenden. Seed niemals auf einer Website eingeben."),
                 fg=MUTED, bg=BG, wraplength=685, justify="left").pack(anchor="w", padx=16)
        tk.Label(body, textvariable=self.status, bg=BG, fg="#ffcb79", justify="left", wraplength=665).pack(anchor="w", padx=16, pady=5)
        top = tk.Frame(body, bg=BG)
        top.pack(fill="x", padx=16, pady=10)
        tk.Label(top, text=tr("Wallet-Dienst"), fg=CYAN, bg=BG, font=("Segoe UI", 10, "bold")).grid(
            row=0, column=0, sticky="w")
        ttk.Entry(top, textvariable=self.binary).grid(row=1, column=0, sticky="ew", padx=(0, 6), pady=4)
        ttk.Button(top, text=tr("Auswählen"), command=lambda: self._choose_file()).grid(row=1, column=1)
        ttk.Button(top, text=tr("Dienst starten"), command=self.start_engine).grid(row=1, column=2, padx=6)
        ttk.Button(top, text=tr("Stop"), command=self.stop_engine).grid(row=1, column=3)
        tk.Label(top, text=tr("Wallet-Ordner"), fg=MUTED, bg=BG).grid(row=2, column=0, sticky="w", pady=(6, 0))
        ttk.Entry(top, textvariable=self.wallet_dir).grid(row=3, column=0, sticky="ew", pady=4, padx=(0, 6))
        ttk.Button(top, text=tr("Ordner"), command=self._choose_folder).grid(row=3, column=1)
        top.columnconfigure(0, weight=1)

        actions = tk.Frame(body, bg=BG)
        actions.pack(fill="x", padx=16, pady=6)
        for index, (label, command) in enumerate((
            (tr("Neu"), self.create_wallet),
            (tr("Wiederherstellen"), self.restore_wallet),
            (tr("Öffnen"), self.open_wallet),
            (tr("Schließen"), self.close_wallet),
            (tr("Seed anzeigen"), self.show_seed),
            (tr("Dateien sichern"), self.backup_wallet),
        )):
            actions.columnconfigure(index % 3, weight=1, uniform="actions")
            ttk.Button(actions, text=label, command=command).grid(row=index // 3, column=index % 3, sticky="ew", padx=3, pady=3)

        summary = tk.Frame(body, bg=SURFACE, padx=16, pady=16, highlightbackground="#2b4357", highlightthickness=1)
        summary.pack(fill="x", padx=16, pady=7)
        tk.Label(summary, text=tr("EMPFANGSADRESSE"), bg=SURFACE, fg=CYAN).pack(anchor="w")
        tk.Label(summary, textvariable=self.address, bg=SURFACE, fg=TEXT, justify="left",
                 wraplength=665, font=("Consolas", 10)).pack(anchor="w", pady=6)
        metrics=tk.Frame(summary,bg=SURFACE);metrics.pack(fill="x",pady=(4,12))
        for i,(label,var) in enumerate((("Gesamtguthaben",self.balance),("Verfügbar",self.unlocked))):
            c=tk.Frame(metrics,bg="#1d2d3d",padx=14,pady=10);c.grid(row=0,column=i,sticky="nsew",padx=4)
            tk.Label(c,text=tr(label),bg="#1d2d3d",fg=MUTED).pack(anchor="w")
            tk.Label(c,textvariable=var,bg="#1d2d3d",fg=CYAN,font=("Segoe UI",16,"bold"),wraplength=280).pack(anchor="w")
            tk.Label(c,text="VMRX",bg="#1d2d3d",fg=MUTED,font=("Segoe UI",9)).pack(anchor="w")
        for n in range(2):metrics.grid_columnconfigure(n,weight=1,uniform="balance")
        row=tk.Frame(summary,bg=SURFACE);row.pack(fill="x")
        for i,(label,cmd) in enumerate((("Aktualisieren",self.refresh),("Kopie der Empfangsadresse",self.copy_address),("Adresse für Mining übernehmen",self.use_for_mining))):
            ttk.Button(row,text=tr(label),command=cmd).grid(row=i//2,column=i%2,sticky="ew",padx=3,pady=3)
        for i in range(2):row.grid_columnconfigure(i,weight=1)
        tk.Label(summary, textvariable=self.height, fg=MUTED, bg=SURFACE).pack(anchor="w", pady=(7, 0))

        send = tk.LabelFrame(body, text=tr("VMRX senden · experimentell und unwiderruflich"),
                             fg=CYAN, bg=BG, padx=14, pady=8)
        send.pack(fill="x", padx=16, pady=7)
        tk.Label(send, text=tr("Zieladresse"), bg=BG, fg=MUTED).grid(row=0, column=0, sticky="w")
        ttk.Entry(send, textvariable=self.to_address).grid(row=0, column=1, sticky="ew", padx=8, pady=4)
        tk.Label(send, text=tr("Betrag (VMRX)"), bg=BG, fg=MUTED).grid(row=1, column=0, sticky="w")
        ttk.Entry(send, textvariable=self.to_amount, width=19).grid(row=1, column=1, sticky="w", padx=8, pady=4)
        tk.Checkbutton(send, text=tr("Ich habe die Wiederherstellung geprüft, verstehe die Risiken und akzeptiere den experimentellen Versand."),
                       variable=self.allow_send, bg=BG, fg=TEXT, activebackground=BG,
                       activeforeground=TEXT, selectcolor=SURFACE, wraplength=650,
                       justify="left").grid(row=2, column=0, columnspan=2, sticky="w", pady=5)
        ttk.Button(send, text=tr("Vorbereiten und Gebühr prüfen"), command=self.send).grid(
            row=3, column=1, sticky="w", padx=8)
        send.columnconfigure(1, weight=1)

        tk.Label(body, text=tr("Transaktionen (bis zu 15 Einträge)"), bg=BG,
                 fg=CYAN, font=("Segoe UI", 10, "bold")).pack(anchor="w", padx=16, pady=(9, 3))
        self.history = tk.Text(body, bg=SURFACE, fg=TEXT, font=("Consolas", 9),
                               height=8, wrap="word", relief="flat")
        self.history.pack(fill="x", padx=16, pady=(0, 7))
        self.history.insert("1.0", tr("Wallet öffnen und aktualisieren, um Transaktionen anzuzeigen."))
        self.history.configure(state="disabled")

        foot = tk.Frame(body, bg=BG)
        foot.pack(fill="x", padx=16, pady=7)
        ttk.Button(foot, text=tr("VMRX-Website"), command=lambda: webbrowser.open_new_tab(URL)).pack(side="left")
        ttk.Button(foot, text=tr("Anleitung"), command=self.guide).pack(side="left", padx=8)


    def retranslate(self):
        translate_widgets(self)
        self.status.set(tr(self.status.get()))
        if not self.active:self.address.set(tr("Keine Wallet geöffnet"))
        if self._last_wallet_data:self._render_snapshot(self._last_wallet_data)
        else:self._update_history(self._last_transfers)

    def copy_address(self):
        if not self.active:
            messagebox.showwarning("VMRX",tr("Keine Adresse verfügbar."));return
        self.clipboard_clear();self.clipboard_append(self.address.get())
        self.status.set(tr("Adresse kopiert."))

    def _render_snapshot(self,data):
        self._last_wallet_data=data
        self.address.set(data["address"])
        self.balance.set(coins(data['balance'].get('balance', 0)))
        self.unlocked.set(coins(data['balance'].get('unlocked_balance',0)))
        h=data['height'].get('height','—');node=data.get('node_height')
        self.height.set(bi(f"Scan-Höhe: {h} / Node: {node if node is not None else '—'}",f"Scan height: {h} / Node: {node if node is not None else '—'}"))
        self._update_history(data.get("transactions",{}))

    def _choose_file(self):
        path = filedialog.askopenfilename(title=tr("VMRX Core wallet-RPC executable"))
        if path:
            self.binary.set(path)

    def _choose_folder(self):
        path = filedialog.askdirectory(title=tr("Local VMRX wallet directory"))
        if path:
            self.wallet_dir.set(path)

    def _operation_name(self,name):
        names={"start":("Dienst starten","Start service"),"stop":("Dienst stoppen","Stop service"),"create":("Wallet erstellen","Create wallet"),"open":("Wallet öffnen","Open wallet"),"restore":("Wallet wiederherstellen","Restore wallet"),"close":("Wallet schließen","Close wallet"),"refresh":("Wallet aktualisieren","Refresh wallet"),"seed":("Seed anzeigen","Show seed"),"backup":("Dateien sichern","Back up files"),"prepare":("Transaktion vorbereiten","Prepare transaction"),"relay":("Transaktion senden","Send transaction")}
        return bi(*names.get(name,(name,name)))

    def _job(self, name, fn):
        if self.busy:
            messagebox.showwarning("VMRX Wallet", tr("Bitte warte, bis der aktuelle Vorgang abgeschlossen ist."))
            return
        self.busy = True
        self.status.set(self._operation_name(name)+" …")
        def run():
            try:
                self.results.put((name, True, fn()))
            except Exception as exc:
                # Backend sanitizes sensitive data. No logging or tracebacks.
                self.results.put((name, False, str(exc) if isinstance(exc, WalletError) else tr("Wallet operation failed. Check the Core logs locally.")))
        threading.Thread(target=run, daemon=True).start()

    def _drain(self):
        try:
            while True:
                name, ok, data = self.results.get_nowait()
                self.busy = False
                if not ok:
                    self.status.set(f"{self._operation_name(name)}: {tr(str(data))}")
                    messagebox.showerror("VMRX Wallet", tr(str(data)))
                    continue
                if name == "start":
                    self.status.set(bi(f"Dienst gestartet (PID {data}). Öffne oder erstelle eine Wallet.",f"Service started (PID {data}). Open or create a wallet."))
                elif name in ("create", "restore", "open"):
                    self.active = True
                    self.address.set(data["address"])
                    self.status.set(bi(f"Wallet {self.name.get()} geöffnet. Seed offline sichern und prüfen.",f"Wallet {self.name.get()} open. Back up and verify seed offline."))
                    self.refresh()
                    if name == "create":
                        messagebox.showwarning(tr("Seed sichern"),
                            tr("Vor dem Empfang „Seed anzeigen“ wählen, offline sichern, "
                            "in einer neuen Datei wiederherstellen und die Adresse vergleichen. "
                            "Die Abweichung bei der Gründer-Wallet bleibt ungeklärt."))
                elif name == "close":
                    self._clear_wallet()
                    self.status.set(tr("Wallet gespeichert und geschlossen."))
                elif name == "stop":
                    self._clear_wallet()
                    self.status.set(tr("Dienst gestoppt."))
                elif name == "refresh":
                    self._render_snapshot(data)
                    self.status.set(tr("Wallet aktualisiert."))
                elif name == "seed":
                    self._seed_window(data)
                elif name == "backup":
                    messagebox.showinfo("VMRX Wallet", bi(f"Wallet und verschlüsselte Schlüssel kopiert und geprüft:\n{data}\n\nSicherung OFFLINE aufbewahren.",f"Wallet + encrypted keys copied and checked:\n{data}\n\nKeep this backup OFFLINE."))
                    self.status.set(tr("Wallet files backed up and hashes verified."))
                elif name == "prepare":
                    amount = coins(data["amount"])
                    fee = coins(data["fee"])
                    recipient = data["recipient"]
                    choice = messagebox.askyesno(tr("Versand endgültig bestätigen"), bi(
                        f"Experimentelle VMRX-Transaktion\n\nBetrag: {amount} VMRX\nNetzwerkgebühr: {fee} VMRX\n\nZieladresse:\n{recipient}\n\nDer Versand ist endgültig. Sind Sicherung und Wiederherstellung geprüft?\n\nJetzt senden?",
                        f"Experimental VMRX transaction\n\nAmount: {amount} VMRX\nNetwork fee: {fee} VMRX\n\nRecipient:\n{recipient}\n\nSending is irreversible. Are your backup and recovery verified?\n\nSend now?"))
                    if choice:
                        metadata = data["metadata"]
                        self._job("relay", lambda: self.service.running_client().relay(metadata))
                    else:
                        self.status.set(tr("Lokal vorbereitet, nicht gesendet."))
                elif name == "relay":
                    self.status.set(bi(f"Transaktion übertragen: {str(data.get('tx_hash', ''))[:64]}",f"Transaction relayed: {str(data.get('tx_hash', ''))[:64]}"))
                    messagebox.showinfo("VMRX Wallet", self.status.get())
                    self.refresh()
        except queue.Empty:
            pass
        self.after(120, self._drain)

    def _clear_wallet(self):
        self.active = False
        self.address.set(tr("Keine Wallet geöffnet"))
        self.balance.set("—")
        self.unlocked.set("—")
        self._last_wallet_data=None
        self.height.set("—")
        self.allow_send.set(False)
        self.to_address.set("")
        self.to_amount.set("")
        self._update_history({})

    def _update_history(self, transfers):
        self._last_transfers=transfers
        rows = []
        types={"in":bi("Eingang","Received"),"out":bi("Ausgang","Sent"),"pending":bi("Ausstehend","Pending"),"pool":bi("Mempool","Mempool"),"failed":bi("Fehlgeschlagen","Failed")}
        for kind in ("in", "out", "pending", "pool", "failed"):
            for tx in (transfers.get(kind) or []):
                rows.append(f"{types[kind]}  ·  {coins(tx.get('amount',0))} VMRX  ·  {tr('Blockhöhe')} {tx.get('height','?')}  ·  {tr('Bestätigungen')}: {tx.get('confirmations','—')}\n{tx.get('txid',tx.get('tx_hash','?'))}")
        self.history.configure(state="normal")
        self.history.delete("1.0", "end")
        self.history.insert("1.0", "\n".join(rows[-15:]) or tr("Keine Transaktionen gefunden."))
        self.history.configure(state="disabled")

    def _require(self):
        if not self.active:
            raise WalletError(tr("Bitte zuerst eine Wallet öffnen."))
        return self.service.running_client()

    def start_engine(self):
        binary, directory = self.binary.get(), self.wallet_dir.get()
        try:
            daemon = int(self.daemon_port.get())
        except ValueError:
            messagebox.showerror("VMRX Wallet", tr("Invalid daemon RPC port"))
            return
        self._job("start", lambda: self.service.start(binary, directory, daemon))

    def stop_engine(self):
        if not messagebox.askyesno("VMRX Wallet", tr("Wallet speichern, schließen und Dienst stoppen?")):
            return
        self._job("stop", lambda: (self.service.stop(), True)[1])

    def _password(self, confirm=False):
        pw = simpledialog.askstring(tr("VMRX encrypted wallet"), tr("Passwort (mindestens 12 Zeichen empfohlen):"), show="*", parent=self)
        if pw is None:
            return None
        if not pw or (confirm and len(pw) < 12):
            messagebox.showerror("VMRX", tr("Passwort eingeben. Für neue Wallets mindestens 12 Zeichen verwenden."))
            return None
        if confirm and simpledialog.askstring(tr("Passwort bestätigen"), tr("Passwort wiederholen:"), show="*", parent=self) != pw:
            messagebox.showerror("VMRX", tr("Die Passwörter stimmen nicht überein."))
            return None
        return pw

    def _wallet_filename(self):
        name = simpledialog.askstring("VMRX Wallet", tr("Dateiname (nur Buchstaben, Ziffern, _ und -):"), parent=self)
        return name.strip() if name else None

    def create_wallet(self):
        name = self._wallet_filename()
        if not name:
            return
        pw = self._password(True)
        if pw is None:
            return
        self.name.set(name)
        self._job("create", lambda: {"address": self.service.running_client().create(name, pw)})

    def open_wallet(self):
        name = self._wallet_filename()
        if not name:
            return
        pw = self._password()
        if pw is None:
            return
        self.name.set(name)
        self._job("open", lambda: {"address": self.service.running_client().open(name, pw)})

    def restore_wallet(self):
        name = self._wallet_filename()
        if not name:
            return
        pw = self._password(True)
        if pw is None:
            return
        popup = tk.Toplevel(self)
        popup.title(tr("Seed wiederherstellen · nur offline"))
        popup.geometry("650x360")
        popup.configure(bg=BG)
        popup.transient(self.winfo_toplevel())
        popup.grab_set()
        tk.Label(popup, text=tr("24/25 Wörter lokal eingeben. Niemals auf Websites oder in Chats einfügen."),
                 bg=BG, fg=TEXT, wraplength=600).pack(padx=14, pady=9)
        seed_box = tk.Text(popup, width=65, height=4, wrap="word")
        seed_box.pack(padx=14, fill="x")
        tk.Label(popup, text=tr("Ursprüngliche Empfangsadresse zum Vergleich (dringend empfohlen)"),
                 bg=BG, fg=MUTED).pack(anchor="w", padx=14, pady=(9, 0))
        expected = ttk.Entry(popup)
        expected.pack(padx=14, fill="x")
        tk.Label(popup, text=tr("Starthöhe (0 = alle Blöcke prüfen)"), bg=BG, fg=MUTED).pack(anchor="w", padx=14, pady=6)
        height = ttk.Entry(popup)
        height.insert(0, "0")
        height.pack(anchor="w", padx=14)
        def submit():
            seed = seed_box.get("1.0", "end").strip()
            want = expected.get().strip()
            try:
                block = int(height.get())
            except ValueError:
                messagebox.showerror("VMRX", tr("Invalid restore height"), parent=popup)
                return
            seed_box.delete("1.0", "end")
            popup.destroy()
            self.name.set(name)
            def job():
                address = self.service.running_client().restore(name, pw, seed, block)
                if want and address != want:
                    # Do not trust a restored wallet when it does not match the original.
                    raise WalletError(f"RECOVERY MISMATCH. Expected {want}; restored {address}. Do not deposit or spend.")
                return {"address": address}
            self._job("restore", job)
        ttk.Button(popup, text=tr("In neuer Datei wiederherstellen"), command=submit).pack(pady=12)

    def close_wallet(self):
        self._job("close", lambda: self._require().close())

    def refresh(self):
        port=self.daemon_port.get()
        def job():
            client=self._require()
            client.refresh()
            node_height=None
            try:
                rpc=VMRXRpc(int(port));rpc.verify_identity();node_height=rpc.info().get("height")
            except (ValueError,RpcError,tk.TclError):pass
            return {"address":client.address(),"balance":client.balance(),"height":client.call("get_height"),"transactions":client.transactions(),"node_height":node_height}
        self._job("refresh", job)

    def show_seed(self):
        if not messagebox.askyesno(tr("PRIVATE SEED"), tr("Geheimen Seed auf diesem Bildschirm anzeigen?\n"
                                   "Sichtschutz sicherstellen. Keine Aufnahmen machen oder hochladen.")):
            return
        self._job("seed", lambda: self._require().seed())

    def _seed_window(self, seed):
        popup = tk.Toplevel(self)
        popup.title(tr("PRIVATE VMRX recovery seed — never share"))
        popup.geometry("650x290")
        popup.configure(bg=BG)
        popup.transient(self.winfo_toplevel())
        popup.grab_set()
        tk.Label(popup, text=tr("Offline aufschreiben. Wörter und Reihenfolge prüfen. Niemals fotografieren, senden oder hochladen."),
                 fg=TEXT, bg=BG, wraplength=610).pack(padx=15, pady=15)
        field = tk.Text(popup, wrap="word", height=5)
        field.insert("1.0", seed)
        field.configure(state="disabled")
        field.pack(fill="x", padx=15)
        def close():
            field.configure(state="normal")
            field.delete("1.0", "end")
            popup.destroy()
        ttk.Button(popup, text=tr("Offline gesichert · ausblenden"), command=close).pack(pady=15)
        popup.protocol("WM_DELETE_WINDOW", close)

    def backup_wallet(self):
        if not self.active:
            messagebox.showerror("VMRX", tr("Bitte zuerst eine Wallet öffnen."))
            return
        folder = filedialog.askdirectory(title=tr("Choose a DIFFERENT empty directory for encrypted wallet backup"))
        if folder:
            self._job("backup", lambda: self.service.backup(self.name.get(), folder))

    def use_for_mining(self):
        if not self.active:
            messagebox.showerror("VMRX", tr("Bitte zuerst eine Wallet öffnen."))
            return
        if messagebox.askyesno("VMRX", tr("Empfangsadresse für CPU-Mining verwenden?\n"
                              "Erst nach erfolgreichem Wiederherstellungstest minen.")):
            self.mining_address.set(self.address.get())
            self.status.set(tr("Adresse ins Mining-Formular übernommen."))

    def send(self):
        if not self.active or not self.allow_send.get():
            messagebox.showerror("VMRX", tr("Wallet öffnen und Risiken des experimentellen Versands bestätigen."))
            return
        recipient, amount = self.to_address.get().strip(), self.to_amount.get().strip()
        if not messagebox.askyesno(tr("Experimental VMRX send"), tr("Wiederherstellung und echte Zahlungen sind nicht unabhängig geprüft. "
                                   "Keine größeren Beträge verwenden. Lokal signieren und zunächst ohne Versand vorbereiten?")):
            return
        self._job("prepare", lambda: self._require().prepare_transfer(recipient, amount))

    def guide(self):
        messagebox.showinfo(tr("Wallet · Anleitung"),
            tr("1. VMRX-Node synchronisieren und Wallet-Dienst starten.\n"
            "2. Neu wählen und ein langes, eigenes Passwort vergeben.\n"
            "3. Seed offline aufschreiben und Dateien separat sichern.\n"
            "4. Wallet schließen. Unter neuem Namen offline ab Höhe 0 wiederherstellen.\n"
            "5. Vollständige Adresse vergleichen. Bei Abweichung sofort stoppen.\n"
            "6. Erst nach erfolgreichem Test die Adresse übernehmen. Versand ist endgültig."))

    def shutdown(self):
        if self.service.child and self.service.child.poll() is None:
            self.service.stop()
