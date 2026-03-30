import json
import os
import tkinter as tk
from dataclasses import dataclass
from datetime import date, datetime
from pathlib import Path
from tkinter import messagebox, ttk
from typing import Optional
import webbrowser


APP_TITLE = "Балансові звіти — Форма №1 та №2"


def _app_dir():
    return os.path.dirname(os.path.abspath(__file__))


def _ensure_dir(path):
    os.makedirs(path, exist_ok=True)


def _as_float(value, field_name):
    text = (value or "").strip().replace(",", ".")
    if text == "":
        return 0.0
    try:
        return float(text)
    except ValueError as exc:
        raise ValueError(f"Поле «{field_name}» має бути числом.") from exc


def _as_int(value, field_name):
    text = (value or "").strip()
    if text == "":
        return 0
    try:
        return int(text)
    except ValueError as exc:
        raise ValueError(f"Поле «{field_name}» має бути цілим числом.") from exc


@dataclass
class ReportData:
    report_id: Optional[int]
    company: str
    report_date: str

    # Форма №1 (Баланс)
    non_current_assets: float
    current_assets: float
    equity: float
    long_term_liabilities: float
    current_liabilities: float

    # Форма №2 (Фінансові результати — спрощено)
    revenue: float
    cost_of_sales: float
    operating_expenses: float

    # Додаткові дані (V17..V22)
    v17_years: int
    v18_grade: int
    v19_max_credit: float
    v20_requested_credit: float
    v21_own_investment: float
    v22_liquid_assets: float


