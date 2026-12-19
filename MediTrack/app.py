"""MediTrack GUI (Tkinter). Run:  python app.py"""
import os
import sqlite3
import subprocess
import sys
import tkinter as tk
from datetime import date, datetime
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

sys.path.insert(0, str(Path(__file__).resolve().parent))  # works from any folder / VS Code Run button
from back_end import gui_db as db
from back_end.db import friendly_error
import i18n
from i18n import tr

BG, CARD, LINE = "#F3F7F6", "#FFFFFF", "#DCE6E4"
TEAL, TEAL_DARK, TEAL_SOFT = "#0F766E", "#0B5C56", "#DDF1EE"
TEXT, MUTED = "#12302F", "#566B6A"
FONT = ("Segoe UI", 10)
ASSETS = Path(__file__).resolve().parent / "assets"
PASSWORD_KEYS = {"password", "confirm", "current", "new", "new2", "del_password"}


def rtl():
    return i18n.lang == "ar"


def start():  # the side where a row begins
    return "right" if rtl() else "left"


def end():  # the side where a row ends
    return "left" if rtl() else "right"


def west():  # anchor for the start of a line
    return "e" if rtl() else "w"


def east():  # anchor for the end of a line
    return "w" if rtl() else "e"


def label(parent, text, size=10, bold=False, color=TEXT, bg=None, raw=False):
    """raw=True is for user data (names, notes) that must never be translated."""
    return tk.Label(parent, text=text if raw else tr(text), fg=color, bg=bg or parent["bg"],
                    font=("Segoe UI", size, "bold" if bold else "normal"), anchor=west(),
                    justify="right" if rtl() else "left")


def button(parent, text, command, primary=True):
    return tk.Button(parent, text=tr(text), command=command, font=("Segoe UI", 10, "bold"),
                     bg=TEAL if primary else TEAL_SOFT, fg="white" if primary else TEAL_DARK,
                     activebackground=TEAL_DARK, activeforeground="white",
                     relief="flat", bd=0, padx=16, pady=7, cursor="hand2")


def rounded(canvas, x1, y1, x2, y2, r, **options):
    points = (x1 + r, y1, x2 - r, y1, x2, y1, x2, y1 + r, x2, y2 - r, x2, y2, x2 - r, y2,
              x1 + r, y2, x1, y2, x1, y2 - r, x1, y1 + r, x1, y1)
    return canvas.create_polygon(points, smooth=True, **options)


class Card(tk.Canvas):
    """A white card with rounded corners. Put widgets inside card.body."""

    def __init__(self, parent, pad=18):
        super().__init__(parent, bg=parent["bg"], highlightthickness=0, width=10, height=10)
        self.body = tk.Frame(self, bg=CARD)
        # pack (not create_window) so the card always grows to fit its content
        self.body.pack(fill="both", expand=True, padx=pad, pady=pad)

        def redraw(event):
            self.delete("shape")
            rounded(self, 1, 1, event.width - 2, event.height - 2, 18,
                    fill=CARD, outline=LINE, tags="shape")

        self.bind("<Configure>", redraw)


def icon(parent, kind, size=44, fill=TEAL_SOFT, color=TEAL):
    """Small icons drawn in code, so no image files are needed."""
    c = tk.Canvas(parent, width=size, height=size, bg=parent["bg"], highlightthickness=0)
    k = size / 44
    rounded(c, 0, 0, size - 1, size - 1, 12 * k, fill=fill, outline=fill)

    def p(*values):
        return [v * k for v in values]

    if kind == "pill":
        c.create_line(*p(15, 29, 29, 15), width=13 * k, capstyle="round", fill=color)
        c.create_line(*p(18, 19, 25, 26), width=2, fill=fill)
    elif kind == "heart":
        c.create_polygon(*p(22, 33, 10, 20, 12, 13, 18, 12, 22, 17, 26, 12, 32, 13, 34, 20),
                         smooth=True, fill=color)
    elif kind == "drop":
        c.create_polygon(*p(22, 9, 22, 9, 32, 25, 28, 33, 16, 33, 12, 25, 22, 9),
                         smooth=True, fill=color)
    elif kind == "clock":
        c.create_oval(*p(11, 11, 33, 33), outline=color, width=3)
        c.create_line(*p(22, 16, 22, 22, 27, 25), width=3, fill=color)
    else:  # check
        c.create_line(*p(12, 23, 19, 30, 32, 15), width=4 * k, capstyle="round", fill=color)
    return c


