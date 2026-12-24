import tkinter as tk
from tkinter import ttk, messagebox
from src.agents.pipeline import AgentsPipeline
from src.config import TradingMode, ValidationReport
from src.exchange.mt5_client import Candle, MT5Client


class BtcAgentsDesktopApp:
    def __init__(self, root: tk.Tk) -> None:
        self.root = root
        self.root.title("BTC Agents — Console MT5 (FR)")
        self.root.geometry("980x640")

        self.client = MT5Client(symbol="BTCUSD", default_mode=TradingMode.PAPER)
        self.pipeline = AgentsPipeline(self.client)
        self.candles_m5: list[Candle] = []

        self._build_ui()

    def _build_ui(self) -> None:
        top = ttk.Frame(self.root, padding=8)
        top.pack(fill=tk.X)

        ttk.Label(top, text="Symbole :").pack(side=tk.LEFT)
        self.symbol_var = tk.StringVar(value="BTCUSD")
        ttk.Entry(top, textvariable=self.symbol_var, width=10).pack(side=tk.LEFT, padx=4)

        ttk.Label(top, text="Login :").pack(side=tk.LEFT)
        self.login_var = tk.StringVar()
        ttk.Entry(top, textvariable=self.login_var, width=12).pack(side=tk.LEFT, padx=4)

        ttk.Label(top, text="Serveur :").pack(side=tk.LEFT)
        self.server_var = tk.StringVar()
        ttk.Entry(top, textvariable=self.server_var, width=16).pack(side=tk.LEFT, padx=4)

        ttk.Label(top, text="Mode :").pack(side=tk.LEFT)
        self.mode_var = tk.StringVar(value=TradingMode.PAPER.value)
        mode_combo = ttk.Combobox(
            top,
            textvariable=self.mode_var,
            values=[m.value for m in TradingMode],
            width=9,
            state="readonly",
        )
        mode_combo.pack(side=tk.LEFT, padx=4)
        mode_combo.bind("<<ComboboxSelected>>", self._on_mode_change)

        ttk.Button(top, text="Connexion MT5", command=self._connect_mt5).pack(side=tk.LEFT, padx=4)
        ttk.Button(top, text="Cycle Agents", command=self._run_cycle).pack(side=tk.LEFT, padx=4)

        stop_btn = tk.Button(
            top,
            text="STOP",
            bg="#b91c1c",
            fg="white",
            font=("TkDefaultFont", 10, "bold"),
            command=self._stop,
        )
        stop_btn.pack(side=tk.RIGHT, padx=4)

        status = ttk.Frame(self.root, padding=(8, 2))
        status.pack(fill=tk.X)
        self.status_lbl = ttk.Label(status, text="Position : Aucune | P&L jour : 0.00% | Capital : 1000.00 USDT")
        self.status_lbl.pack(side=tk.LEFT)

        self.canvas = tk.Canvas(self.root, height=250, bg="#111827")
        self.canvas.pack(fill=tk.X, padx=8, pady=6)

        log_frame = ttk.LabelFrame(self.root, text="Journal des décisions des agents", padding=6)
        log_frame.pack(fill=tk.BOTH, expand=True, padx=8, pady=6)

        self.log_text = tk.Text(log_frame, state=tk.DISABLED, wrap=tk.WORD)
        self.log_text.pack(fill=tk.BOTH, expand=True)

    def _on_mode_change(self, _event: object) -> None:
        selected = TradingMode(self.mode_var.get())
        if selected == TradingMode.REEL:
            messagebox.showwarning(
                "Mode réel verrouillé",
                "Le mode réel reste bloqué par l'agent Risque tant que la validation n'est pas atteinte.",
            )
        self.client.mode = selected

    def _connect_mt5(self) -> None:
        self.client.symbol = self.symbol_var.get().strip() or "BTCUSD"
        login_raw = self.login_var.get().strip()
        login = int(login_raw) if login_raw.isdigit() else None
        server = self.server_var.get().strip() or None
        ok, msg = self.client.connect(login=login, server=server)
        self._append_log(f"[MT5] {'OK' if ok else 'ERREUR'} — {msg}")

    def _draw_candles(self, candles: list[Candle]) -> None:
        self.canvas.delete("all")
        if not candles:
            return
        w = max(self.canvas.winfo_width(), 400)
        h = max(self.canvas.winfo_height(), 200)
        subset = candles[-60:]
        lows = min(c.low for c in subset)
        highs = max(c.high for c in subset)
        span = max(highs - lows, 1e-6)
        step = w / max(len(subset), 1)

        for i, c in enumerate(subset):
            x = i * step + step * 0.5
            y_high = h - ((c.high - lows) / span) * (h - 24) - 12
            y_low = h - ((c.low - lows) / span) * (h - 24) - 12
            y_open = h - ((c.open - lows) / span) * (h - 24) - 12
            y_close = h - ((c.close - lows) / span) * (h - 24) - 12
            color = "#22c55e" if c.close >= c.open else "#ef4444"
            self.canvas.create_line(x, y_high, x, y_low, fill=color)
            self.canvas.create_rectangle(x - step * 0.3, min(y_open, y_close), x + step * 0.3, max(y_open, y_close), fill=color, outline=color)

    def _run_cycle(self) -> None:
        m15 = self.client.fetch_candles("M15", 40)
        m5 = self.client.fetch_candles("M5", 80)
        self.candles_m5 = m5
        self._draw_candles(self.candles_m5)

        report = ValidationReport(0, 0.0, 0.0, 1.0, False)
        self.pipeline.run_cycle(m15, m5, report=report)

        for entry in self.pipeline.state.logs[-6:]:
            self._append_log(f"[{entry.timestamp}] {entry.agent} ({entry.decision}) : {entry.reason}")

        st = self.pipeline.state
        self.status_lbl.config(
            text=f"Position : {st.open_position} | P&L jour : {st.daily_pnl_pct:.2%} | Capital : {st.equity_usdt:.2f} USDT"
        )

    def _stop(self) -> None:
        self.pipeline.trigger_stop()
        self._append_log("[STOP] Arrêt d'urgence déclenché.")

    def _append_log(self, line: str) -> None:
        self.log_text.config(state=tk.NORMAL)
        self.log_text.insert(tk.END, line + "
")
        self.log_text.see(tk.END)
        self.log_text.config(state=tk.DISABLED)


def main() -> None:
    root = tk.Tk()
    BtcAgentsDesktopApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