class JsonStore:
    def __init__(self, json_path):
        self.json_path = json_path
        _ensure_dir(os.path.dirname(json_path))
        self._ensure_file()

    def _ensure_file(self):
        if not os.path.exists(self.json_path):
            self._write({"next_id": 1, "reports": []})

    def _read(self):
        if not os.path.exists(self.json_path):
            return {"next_id": 1, "reports": []}
        try:
            with open(self.json_path, "r", encoding="utf-8") as f:
                data = json.load(f)
        except json.JSONDecodeError as exc:
            raise ValueError(
                f"Не можу прочитати JSON файл: {self.json_path} (можливо, він пошкоджений)."
            ) from exc

        if not isinstance(data, dict):
            raise ValueError("Невірний формат JSON бази даних.")
        data.setdefault("next_id", 1)
        data.setdefault("reports", [])
        if not isinstance(data["reports"], list):
            raise ValueError("Невірний формат JSON бази даних (reports має бути списком).")
        return data

    def _write(self, data):
        tmp_path = self.json_path + ".tmp"
        with open(tmp_path, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
        os.replace(tmp_path, self.json_path)

    def list_reports(self):
        db = self._read()
        items = []
        for r in db["reports"]:
            try:
                items.append((int(r.get("id", 0)), str(r.get("report_date", "")), str(r.get("company", ""))))
            except Exception:
                continue
        items.sort(key=lambda x: (x[1], x[0]), reverse=True)
        return items

    def load_report(self, report_id):
        db = self._read()
        report_id = int(report_id)
        report = None
        for r in db["reports"]:
            try:
                if int(r.get("id", -1)) == report_id:
                    report = r
                    break
            except Exception:
                continue
        if not report:
            return None

        form1 = report.get("form1") or {}
        form2 = report.get("form2") or {}
        extra = report.get("extra") or {}

        return ReportData(
            report_id=report_id,
            company=str(report.get("company", "")),
            report_date=str(report.get("report_date", "")),
            non_current_assets=float(form1.get("non_current_assets", 0)),
            current_assets=float(form1.get("current_assets", 0)),
            equity=float(form1.get("equity", 0)),
            long_term_liabilities=float(form1.get("long_term_liabilities", 0)),
            current_liabilities=float(form1.get("current_liabilities", 0)),
            revenue=float(form2.get("revenue", 0)),
            cost_of_sales=float(form2.get("cost_of_sales", 0)),
            operating_expenses=float(form2.get("operating_expenses", 0)),
            v17_years=int(extra.get("v17_years", 0)),
            v18_grade=int(extra.get("v18_grade", 0)),
            v19_max_credit=float(extra.get("v19_max_credit", 0)),
            v20_requested_credit=float(extra.get("v20_requested_credit", 0)),
            v21_own_investment=float(extra.get("v21_own_investment", 0)),
            v22_liquid_assets=float(extra.get("v22_liquid_assets", 0)),
        )

    def save_report(self, data: ReportData):
        db = self._read()
        reports = db["reports"]
        now = datetime.now().isoformat(timespec="seconds")

        if data.report_id is None:
            report_id = int(db.get("next_id", 1))
            db["next_id"] = report_id + 1
            created_at = now
            idx = None
        else:
            report_id = int(data.report_id)
            idx = None
            for i, r in enumerate(reports):
                try:
                    if int(r.get("id", -1)) == report_id:
                        idx = i
                        break
                except Exception:
                    continue
            created_at = (reports[idx].get("created_at") if idx is not None else None) or now

        record = {
            "id": report_id,
            "company": data.company,
            "report_date": data.report_date,
            "created_at": created_at,
            "updated_at": now,
            "form1": {
                "non_current_assets": data.non_current_assets,
                "current_assets": data.current_assets,
                "equity": data.equity,
                "long_term_liabilities": data.long_term_liabilities,
                "current_liabilities": data.current_liabilities,
            },
            "form2": {
                "revenue": data.revenue,
                "cost_of_sales": data.cost_of_sales,
                "operating_expenses": data.operating_expenses,
            },
            "extra": {
                "v17_years": data.v17_years,
                "v18_grade": data.v18_grade,
                "v19_max_credit": data.v19_max_credit,
                "v20_requested_credit": data.v20_requested_credit,
                "v21_own_investment": data.v21_own_investment,
                "v22_liquid_assets": data.v22_liquid_assets,
            },
        }

        if idx is None:
            reports.append(record)
        else:
            reports[idx] = record

        self._write(db)
        return report_id

    def delete_report(self, report_id):
        db = self._read()
        report_id = int(report_id)
        db["reports"] = [
            r for r in db["reports"] if int(r.get("id", -1)) != report_id
        ]
        self._write(db)


class ExtraWindow(tk.Toplevel):
    def __init__(self, parent, vars_):
        super().__init__(parent)
        self.title("Додаткові дані (V17–V22)")
        self.resizable(False, False)
        self.vars_ = vars_

        frame = ttk.Frame(self, padding=12)
        frame.grid(row=0, column=0, sticky="nsew")

        rows = [
            ("V17 — Кількість років (термін існування)", "v17_years"),
            ("V18 — Градація аналізу прибутків/збитків (0..5)", "v18_grade"),
            ("V19 — Найбільша сума отриманого і повернутого кредиту (Sk)", "v19_max_credit"),
            ("V20 — Сума запитуваного кредиту (S)", "v20_requested_credit"),
            ("V21 — Власні кошти в інвестицію (K)", "v21_own_investment"),
            ("V22 — Вартість власного ліквідного майна (M)", "v22_liquid_assets"),
        ]

        for r, (label, key) in enumerate(rows):
            ttk.Label(frame, text=label).grid(row=r, column=0, sticky="w", pady=4)
            ttk.Entry(frame, width=30, textvariable=vars_[key]).grid(
                row=r, column=1, sticky="ew", padx=(10, 0), pady=4
            )

        btns = ttk.Frame(frame)
        btns.grid(row=len(rows), column=0, columnspan=2, sticky="e", pady=(10, 0))
        ttk.Button(btns, text="Закрити", command=self.destroy).grid(row=0, column=0)


class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title(APP_TITLE)
        self.minsize(980, 560)

        try:
            ttk.Style(self).theme_use("clam")
        except Exception:
            pass

        store_path = os.path.join(_app_dir(), "data", "reports.json")
        self.db = JsonStore(store_path)

        self._current_report_id = None
        self.vars_ = self._make_vars()

        self._build_ui()
        self._refresh_report_list()
        self._set_new_defaults()

    def _make_vars(self):
        v = {
            "company": tk.StringVar(master=self),
            "report_date": tk.StringVar(master=self),
            # form 1
            "non_current_assets": tk.StringVar(master=self),
            "current_assets": tk.StringVar(master=self),
            "equity": tk.StringVar(master=self),
            "long_term_liabilities": tk.StringVar(master=self),
            "current_liabilities": tk.StringVar(master=self),
            # form 2
            "revenue": tk.StringVar(master=self),
            "cost_of_sales": tk.StringVar(master=self),
            "operating_expenses": tk.StringVar(master=self),
            # extra
            "v17_years": tk.StringVar(master=self),
            "v18_grade": tk.StringVar(master=self),
            "v19_max_credit": tk.StringVar(master=self),
            "v20_requested_credit": tk.StringVar(master=self),
            "v21_own_investment": tk.StringVar(master=self),
            "v22_liquid_assets": tk.StringVar(master=self),
        }
        return v

    def _build_ui(self):
        root = ttk.Frame(self, padding=12)
        root.grid(row=0, column=0, sticky="nsew")
        self.rowconfigure(0, weight=1)
        self.columnconfigure(0, weight=1)

        root.columnconfigure(0, weight=0)
        root.columnconfigure(1, weight=1)
        root.rowconfigure(0, weight=1)

        # Left panel (saved reports)
        left = ttk.Labelframe(root, text="Збережені звіти", padding=10)
        left.grid(row=0, column=0, sticky="nsw", padx=(0, 12))

        self.report_list = tk.Listbox(left, width=34, height=22)
        self.report_list.grid(row=0, column=0, sticky="nsw")
        self.report_list.bind("<Double-Button-1>", lambda _e: self.load_selected())

        left_btns = ttk.Frame(left)
        left_btns.grid(row=1, column=0, sticky="ew", pady=(10, 0))
        ttk.Button(left_btns, text="Оновити", command=self._refresh_report_list).grid(
            row=0, column=0, sticky="ew"
        )
        ttk.Button(left_btns, text="Завантажити", command=self.load_selected).grid(
            row=1, column=0, sticky="ew", pady=(6, 0)
        )
        ttk.Button(left_btns, text="Видалити", command=self.delete_selected).grid(
            row=2, column=0, sticky="ew", pady=(6, 0)
        )

        # Right panel (form)
        right = ttk.Frame(root)
        right.grid(row=0, column=1, sticky="nsew")
        right.columnconfigure(0, weight=1)
        right.rowconfigure(2, weight=1)

        header = ttk.Labelframe(right, text="Загальні дані", padding=10)
        header.grid(row=0, column=0, sticky="ew")
        header.columnconfigure(1, weight=1)

        ttk.Label(header, text="Підприємство:").grid(row=0, column=0, sticky="w")
        ttk.Entry(header, textvariable=self.vars_["company"]).grid(
            row=0, column=1, sticky="ew", padx=(10, 0)
        )

        ttk.Label(header, text="Дата звіту (YYYY-MM-DD):").grid(
            row=1, column=0, sticky="w", pady=(8, 0)
        )
        ttk.Entry(header, width=20, textvariable=self.vars_["report_date"]).grid(
            row=1, column=1, sticky="w", padx=(10, 0), pady=(8, 0)
        )

        actions = ttk.Frame(right)
        actions.grid(row=1, column=0, sticky="ew", pady=(10, 0))
        actions.columnconfigure(0, weight=1)

        ttk.Button(actions, text="Новий", command=self.new_report).grid(
            row=0, column=0, sticky="w"
        )
        ttk.Button(actions, text="Додаткові дані (V17–V22)", command=self.open_extra).grid(
            row=0, column=1, sticky="w", padx=(10, 0)
        )
        ttk.Button(actions, text="Зберегти у JSON", command=self.save_current).grid(
            row=0, column=2, sticky="e", padx=(10, 0)
        )
        ttk.Button(actions, text="Друк / Експорт (HTML)", command=self.print_current).grid(
            row=0, column=3, sticky="e", padx=(10, 0)
        )

        notebook = ttk.Notebook(right)
        notebook.grid(row=2, column=0, sticky="nsew", pady=(10, 0))

        tab1 = ttk.Frame(notebook, padding=10)
        tab2 = ttk.Frame(notebook, padding=10)
        notebook.add(tab1, text="Форма №1 — Баланс")
        notebook.add(tab2, text="Форма №2 — Фін. результати (спрощено)")

        self._build_form1(tab1)
        self._build_form2(tab2)

        footer = ttk.Frame(right)
        footer.grid(row=3, column=0, sticky="ew", pady=(10, 0))
        footer.columnconfigure(0, weight=1)

        self.status = tk.StringVar(master=self, value="Готово")
        ttk.Label(footer, textvariable=self.status).grid(row=0, column=0, sticky="w")

    def _build_form1(self, parent):
        parent.columnconfigure(1, weight=1)

        rows = [
            ("Необоротні активи", "non_current_assets"),
            ("Оборотні активи", "current_assets"),
            ("Власний капітал", "equity"),
            ("Довгострокові зобов'язання", "long_term_liabilities"),
            ("Поточні зобов'язання", "current_liabilities"),
        ]

        for r, (label, key) in enumerate(rows):
            ttk.Label(parent, text=label + ":").grid(row=r, column=0, sticky="w", pady=4)
            ttk.Entry(parent, width=24, textvariable=self.vars_[key]).grid(
                row=r, column=1, sticky="w", padx=(10, 0), pady=4
            )

        tip = (
            "Порада: для простоти введіть підсумкові суми по розділах.\n"
            "Програма збереже дані у JSON та сформує звіт для друку."
        )
        ttk.Label(parent, text=tip).grid(
            row=len(rows), column=0, columnspan=2, sticky="w", pady=(12, 0)
        )

    def _build_form2(self, parent):
        parent.columnconfigure(1, weight=1)

        rows = [
            ("Дохід (виручка)", "revenue"),
            ("Собівартість реалізації", "cost_of_sales"),
            ("Операційні витрати", "operating_expenses"),
        ]

        for r, (label, key) in enumerate(rows):
            ttk.Label(parent, text=label + ":").grid(row=r, column=0, sticky="w", pady=4)
            ttk.Entry(parent, width=24, textvariable=self.vars_[key]).grid(
                row=r, column=1, sticky="w", padx=(10, 0), pady=4
            )

        tip = (
            "Поля форми №2 зроблені спрощено (для навчальної роботи).\n"
            "У звіті буде показано також розрахунки: валовий прибуток та чистий результат."
        )
        ttk.Label(parent, text=tip).grid(
            row=len(rows), column=0, columnspan=2, sticky="w", pady=(12, 0)
        )

    def _set_new_defaults(self):
        self.vars_["report_date"].set(date.today().isoformat())

    def _refresh_report_list(self):
        items = self.db.list_reports()
        self._report_index = []
        self.report_list.delete(0, tk.END)
        for report_id, report_date, company in items:
            self._report_index.append(int(report_id))
            self.report_list.insert(tk.END, f"{report_date} | {company}")

    def _selected_report_id(self):
        sel = self.report_list.curselection()
        if not sel:
            return None
        idx = int(sel[0])
        if idx < 0 or idx >= len(self._report_index):
            return None
        return self._report_index[idx]

    def new_report(self):
        if messagebox.askyesno("Новий звіт", "Очистити поля та створити новий звіт?"):
            self._current_report_id = None
            for k, var in self.vars_.items():
                var.set("")
            self._set_new_defaults()
            self.status.set("Новий звіт")

    def open_extra(self):
        ExtraWindow(self, self.vars_)

    def _collect_data(self):
        self.update_idletasks()
        company = self.vars_["company"].get().strip()
        if company == "":
            raise ValueError("Вкажіть назву підприємства.")

        report_date = self.vars_["report_date"].get().strip()
        if report_date == "":
            raise ValueError("Вкажіть дату звіту.")

        # Basic format check (beginner-friendly)
        try:
            date.fromisoformat(report_date)
        except ValueError as exc:
            raise ValueError("Дата має бути у форматі YYYY-MM-DD.") from exc

        return ReportData(
            report_id=self._current_report_id,
            company=company,
            report_date=report_date,
            non_current_assets=_as_float(
                self.vars_["non_current_assets"].get(), "Необоротні активи"
            ),
            current_assets=_as_float(self.vars_["current_assets"].get(), "Оборотні активи"),
            equity=_as_float(self.vars_["equity"].get(), "Власний капітал"),
            long_term_liabilities=_as_float(
                self.vars_["long_term_liabilities"].get(), "Довгострокові зобов'язання"
            ),
            current_liabilities=_as_float(
                self.vars_["current_liabilities"].get(), "Поточні зобов'язання"
            ),
            revenue=_as_float(self.vars_["revenue"].get(), "Дохід (виручка)"),
            cost_of_sales=_as_float(
                self.vars_["cost_of_sales"].get(), "Собівартість реалізації"
            ),
            operating_expenses=_as_float(
                self.vars_["operating_expenses"].get(), "Операційні витрати"
            ),
            v17_years=_as_int(
                self.vars_["v17_years"].get(), "V17 — Кількість років"
            ),
            v18_grade=_as_int(
                self.vars_["v18_grade"].get(), "V18 — Градація (0..5)"
            ),
            v19_max_credit=_as_float(
                self.vars_["v19_max_credit"].get(), "V19 — Найбільша сума кредиту"
            ),
            v20_requested_credit=_as_float(
                self.vars_["v20_requested_credit"].get(), "V20 — Запитуваний кредит"
            ),
            v21_own_investment=_as_float(
                self.vars_["v21_own_investment"].get(), "V21 — Власні кошти в інвестицію"
            ),
            v22_liquid_assets=_as_float(
                self.vars_["v22_liquid_assets"].get(), "V22 — Ліквідне майно"
            ),
        )

    def save_current(self):
        try:
            data = self._collect_data()
            if not (0 <= data.v18_grade <= 5):
                raise ValueError("V18 має бути у межах 0..5.")
            report_id = self.db.save_report(data)
        except Exception as e:
            messagebox.showerror("Помилка", str(e))
            return

        self._current_report_id = report_id
        self._refresh_report_list()
        self.status.set(f"Збережено (ID: {report_id})")

    def load_selected(self):
        report_id = self._selected_report_id()
        if report_id is None:
            messagebox.showinfo("Завантаження", "Оберіть звіт у списку зліва.")
            return

        data = self.db.load_report(report_id)
        if data is None:
            messagebox.showerror("Помилка", "Звіт не знайдено.")
            return

        self._current_report_id = data.report_id
        self.vars_["company"].set(data.company)
        self.vars_["report_date"].set(data.report_date)

        self.vars_["non_current_assets"].set(str(data.non_current_assets))
        self.vars_["current_assets"].set(str(data.current_assets))
        self.vars_["equity"].set(str(data.equity))
        self.vars_["long_term_liabilities"].set(str(data.long_term_liabilities))
        self.vars_["current_liabilities"].set(str(data.current_liabilities))

        self.vars_["revenue"].set(str(data.revenue))
        self.vars_["cost_of_sales"].set(str(data.cost_of_sales))
        self.vars_["operating_expenses"].set(str(data.operating_expenses))

        self.vars_["v17_years"].set(str(data.v17_years))
        self.vars_["v18_grade"].set(str(data.v18_grade))
        self.vars_["v19_max_credit"].set(str(data.v19_max_credit))
        self.vars_["v20_requested_credit"].set(str(data.v20_requested_credit))
        self.vars_["v21_own_investment"].set(str(data.v21_own_investment))
        self.vars_["v22_liquid_assets"].set(str(data.v22_liquid_assets))

        self.status.set(f"Завантажено (ID: {report_id})")

    def delete_selected(self):
        report_id = self._selected_report_id()
        if report_id is None:
            messagebox.showinfo("Видалення", "Оберіть звіт у списку зліва.")
            return

        if not messagebox.askyesno("Видалення", f"Видалити звіт ID {report_id}?"):
            return

        self.db.delete_report(report_id)
        if self._current_report_id == report_id:
            self._current_report_id = None
        self._refresh_report_list()
        self.status.set(f"Видалено (ID: {report_id})")

    def print_current(self):
        try:
            data = self._collect_data()
        except Exception as e:
            messagebox.showerror("Помилка", str(e))
            return

        html = render_report_html(data)
        exports_dir = os.path.join(_app_dir(), "exports")
        _ensure_dir(exports_dir)

        stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        safe_company = "".join(ch for ch in data.company if ch.isalnum() or ch in (" ", "_", "-")).strip()
        safe_company = safe_company.replace(" ", "_")[:32] or "company"
        filename = f"report_{data.report_date}_{safe_company}_{stamp}.html"
        path = os.path.join(exports_dir, filename)

        with open(path, "w", encoding="utf-8") as f:
            f.write(html)

        webbrowser.open(Path(path).resolve().as_uri())
        self.status.set(f"Експортовано: {path}")
        messagebox.showinfo(
            "Друк",
            "Звіт відкрито у браузері.\n"
            "Якщо вікно друку не з'явилось автоматично — натисніть Ctrl+P (або Cmd+P на macOS).",
        )


def render_report_html(data: ReportData):
    assets_total = data.non_current_assets + data.current_assets
    liabilities_total = data.long_term_liabilities + data.current_liabilities
    balance_diff = assets_total - (data.equity + liabilities_total)

    gross_profit = data.revenue - data.cost_of_sales
    profit_before_tax = gross_profit - data.operating_expenses
    net_result = profit_before_tax

    def money(x):
        return f"{x:,.2f}".replace(",", " ")

    def sign_money(x):
        s = money(abs(x))
        return f"-{s}" if x < 0 else s

    generated_at = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    return f"""<!doctype html>
<html lang="uk">
  <head>
    <meta charset="utf-8" />
    <meta name="viewport" content="width=device-width, initial-scale=1" />
    <title>Звіт про фінансовий стан — {data.company}</title>
    <script>
      window.addEventListener("load", () => {{
        try {{ window.print(); }} catch (e) {{}}
      }});
    </script>
    <style>
      body {{ font-family: Arial, sans-serif; margin: 28px; color: #111; }}
      h1 {{ margin: 0 0 6px; }}
      .muted {{ color: #555; font-size: 12px; }}
      .box {{ border: 1px solid #ddd; padding: 12px 14px; border-radius: 8px; margin: 14px 0; }}
      table {{ border-collapse: collapse; width: 100%; }}
      th, td {{ border: 1px solid #ddd; padding: 8px 10px; text-align: left; }}
      th {{ background: #f6f6f6; }}
      .right {{ text-align: right; }}
      .warn {{ color: #a10000; font-weight: 600; }}
      @media print {{ .no-print {{ display: none; }} body {{ margin: 0; }} }}
    </style>
  </head>
  <body>
    <div class="no-print muted">Згенеровано: {generated_at}. Для друку: Ctrl+P / Cmd+P.</div>
    <h1>Звіт про фінансовий стан</h1>
    <div class="muted">Підприємство: <b>{escape_html(data.company)}</b> · Дата звіту: <b>{escape_html(data.report_date)}</b></div>

    <div class="box">
      <h2>Форма №1 — Баланс (спрощено)</h2>
      <table>
        <tr><th>Показник</th><th class="right">Сума</th></tr>
        <tr><td>Необоротні активи</td><td class="right">{money(data.non_current_assets)}</td></tr>
        <tr><td>Оборотні активи</td><td class="right">{money(data.current_assets)}</td></tr>
        <tr><td><b>Активи (разом)</b></td><td class="right"><b>{money(assets_total)}</b></td></tr>
        <tr><td>Власний капітал</td><td class="right">{money(data.equity)}</td></tr>
        <tr><td>Довгострокові зобов'язання</td><td class="right">{money(data.long_term_liabilities)}</td></tr>
        <tr><td>Поточні зобов'язання</td><td class="right">{money(data.current_liabilities)}</td></tr>
        <tr><td><b>Зобов'язання (разом)</b></td><td class="right"><b>{money(liabilities_total)}</b></td></tr>
        <tr>
          <td><b>Капітал + зобов'язання</b></td>
          <td class="right"><b>{money(data.equity + liabilities_total)}</b></td>
        </tr>
      </table>
      <div class="muted" style="margin-top:8px;">
        Перевірка балансу (Активи − (Капітал + Зобов'язання)) =
        <span class="{('warn' if abs(balance_diff) > 0.01 else '')}">{sign_money(balance_diff)}</span>
      </div>
    </div>

    <div class="box">
      <h2>Форма №2 — Фінансові результати (спрощено)</h2>
      <table>
        <tr><th>Показник</th><th class="right">Сума</th></tr>
        <tr><td>Дохід (виручка)</td><td class="right">{money(data.revenue)}</td></tr>
        <tr><td>Собівартість реалізації</td><td class="right">{money(data.cost_of_sales)}</td></tr>
        <tr><td><b>Валовий прибуток</b></td><td class="right"><b>{money(gross_profit)}</b></td></tr>
        <tr><td>Операційні витрати</td><td class="right">{money(data.operating_expenses)}</td></tr>
        <tr><td><b>Фінансовий результат (умовно)</b></td><td class="right"><b>{money(net_result)}</b></td></tr>
      </table>
    </div>

    <div class="box">
      <h2>Додаткові дані (V17–V22)</h2>
      <table>
        <tr><th>Показник</th><th>Опис</th><th class="right">Значення</th></tr>
        <tr><td>V17</td><td>Термін існування підприємства (років)</td><td class="right">{data.v17_years}</td></tr>
        <tr><td>V18</td><td>Градація аналізу прибутків та збитків (0..5)</td><td class="right">{data.v18_grade}</td></tr>
        <tr><td>V19</td><td>Найбільша сума отриманого і повернутого кредиту (Sk)</td><td class="right">{money(data.v19_max_credit)}</td></tr>
        <tr><td>V20</td><td>Сума запитуваного кредиту (S)</td><td class="right">{money(data.v20_requested_credit)}</td></tr>
        <tr><td>V21</td><td>Кількість власних коштів в інвестицію (K)</td><td class="right">{money(data.v21_own_investment)}</td></tr>
        <tr><td>V22</td><td>Вартість власного ліквідного майна (M)</td><td class="right">{money(data.v22_liquid_assets)}</td></tr>
      </table>
    </div>
  </body>
</html>
"""


def escape_html(text):
    return (
        str(text)
        .replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
        .replace('"', "&quot;")
        .replace("'", "&#39;")
    )


if __name__ == "__main__":
    App().mainloop()