def line_chart(parent, points, height=190):
    """points: list of (label, value), oldest first."""
    c = tk.Canvas(parent, height=height, bg=CARD, highlightthickness=0)

    def draw(event):
        c.delete("all")
        if not points:
            c.create_text(event.width / 2, height / 2, text=tr("No glucose readings yet"),
                          fill=MUTED, font=FONT)
            return
        values = [v for _, v in points]
        low, high = min(values) - 10, max(values) + 10
        step = (event.width - 60) / max(len(points) - 1, 1)
        xy = [(30 + i * step, height - 30 - (v - low) / (high - low) * (height - 60))
              for i, v in enumerate(values)]
        for i in range(4):
            y = 30 + i * (height - 60) / 3
            c.create_line(20, y, event.width - 20, y, fill=LINE)
        if len(xy) > 1:
            c.create_polygon(xy[0][0], height - 30, *[n for pair in xy for n in pair],
                             xy[-1][0], height - 30, fill=TEAL_SOFT, outline="")
            c.create_line(*[n for pair in xy for n in pair], fill=TEAL, width=3)
        for (x, y), (text, value) in zip(xy, points):
            c.create_oval(x - 4, y - 4, x + 4, y + 4, fill=CARD, outline=TEAL, width=2)
            c.create_text(x, y - 14, text=f"{value:g}", fill=TEXT, font=("Segoe UI", 9, "bold"))
            c.create_text(x, height - 14, text=text, fill=MUTED, font=("Segoe UI", 8))

    c.bind("<Configure>", draw)
    return c


def scrollable(parent):
    """A page that scrolls, so nothing is cut off on small screens."""
    canvas = tk.Canvas(parent, bg=BG, highlightthickness=0)
    bar = ttk.Scrollbar(parent, orient="vertical", command=canvas.yview)
    canvas.configure(yscrollcommand=bar.set)
    bar.pack(side="right", fill="y")
    canvas.pack(side="left", fill="both", expand=True)
    body = tk.Frame(canvas, bg=BG, padx=26, pady=20)
    window = canvas.create_window(0, 0, window=body, anchor="nw")
    body.bind("<Configure>", lambda e: canvas.configure(
        scrollregion=(0, 0, 0, body.winfo_reqheight())))
    canvas.bind("<Configure>", lambda e: canvas.itemconfigure(window, width=e.width))

    def wheel(event):
        if canvas.winfo_exists() and body.winfo_reqheight() > canvas.winfo_height():
            if getattr(event, "num", None) == 4:      # Linux scroll up
                step = -1
            elif getattr(event, "num", None) == 5:    # Linux scroll down
                step = 1
            else:                                     # Windows / macOS
                step = -1 if event.delta > 0 else 1
            canvas.yview_scroll(step, "units")

    for sequence in ("<MouseWheel>", "<Button-4>", "<Button-5>"):
        canvas.bind_all(sequence, wheel)
    return body


def form(parent, fields, columns=2):
    """fields: list of (key, label, options or None). Returns {key: widget}."""
    grid = tk.Frame(parent, bg=parent["bg"])
    grid.pack(fill="x")
    widgets = {}
    for i, (key, text, options) in enumerate(fields):
        row, col = divmod(i, columns)
        if rtl():
            col = columns - 1 - col  # mirror the grid
        grid.columnconfigure(col, weight=1, uniform="f")
        cell = tk.Frame(grid, bg=parent["bg"])
        cell.grid(row=row, column=col, sticky="ew", padx=(0, 10), pady=4)
        label(cell, text, 9, color=MUTED).pack(fill="x")
        if options is None:
            w = ttk.Entry(cell, font=FONT, show="•" if key in PASSWORD_KEYS else "",
                          justify="right" if rtl() else "left")
        else:
            w = ttk.Combobox(cell, values=[tr(o) for o in options], state="readonly", font=FONT,
                             justify="right" if rtl() else "left")
        w.pack(fill="x", ipady=3)
        widgets[key] = w
    return widgets


def table(parent, columns, data, height=8):
    box = tk.Frame(parent, bg=parent["bg"])
    box.pack(fill="both", expand=True, pady=8)
    columns = list(columns)
    if rtl():  # mirror the columns
        columns.reverse()
        data = [(iid, list(values)[::-1]) for iid, values in data]
    tree = ttk.Treeview(box, columns=columns, show="headings", height=height)
    bar = ttk.Scrollbar(box, orient="vertical", command=tree.yview)
    tree.configure(yscrollcommand=bar.set)
    for c in columns:
        tree.heading(c, text=tr(c), anchor=west())
        tree.column(c, width=100, anchor=west())
    for iid, values in data:
        tree.insert("", "end", iid=str(iid),
                    values=["—" if v in (None, "") else v for v in values])
    tree.pack(side=start(), fill="both", expand=True)
    bar.pack(side=end(), fill="y")
    return tree


def put(widget, value):
    """Fill an Entry or Combobox with a value (None becomes empty)."""
    value = "" if value is None else str(value)
    if isinstance(widget, ttk.Combobox):
        widget.set(tr(value))
    else:
        widget.delete(0, "end")
        widget.insert(0, value)


def dialog(app, title, fields, values, save, columns=2, subtitle=None, browse_key=None):
    """A small pop-up form. save(dict_of_values) runs inside app.attempt; on success the
    pop-up closes and the current page is redrawn."""
    win = tk.Toplevel(app)
    win.title(tr(title))
    win.configure(bg=BG)
    win.transient(app)
    holder = Card(win, pad=20)
    holder.pack(fill="both", expand=True, padx=16, pady=16)
    label(holder.body, title, 14, True, TEAL).pack(fill="x")
    if subtitle:
        label(holder.body, subtitle, 10, color=MUTED, raw=True).pack(fill="x", pady=(0, 6))
    f = form(holder.body, fields, columns=columns)
    for key, value in values.items():
        put(f[key], value)

    def done():
        result = {k: w.get() for k, w in f.items()}
        if app.attempt(lambda: save(result)):
            win.destroy()
            app.show(app.page)

    actions = tk.Frame(holder.body, bg=CARD)
    actions.pack(fill="x", pady=(10, 0))
    button(actions, "Save", done).pack(side=end())
    button(actions, "Cancel", win.destroy, primary=False).pack(side=end(), padx=8)
    if browse_key:
        def browse():
            path = filedialog.askopenfilename(parent=win)
            if path:
                put(f[browse_key], path)
        button(actions, "Attach a file", browse, primary=False).pack(side=start())
    win.update_idletasks()
    win.minsize(560, win.winfo_reqheight())
    try:
        win.grab_set()
    except tk.TclError:
        pass
    return win


def open_file(path):
    if sys.platform.startswith("win"):
        os.startfile(str(path))  # noqa: only exists on Windows
    elif sys.platform == "darwin":
        subprocess.Popen(["open", str(path)])
    else:
        subprocess.Popen(["xdg-open", str(path)])


class App(tk.Tk):
    PAGES = ["Dashboard", "Medications", "Vitals", "Medical record", "Profile"]

    def __init__(self):
        super().__init__()
        db.init()
        self.title("MediTrack")
        self.set_app_icon()
        self.geometry("1200x760")
        try:
            self.state("zoomed")  # open maximised on Windows
        except tk.TclError:
            pass
        self.minsize(960, 620)
        self.configure(bg=BG)
        style = ttk.Style(self)
        style.theme_use("clam")
        style.configure("Treeview", rowheight=30, font=FONT, background=CARD,
                        fieldbackground=CARD, foreground=TEXT, bordercolor=LINE)
        style.configure("Treeview.Heading", font=("Segoe UI", 9, "bold"),
                        background=BG, foreground=MUTED, relief="flat")
        style.map("Treeview", background=[("selected", TEAL_SOFT)],
                  foreground=[("selected", TEXT)])
        self.uid = None
        self.page = "Dashboard"
        self.creating = False
        self.show_login()

    def set_app_icon(self):
        """Window / taskbar icon from assets/ (skipped quietly if the files are missing)."""
        try:
            self.app_icon = tk.PhotoImage(file=str(ASSETS / "icon.png"))
            self.iconphoto(True, self.app_icon)
        except tk.TclError:
            pass
        if sys.platform.startswith("win"):
            try:
                self.iconbitmap(str(ASSETS / "icon.ico"))
            except tk.TclError:
                pass

    def switch_language(self):
        i18n.set_language("en" if rtl() else "ar")
        if self.uid:
            self.show(self.page)
        else:
            self.show_login(self.creating)

    def language_button(self, parent):
        return button(parent, "English" if rtl() else "العربية", self.switch_language, primary=False)

    def clear(self):
        for child in self.winfo_children():
            child.destroy()

    def attempt(self, action):
        """Run an action and show validation errors to the user."""
        try:
            action()
            return True
        except sqlite3.Error as error:  # never show raw SQL errors
            messagebox.showerror("MediTrack", tr(friendly_error(error)))
        except Exception as error:
            messagebox.showerror("MediTrack", tr(str(error)))
        return False

    def selected(self, tree):
        """The id of the selected table row, or None (with a hint) if nothing is selected."""
        if not tree.selection():
            messagebox.showinfo("MediTrack", tr("Select an item first."))
            return None
        return int(tree.selection()[0])

    def confirm(self, text):
        return messagebox.askyesno("MediTrack", tr(text))

    # ---------- sign in ----------
    def show_login(self, creating=False):
        self.clear()
        self.uid = None
        self.creating = creating
        hero = tk.Canvas(self, bg=TEAL, highlightthickness=0, width=440)
        hero.pack(side=start(), fill="both")
        tx, ta, tj = (400, "ne", "right") if rtl() else (40, "nw", "left")
        hero.create_text(tx, 60, anchor=ta, text="MediTrack", fill="white",
                         font=("Segoe UI", 24, "bold"))
        hero.create_text(tx, 120, anchor=ta, width=350, fill="white", font=("Segoe UI", 14),
                         justify=tj, text=tr("Your medication and health, in one place."))
        picture = next((p for p in (ASSETS / "hero.png", Path(__file__).with_name("hero.png"))
                        if p.exists()), None)  # replace assets/hero.png to use your own picture
        try:
            self.hero_image = tk.PhotoImage(file=str(picture)) if picture else None
        except tk.TclError:
            self.hero_image = None
        if self.hero_image:
            hero.create_image(220, 335, image=self.hero_image)
        else:
            hero.create_oval(90, 200, 350, 460, fill=TEAL_DARK, outline="")
            rounded(hero, 140, 235, 300, 425, 30, fill="white", outline="white")
            hero.create_rectangle(190, 220, 250, 250, fill=TEAL_SOFT, outline="")
            hero.create_rectangle(206, 285, 234, 375, fill=TEAL, outline="")
            hero.create_rectangle(175, 316, 265, 344, fill=TEAL, outline="")
        for i, text in enumerate(["Track every dose", "Log your vital signs",
                                  "Keep your medical record"]):
            line = tr(text) + "  ✓" if rtl() else "✓  " + text
            hero.create_text(tx, 500 + i * 32, anchor=ta, text=line, justify=tj,
                             fill="white", font=("Segoe UI", 11))
        right = tk.Frame(self, bg=BG)
        right.pack(side="left", fill="both", expand=True)
        holder = Card(right, pad=28)
        holder.place(relx=0.5, rely=0.5, anchor="center", width=400)
        lang_btn = self.language_button(right)
        lang_btn.place(relx=0.0 if rtl() else 1.0, x=16 if rtl() else -16, y=16,
                       anchor="nw" if rtl() else "ne")
        box = holder.body
        label(box, "MediTrack", 20, True, TEAL, raw=True).pack(fill="x")
        label(box, "Create an account" if creating else "Sign in", 11,
              color=MUTED).pack(fill="x", pady=(0, 10))
        fields = [("email", "Email", None), ("password", "Password", None)]
        if creating:
            fields = [("name", "Full name", None), ("email", "Email", None),
                      ("password", "Password", None), ("confirm", "Confirm password", None)]
        f = form(box, fields, columns=1)
        extra = form(box, [("age", "Age (optional)", None),
                           ("gender", "Gender (optional)", ["", "Female", "Male", "Other"])],
                     columns=2) if creating else {}

        def submit():
            def go():
                if creating:
                    if f["password"].get() != f["confirm"].get():
                        raise ValueError("Passwords do not match.")
                    self.uid = db.register(f["name"].get(), f["email"].get(), f["password"].get(),
                                           extra["age"].get(), i18n.to_english(extra["gender"].get()))
                else:
                    self.uid = db.login(f["email"].get(), f["password"].get())
            if self.attempt(go):
                self.show("Dashboard")

        button(box, "Create account" if creating else "Sign in", submit).pack(fill="x", pady=(12, 6))
        button(box, "I already have an account" if creating else "Create an account",
               lambda: self.show_login(not creating), primary=False).pack(fill="x")
        (f["confirm"] if creating else f["password"]).bind("<Return>", lambda e: submit())

    # ---------- layout ----------
    def show(self, page):
        self.clear()
        self.page = page
        side = tk.Frame(self, bg=CARD, width=220, highlightbackground=LINE, highlightthickness=1)
        side.pack(side=start(), fill="y")
        side.pack_propagate(False)
        brand = tk.Frame(side, bg=CARD)
        brand.pack(fill="x", padx=16, pady=(20, 18))
        try:
            self.brand_image = tk.PhotoImage(file=str(ASSETS / "icon_small.png"))
            tk.Label(brand, image=self.brand_image, bg=CARD, bd=0).pack(side=start())
        except tk.TclError:
            icon(brand, "heart", 38, TEAL, "white").pack(side=start())
        label(brand, "MediTrack", 15, True, TEAL, raw=True).pack(side=start(), padx=10)
        for name in self.PAGES:
            active = name == page
            tk.Button(side, text=tr(name), anchor=west(), relief="flat", bd=0, padx=18, pady=9,
                      cursor="hand2", font=("Segoe UI", 10, "bold" if active else "normal"),
                      bg=TEAL_SOFT if active else CARD, fg=TEAL_DARK if active else MUTED,
                      command=lambda n=name: self.show(n)).pack(fill="x", padx=10, pady=2)
        button(side, "Sign out", self.show_login, primary=False).pack(
            side="bottom", fill="x", padx=14, pady=(8, 16))
        self.language_button(side).pack(side="bottom", fill="x", padx=14)
        me = db.user(self.uid)
        who = tk.Frame(side, bg=CARD)
        who.pack(side="bottom", fill="x", padx=16)
        avatar = tk.Canvas(who, width=36, height=36, bg=CARD, highlightthickness=0)
        avatar.create_oval(1, 1, 35, 35, fill=TEAL_SOFT, outline="")
        avatar.create_text(18, 18, text=me["Username"][:1].upper(), fill=TEAL_DARK,
                           font=("Segoe UI", 12, "bold"))
        avatar.pack(side=start())
        label(who, me["Username"], 10, True, raw=True).pack(side=start(), padx=8)
        main = tk.Frame(self, bg=BG)
        main.pack(side="left", fill="both", expand=True)
        body = scrollable(main)
        if page != "Dashboard":
            label(body, page, 18, True).pack(fill="x", pady=(0, 10))
        {"Dashboard": self.dashboard, "Medications": self.medications,
         "Vitals": self.vitals, "Medical record": self.medical,
         "Profile": self.profile}[page](body)

    # ---------- pages ----------
    def dashboard(self, body):
        d = db.dashboard(self.uid)
        doses, pending, nxt = d["doses"], d["pending"], d["next_dose"]
        today = date.today()
        adherence = f"{d['adherence']}%" if d["adherence"] is not None else "—"

        head = tk.Frame(body, bg=BG)
        head.pack(fill="x", pady=(0, 12))
        button(head, "+ Add medication", lambda: self.show("Medications")).pack(side=end())
        hour = datetime.now().hour
        greeting = tr("Good morning" if hour < 12 else "Good evening")
        name = db.user(self.uid)["Username"]
        label(head, f"{greeting}{'،' if rtl() else ','} {name}", 18, True,
              raw=True).pack(anchor=west())
        label(head, i18n.long_date(today), 10, color=MUTED, raw=True).pack(anchor=west())

        stats = tk.Frame(body, bg=BG)
        stats.pack(fill="x")
        items = [("check", "Today's doses", f"{d['taken']} / {len(doses)}",
                  tr("{n} remaining").format(n=len(pending))),
                 ("heart", "Adherence", adherence, "Last 7 days"),
                 ("pill", "Active medications", d["active"], "Current schedules"),
                 ("clock", "Next pending", nxt["time"] if nxt else "—",
                  nxt["name"] if nxt else "Nothing pending")]
        for i, (kind, title, value, note) in enumerate(items):
            col = len(items) - 1 - i if rtl() else i
            stats.columnconfigure(col, weight=1, uniform="s")
            c = Card(stats, pad=16)
            c.grid(row=0, column=col, sticky="nsew", padx=(0, 12))
            icon(c.body, kind, 38).pack(anchor=west())
            label(c.body, title, 9, color=MUTED).pack(fill="x", pady=(8, 0))
            label(c.body, str(value), 18, True, raw=True).pack(fill="x")
            label(c.body, note, 8, color=MUTED, raw=bool(nxt) and kind == "clock").pack(fill="x")

        schedule = Card(body)
        schedule.pack(fill="x", pady=12)
        label(schedule.body, "Today's schedule", 12, True).pack(fill="x", pady=(0, 6))
        if not doses:
            label(schedule.body, "No doses today. Add a medication to start.",
                  color=MUTED).pack(fill="x")
        colors = {"Taken": (TEAL_SOFT, TEAL_DARK), "Pending": ("#FFF1CC", "#7A4E00"),
                  "Skipped": ("#E8EEF0", MUTED), "Missed": ("#FDE9DF", "#9A3412")}

        def mark(dose, status):
            if self.attempt(lambda: db.record_dose(self.uid, dose, status)):
                self.show("Dashboard")

        for dose in doses:
            tk.Frame(schedule.body, bg=LINE, height=1).pack(fill="x")
            row = tk.Frame(schedule.body, bg=CARD, pady=8)
            row.pack(fill="x")
            icon(row, "pill", 36).pack(side=start())
            info = tk.Frame(row, bg=CARD)
            info.pack(side=start(), padx=12)
            label(info, dose["name"], 10, True, raw=True).pack(anchor=west())
            label(info, f"{dose['time']}  ·  {dose['dosage'] or ''}", 9, color=MUTED,
                  raw=True).pack(anchor=west())
            for text, status in [("Missed", "Missed"), ("Skip", "Skipped"), ("Taken ✓", "Taken")]:
                button(row, text, lambda dd=dose, s=status: mark(dd, s),
                       primary=status == "Taken").pack(side=end(), padx=3)
            back, front = colors[dose["status"]]
            tk.Label(row, text=tr(dose["status"]), bg=back, fg=front, padx=10, pady=3,
                     font=("Segoe UI", 9, "bold")).pack(side=end(), padx=12)

        lower = tk.Frame(body, bg=BG)
        lower.pack(fill="x")
        chart_col, latest_col = (1, 0) if rtl() else (0, 1)
        lower.columnconfigure(chart_col, weight=3, uniform="l")
        lower.columnconfigure(latest_col, weight=2, uniform="l")

        chart = Card(lower)
        chart.grid(row=0, column=chart_col, sticky="nsew", padx=(0, 12))
        label(chart.body, "Glucose · last readings (mg/dL)", 12, True).pack(fill="x")
        line_chart(chart.body, d["glucose_chart"]).pack(fill="x")

        latest = Card(lower)
        latest.grid(row=0, column=latest_col, sticky="nsew", padx=(0, 12))
        label(latest.body, "Latest vitals", 12, True).pack(fill="x", pady=(0, 6))
        data = d["latest"]

        def last(key):
            return data[key][key] if data[key] else "—"

        bp = data["Blood_Pressure"]
        pressure = f"{bp['Systolic']}/{bp['Diastolic']}" if bp else "—"
        for kind, title, value in [("heart", "Blood pressure", pressure),
                                   ("drop", "Glucose", last("Blood_Sugar")),
                                   ("clock", "Pulse", last("Heart_Rate")),
                                   ("check", "Weight (kg)", last("Weight"))]:
            row = tk.Frame(latest.body, bg=CARD, pady=4)
            row.pack(fill="x")
            icon(row, kind, 32).pack(side=start())
            label(row, title, 9, color=MUTED).pack(side=start(), padx=10)
            label(row, str(value), 11, True, raw=True).pack(side=end())

    def action_bar(self, body, *buttons):
        """A row of buttons under a table: (text, command, primary)."""
        bar = tk.Frame(body, bg=BG)
        bar.pack(fill="x", pady=(0, 6))
        for text, command in buttons:
            button(bar, text, command, primary=False).pack(side=start(), padx=(0, 8))

    def medications(self, body):
        holder = Card(body)
        holder.pack(fill="x")
        panel = holder.body
        fields = [("name", "Medication name", None), ("dose", "Dose (e.g. 500 mg)", None),
                  ("freq", "Frequency", None), ("times", "Times (08:00, 20:00)", None),
                  ("start", "Start date (YYYY-MM-DD)", None), ("end", "End date (optional)", None)]
        f = form(panel, fields, columns=3)
        f["start"].insert(0, date.today().isoformat())

        def save():
            if self.attempt(lambda: db.add_schedule(self.uid, *[w.get() for w in f.values()])):
                self.show("Medications")

        button(panel, "Add medication", save).pack(anchor=east(), pady=(8, 0))
        today = date.today().isoformat()

        def state(s):
            if s["Stopped_At"]:
                return "Stopped"
            if s["Start_Date"] > today:
                return "Upcoming"
            if s["End_Date"] and s["End_Date"] < today:
                return "Completed"
            return "Ends today" if s["End_Date"] == today else "Active"

        rows = db.schedules(self.uid)
        by_id = {s["Schedule_ID"]: s for s in rows}
        tree = table(body, ["Medication", "Dose", "Frequency", "Times", "Start", "End", "Status"],
                     [(s["Schedule_ID"], (s["Name"], s["Dosage"], s["Frequency"],
                                          s["Intake_Times"], s["Start_Date"], s["End_Date"],
                                          tr(state(s)))) for s in rows])

        def edit():
            sid = self.selected(tree)
            if sid is None:
                return
            s = by_id[sid]
            dialog(self, "Edit medication",
                   [fields[1], fields[2], fields[3], fields[4], fields[5]],
                   {"dose": s["Dosage"], "freq": s["Frequency"],
                    "times": (s["Intake_Times"] or "").replace(",", ", "),
                    "start": s["Start_Date"], "end": s["End_Date"]},
                   lambda v: db.update_schedule(self.uid, sid, v["dose"], v["freq"], v["times"],
                                                v["start"], v["end"]),
                   columns=2, subtitle=s["Name"])

        def stop():
            sid = self.selected(tree)
            if sid is None or not self.confirm("Stop this medication now? History is kept."):
                return
            outcome = []
            if self.attempt(lambda: outcome.append(db.stop_schedule(self.uid, sid))):
                if outcome[0] == "removed":
                    messagebox.showinfo("MediTrack", tr("Not started yet, so it was removed."))
                self.show("Medications")

        def delete():
            sid = self.selected(tree)
            if sid is None or not self.confirm(
                    "Delete this medication and its dose history? This cannot be undone."):
                return
            if self.attempt(lambda: db.delete_schedule(self.uid, sid)):
                self.show("Medications")

        self.action_bar(body, ("Edit selected", edit), ("Stop selected", stop),
                        ("Delete selected", delete))

    def vitals(self, body):
        holder = Card(body)
        holder.pack(fill="x")
        panel = holder.body
        fields = [("sys", "Systolic (mmHg)", None), ("dia", "Diastolic (mmHg)", None),
                  ("sugar", "Glucose (mg/dL)", None), ("heart", "Pulse (bpm)", None),
                  ("weight", "Weight (kg)", None),
                  ("when", "Date & time (optional, YYYY-MM-DD HH:MM)", None)]
        f = form(panel, fields, columns=3)

        def save():
            if self.attempt(lambda: db.add_vitals(self.uid, *[w.get() for w in f.values()])):
                self.show("Vitals")

        button(panel, "Save reading", save).pack(anchor=east(), pady=(8, 0))
        rows = db.vitals(self.uid)
        by_id = {r["Measurement_ID"]: r for r in rows}
        tree = table(body, ["Date", "Blood pressure", "Glucose", "Pulse", "Weight"],
                     [(r["Measurement_ID"],
                       (r["Date_Time"],
                        f"{r['Systolic']}/{r['Diastolic']}" if r["Systolic"] is not None else None,
                        r["Blood_Sugar"], r["Heart_Rate"], r["Weight"])) for r in rows])

        def edit():
            mid = self.selected(tree)
            if mid is None:
                return
            r = by_id[mid]
            number = lambda v: "" if v is None else f"{v:g}"
            original = r["Date_Time"][:16]

            def apply(v):
                when = "" if v["when"].strip() == original else v["when"]  # unchanged -> keep
                db.update_vitals(self.uid, mid, v["sys"], v["dia"], v["sugar"], v["heart"],
                                 v["weight"], when)

            dialog(self, "Edit reading", fields,
                   {"sys": number(r["Systolic"]), "dia": number(r["Diastolic"]),
                    "sugar": number(r["Blood_Sugar"]), "heart": number(r["Heart_Rate"]),
                    "weight": number(r["Weight"]), "when": original}, apply, columns=3)

        def delete():
            mid = self.selected(tree)
            if mid is None or not self.confirm(
                    "Delete the selected reading? This cannot be undone."):
                return
            if self.attempt(lambda: db.delete_vitals(self.uid, mid)):
                self.show("Vitals")

        self.action_bar(body, ("Edit selected", edit), ("Delete selected", delete))

    def medical(self, body):
        holder = Card(body)
        holder.pack(fill="x")
        panel = holder.body
        fields = [("cond", "Condition", None), ("date", "Diagnosis date (optional)", None),
                  ("notes", "Doctor notes", None), ("file", "Attachment path", None)]
        f = form(panel, fields)

        def browse():
            path = filedialog.askopenfilename()
            if path:
                put(f["file"], path)

        def save():
            if self.attempt(lambda: db.add_record(self.uid, *[w.get() for w in f.values()])):
                self.show("Medical record")

        actions = tk.Frame(panel, bg=CARD)
        actions.pack(fill="x", pady=(8, 0))
        button(actions, "Save record", save).pack(side=end())
        button(actions, "Attach a file", browse, primary=False).pack(side=end(), padx=8)
        rows = db.records(self.uid)
        by_id = {r["Record_ID"]: r for r in rows}
        tree = table(body, ["Condition", "Date", "Doctor notes", "Attachment"],
                     [(r["Record_ID"], (r["Condition_Name"], r["Diagnosis_Date"], r["Doctor_Notes"],
                                        Path(r["Attachments"]).name if r["Attachments"] else None))
                      for r in rows])

        def edit():
            rid = self.selected(tree)
            if rid is None:
                return
            r = by_id[rid]
            dialog(self, "Edit record", fields,
                   {"cond": r["Condition_Name"], "date": r["Diagnosis_Date"],
                    "notes": r["Doctor_Notes"], "file": r["Attachments"]},
                   lambda v: db.update_record(self.uid, rid, v["cond"], v["date"], v["notes"],
                                              v["file"]),
                   columns=2, browse_key="file")

        def open_attachment():
            rid = self.selected(tree)
            if rid is not None:
                self.attempt(lambda: open_file(db.attachment_path(by_id[rid]["Attachments"] or "")))

        def delete():
            rid = self.selected(tree)
            if rid is None or not self.confirm(
                    "Delete the selected record? This cannot be undone."):
                return
            if self.attempt(lambda: db.delete_record(self.uid, rid)):
                self.show("Medical record")

        self.action_bar(body, ("Edit selected", edit), ("Open attachment", open_attachment),
                        ("Delete selected", delete))

    def profile(self, body):
        me = db.user(self.uid)
        holder = Card(body)
        holder.pack(fill="x")
        panel = holder.body
        f = form(panel, [("name", "Full name", None), ("email", "Email", None),
                         ("age", "Age", None),
                         ("gender", "Gender", ["", "Female", "Male", "Other"])])
        put(f["name"], me["Username"])
        put(f["email"], me["Email"])
        put(f["age"], me["Age"])
        put(f["gender"], me["Gender"])

        def save():
            values = [w.get() for w in f.values()]
            values[3] = i18n.to_english(values[3])  # the database stores English values
            if self.attempt(lambda: db.update_user(self.uid, *values)):
                messagebox.showinfo("MediTrack", tr("Saved."))

        button(panel, "Save changes", save).pack(anchor=east(), pady=(8, 0))

        # ----- change password -----
        pw_card = Card(body)
        pw_card.pack(fill="x", pady=12)
        label(pw_card.body, "Change password", 12, True).pack(fill="x", pady=(0, 6))
        p = form(pw_card.body, [("current", "Current password", None), ("new", "New password", None),
                                ("new2", "Confirm new password", None)], columns=3)

        def change():
            def go():
                if p["new"].get() != p["new2"].get():
                    raise ValueError("Passwords do not match.")
                db.change_password(self.uid, p["current"].get(), p["new"].get())
            if self.attempt(go):
                for w in p.values():
                    w.delete(0, "end")
                messagebox.showinfo("MediTrack", tr("Password changed."))

        button(pw_card.body, "Change password", change).pack(anchor=east(), pady=(8, 0))

        # ----- delete account -----
        danger = Card(body)
        danger.pack(fill="x")
        label(danger.body, "Delete account", 12, True, color="#9A3412").pack(fill="x")
        label(danger.body, "Enter your password to delete your account and all its data. "
                           "This cannot be undone.", 9, color=MUTED).pack(fill="x", pady=(0, 6))
        d = form(danger.body, [("del_password", "Password", None)], columns=3)

        def remove():
            if not self.confirm("Delete your account and all your data for good?"):
                return
            if self.attempt(lambda: db.delete_account(self.uid, d["del_password"].get())):
                self.show_login()

        button(danger.body, "Delete my account", remove, primary=False).pack(anchor=east(),
                                                                             pady=(8, 0))


if __name__ == "__main__":
    try:
        App().mainloop()
    except FileNotFoundError as error:  # missing database / schema file
        root = tk.Tk()
        root.withdraw()
        messagebox.showerror("MediTrack", f"{error}\n\n{tr('Check the database folder and file names.')}")
