import calendar
import csv
import hashlib
import tkinter as tk
import tkinter.font as tkfont
from datetime import datetime, date
from tkinter import ttk, messagebox, filedialog

try:
    import mysql.connector
    MYSQL_AVAILABLE = True
except ImportError:  # paket belum terpasang
    MYSQL_AVAILABLE = False


# ==================================================
# KONFIGURASI
# ==================================================

DB_CONFIG = {
    "host": "localhost",
    "user": "root",
    "password": "052006",
    "database": "decide_db",
}

C = {
    "bg": "#FFF8E8",
    "white": "#FFFFFF",
    "ink": "#121212",
    "muted": "#5C5C66",
    "lavender": "#B9A8FF",
    "yellow": "#FFD84A",
    "mint": "#7EE0B2",
    "pink": "#FF8FA9",
    "blue": "#6EC3FF",
    "blue2": "#DCEBFF",
    "orange": "#FFA94D",
    "red": "#FF5E5E",
    "green": "#2FB67C",
    "light": "#EFE7D2",
}

FONT = "Arial"
INK = C["ink"]

MONTHS = [
    "", "Januari", "Februari", "Maret", "April", "Mei", "Juni",
    "Juli", "Agustus", "September", "Oktober", "November", "Desember",
]
WEEKDAYS = ["Sn", "Sl", "Rb", "Km", "Jm", "Sb", "Mg"]

CAT_REC = "Sangat direkomendasikan"
CAT_MID = "Perlu pertimbangan"
CAT_LOW = "Perlu persiapan"
CAT_COLOR = {CAT_REC: C["mint"], CAT_MID: C["yellow"], CAT_LOW: C["pink"]}


# ==================================================
# FUNGSI BANTU
# ==================================================

def hash_password(password):
    return hashlib.sha256(password.encode("utf-8")).hexdigest()


def categorize(score):
    if score >= 75:
        return CAT_REC
    if score >= 55:
        return CAT_MID
    return CAT_LOW


def lighten(hex_color, factor=0.35):
    h = hex_color.lstrip("#")
    r, g, b = [int(h[i:i + 2], 16) for i in (0, 2, 4)]
    r, g, b = [int(v + (255 - v) * factor) for v in (r, g, b)]
    return "#{:02x}{:02x}{:02x}".format(r, g, b)


def fmt_dt(value):
    if isinstance(value, datetime):
        return value.strftime("%d-%m-%Y %H:%M")
    return str(value)


def to_int(value, name):
    try:
        number = int(str(value).strip())
    except ValueError:
        raise ValueError(name + " harus berupa angka bulat.")
    if number < 0:
        raise ValueError(name + " tidak boleh negatif.")
    return number


# ==================================================
# LAYER DATABASE (OOP)
# ==================================================

class MySQLDatabase:
    """Akses data ke MySQL. Database & tabel dibuat otomatis."""

    mode = "MySQL"

    def __init__(self, config):
        self.config = dict(config)
        boot = mysql.connector.connect(
            host=config["host"], user=config["user"],
            password=config["password"]
        )
        cur = boot.cursor()
        cur.execute(
            "CREATE DATABASE IF NOT EXISTS `{}` "
            "CHARACTER SET utf8mb4".format(config["database"])
        )
        boot.commit()
        cur.close()
        boot.close()

        self.conn = mysql.connector.connect(**self.config)
        self._create_tables()

    def _create_tables(self):
        self._run("""
            CREATE TABLE IF NOT EXISTS users (
                id INT AUTO_INCREMENT PRIMARY KEY,
                nama VARCHAR(100) NOT NULL,
                nim VARCHAR(30) NOT NULL,
                email VARCHAR(100) NOT NULL UNIQUE,
                password VARCHAR(64) NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)
        self._run("""
            CREATE TABLE IF NOT EXISTS students (
                id INT AUTO_INCREMENT PRIMARY KEY,
                nama VARCHAR(100) NOT NULL,
                nim VARCHAR(30) NOT NULL UNIQUE,
                prodi VARCHAR(100) NOT NULL
            )
        """)
        self._run("""
            CREATE TABLE IF NOT EXISTS simulations (
                id INT AUTO_INCREMENT PRIMARY KEY,
                nama VARCHAR(100) NOT NULL,
                nim VARCHAR(30) NOT NULL,
                minat VARCHAR(100),
                organisasi VARCHAR(100) NOT NULL,
                waktu INT NOT NULL,
                beban VARCHAR(10) NOT NULL,
                jam INT NOT NULL,
                score INT NOT NULL,
                result VARCHAR(40) NOT NULL,
                created_at DATETIME NOT NULL
            )
        """)

    def _run(self, sql, params=(), fetch=False):
        self.conn.ping(reconnect=True, attempts=2, delay=1)
        cur = self.conn.cursor(dictionary=True)
        try:
            cur.execute(sql, params)
            if fetch:
                return cur.fetchall()
            self.conn.commit()
            return cur.lastrowid
        finally:
            cur.close()

    # ---- users
    def register_user(self, nama, nim, email, password):
        try:
            self._run(
                "INSERT INTO users (nama, nim, email, password) "
                "VALUES (%s, %s, %s, %s)",
                (nama, nim, email, hash_password(password))
            )
            return True, "Registrasi berhasil."
        except mysql.connector.IntegrityError:
            return False, "Email sudah terdaftar."

    def login(self, email, password):
        rows = self._run(
            "SELECT id, nama, nim, email FROM users "
            "WHERE email=%s AND password=%s",
            (email, hash_password(password)), fetch=True
        )
        return rows[0] if rows else None

    # ---- students (CRUD)
    def list_students(self):
        return self._run(
            "SELECT id, nama, nim, prodi FROM students ORDER BY nama",
            fetch=True
        )

    def add_student(self, nama, nim, prodi):
        try:
            self._run(
                "INSERT INTO students (nama, nim, prodi) VALUES (%s, %s, %s)",
                (nama, nim, prodi)
            )
            return True, "Data mahasiswa ditambahkan."
        except mysql.connector.IntegrityError:
            return False, "NIM sudah terdaftar."

    def update_student(self, sid, nama, nim, prodi):
        try:
            self._run(
                "UPDATE students SET nama=%s, nim=%s, prodi=%s WHERE id=%s",
                (nama, nim, prodi, sid)
            )
            return True, "Data mahasiswa diperbarui."
        except mysql.connector.IntegrityError:
            return False, "NIM sudah dipakai mahasiswa lain."

    def delete_student(self, sid):
        self._run("DELETE FROM students WHERE id=%s", (sid,))

    # ---- simulations
    def list_simulations(self):
        return self._run(
            "SELECT * FROM simulations ORDER BY id", fetch=True
        )

    def add_simulation(self, r):
        return self._run(
            "INSERT INTO simulations (nama, nim, minat, organisasi, waktu, "
            "beban, jam, score, result, created_at) "
            "VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)",
            (r["nama"], r["nim"], r["minat"], r["organisasi"], r["waktu"],
             r["beban"], r["jam"], r["score"], r["result"], r["created_at"])
        )

    def delete_simulation(self, sid):
        self._run("DELETE FROM simulations WHERE id=%s", (sid,))


class MemoryDatabase:
    """Cadangan bila MySQL tidak tersedia. Antarmuka sama dengan MySQLDatabase."""

    mode = "Memori (tanpa MySQL)"

    def __init__(self):
        self.users = [{
            "id": 1, "nama": "Demo", "nim": "000000",
            "email": "demo@decide.com", "password": hash_password("demo123")
        }]
        self.students = []
        self.sims = []
        self._ids = {"user": 2, "student": 1, "sim": 1}

    def _next(self, key):
        value = self._ids[key]
        self._ids[key] += 1
        return value

    def register_user(self, nama, nim, email, password):
        if any(u["email"] == email for u in self.users):
            return False, "Email sudah terdaftar."
        self.users.append({
            "id": self._next("user"), "nama": nama, "nim": nim,
            "email": email, "password": hash_password(password)
        })
        return True, "Registrasi berhasil."

    def login(self, email, password):
        h = hash_password(password)
        for u in self.users:
            if u["email"] == email and u["password"] == h:
                return {k: u[k] for k in ("id", "nama", "nim", "email")}
        return None

    def list_students(self):
        return sorted((dict(s) for s in self.students),
                      key=lambda s: s["nama"].lower())

    def add_student(self, nama, nim, prodi):
        if any(s["nim"] == nim for s in self.students):
            return False, "NIM sudah terdaftar."
        self.students.append({
            "id": self._next("student"), "nama": nama,
            "nim": nim, "prodi": prodi
        })
        return True, "Data mahasiswa ditambahkan."

    def update_student(self, sid, nama, nim, prodi):
        if any(s["nim"] == nim and s["id"] != sid for s in self.students):
            return False, "NIM sudah dipakai mahasiswa lain."
        for s in self.students:
            if s["id"] == sid:
                s.update(nama=nama, nim=nim, prodi=prodi)
        return True, "Data mahasiswa diperbarui."

    def delete_student(self, sid):
        self.students = [s for s in self.students if s["id"] != sid]

    def list_simulations(self):
        return [dict(s) for s in self.sims]

    def add_simulation(self, r):
        row = dict(r)
        row["id"] = self._next("sim")
        self.sims.append(row)
        return row["id"]

    def delete_simulation(self, sid):
        self.sims = [s for s in self.sims if s["id"] != sid]


def connect_database():
    """Return (database, pesan_error_atau_None)."""
    if not MYSQL_AVAILABLE:
        return MemoryDatabase(), (
            "Paket mysql-connector-python belum terpasang.\n"
            "Jalankan:  pip install mysql-connector-python"
        )
    try:
        return MySQLDatabase(DB_CONFIG), None
    except Exception as error:
        return MemoryDatabase(), (
            "Tidak dapat terhubung ke MySQL:\n{}\n\n"
            "Periksa DB_CONFIG dan pastikan server MySQL aktif.".format(error)
        )


# ==================================================
# KOMPONEN NEO-BRUTALISM
# ==================================================

class ShadowBox(tk.Frame):
    """Frame dengan border tebal dan bayangan hitam offset (hard shadow)."""

    def __init__(self, parent, bg=None, shadow=5, border=2, **kw):
        self.outer = tk.Frame(parent, bg=parent.cget("bg"))
        self._sh = shadow
        shade = tk.Frame(self.outer, bg=INK)
        shade.place(x=shadow, y=shadow, relwidth=1, relheight=1,
                    width=-shadow, height=-shadow)
        super().__init__(
            self.outer, bg=bg or C["white"],
            highlightbackground=INK, highlightcolor=INK,
            highlightthickness=border, bd=0, **kw
        )
        self._set_face(False)

    def _set_face(self, pressed):
        s = self._sh
        if pressed:
            tk.Frame.pack_configure(self, padx=(s, 0), pady=(s, 0),
                                    fill="both", expand=True)
        else:
            tk.Frame.pack_configure(self, padx=(0, s), pady=(0, s),
                                    fill="both", expand=True)

    # geometri didelegasikan ke frame luar
    def pack(self, **kw):
        self.outer.pack(**kw)

    def grid(self, **kw):
        self.outer.grid(**kw)

    def place(self, **kw):
        self.outer.place(**kw)

    def pack_forget(self):
        self.outer.pack_forget()


class NeoButton(ShadowBox):
    """Tombol dengan efek 'tertekan' khas neo-brutalism."""

    def __init__(self, parent, text, command, bg=None, fg=None, shadow=4,
                 padx=16, pady=8, size=10, width=None):
        self.base = bg or C["yellow"]
        super().__init__(parent, self.base, shadow=shadow)
        self.command = command
        self.label = tk.Label(
            self, text=text, bg=self.base, fg=fg or INK,
            font=(FONT, size, "bold"), padx=padx, pady=pady,
            cursor="hand2", width=width
        )
        self.label.pack(fill="both", expand=True)
        for widget in (self, self.label):
            widget.bind("<ButtonPress-1>", self._press)
            widget.bind("<ButtonRelease-1>", self._release)
            widget.bind("<Enter>", self._enter)
            widget.bind("<Leave>", self._leave)

    def set_text(self, text):
        self.label.config(text=text)

    def _press(self, _event):
        self._set_face(True)

    def _release(self, _event):
        self._set_face(False)
        if self.command:
            self.command()

    def _enter(self, _event):
        self.label.config(bg=lighten(self.base))

    def _leave(self, _event):
        self.label.config(bg=self.base)


class NeoKit:
    """Kumpulan pembuat widget bergaya neo-brutalism."""

    def lbl(self, parent, text, size=10, color=None, bold=False,
            bg=None, **kw):
        return tk.Label(
            parent, text=text, bg=bg or parent.cget("bg"),
            fg=color or INK,
            font=(FONT, size, "bold" if bold else "normal"), **kw
        )

    def card(self, parent, color=None, shadow=5):
        return ShadowBox(parent, color or C["white"], shadow=shadow)

    def entry(self, parent, width=30, show=None):
        return tk.Entry(
            parent, width=width, font=(FONT, 11), bg=C["white"], fg=INK,
            relief="flat", bd=0, highlightthickness=2,
            highlightbackground=INK, highlightcolor=INK,
            insertbackground=INK, show=show
        )

    def button(self, parent, text, command, color=None, **kw):
        return NeoButton(parent, text, command, color, **kw)

    def badge(self, parent, text, color, size=8):
        return tk.Label(
            parent, text=text, bg=color, fg=INK,
            font=(FONT, size, "bold"), padx=8, pady=2,
            highlightbackground=INK, highlightthickness=1
        )

    def logo(self, parent, size=34, icon_only=False):
        """Logo DECIDE: kotak kuning dengan panah bercabang (pilihan jalur)."""
        bg = parent.cget("bg")
        font = tkfont.Font(family=FONT, size=max(10, int(size * 0.62)),
                           weight="bold")
        pad = 6
        box = size - 4
        width = size + pad * 2
        if not icon_only:
            width += 14 + font.measure("DECIDE")
        height = size + pad * 2

        cv = tk.Canvas(parent, width=width, height=height, bg=bg,
                       highlightthickness=0)
        x, y = pad, pad
        cv.create_rectangle(x + 4, y + 4, x + 4 + box, y + 4 + box,
                            fill=INK, outline=INK)
        cv.create_rectangle(x, y, x + box, y + box,
                            fill=C["yellow"], outline=INK, width=3)
        cx = x + box / 2
        cv.create_line(cx, y + box * 0.82, cx, y + box * 0.5,
                       fill=INK, width=3, capstyle="round")
        for tx in (x + box * 0.25, x + box * 0.75):
            cv.create_line(cx, y + box * 0.5, tx, y + box * 0.22,
                           fill=INK, width=3, arrow=tk.LAST,
                           arrowshape=(8, 9, 4), capstyle="round")
        if not icon_only:
            cv.create_text(x + box + 18, height / 2, text="DECIDE",
                           anchor="w", fill=INK, font=font)
        return cv

    def make_tree(self, parent, cols, height=10):
        wrap = tk.Frame(parent, bg=parent.cget("bg"))
        tree = ttk.Treeview(
            wrap, columns=[c[0] for c in cols], show="headings",
            style="Neo.Treeview", selectmode="browse", height=height
        )
        sb = ttk.Scrollbar(wrap, orient="vertical", command=tree.yview,
                           style="Neo.Vertical.TScrollbar")
        tree.configure(yscrollcommand=sb.set)
        for key, title, width in cols:
            tree.heading(key, text=title, anchor="w")
            tree.column(key, width=width, anchor="w")
        sb.pack(side="right", fill="y")
        tree.pack(side="left", fill="both", expand=True)
        return wrap, tree

    # ---------- grafik berbasis canvas ----------
    def draw_line_chart(self, canvas, values):
        canvas.delete("all")
        w, h = canvas.winfo_width(), canvas.winfo_height()
        if w < 60 or h < 60:
            return
        left, right, top, bottom = 34, 14, 14, 26
        x0, x1, y0, y1 = left, w - right, top, h - bottom

        for i in range(5):
            v = i * 25
            y = y1 - (y1 - y0) * v / 100
            canvas.create_line(x0, y, x1, y, fill="#CFC8B8", dash=(3, 3))
            canvas.create_text(left - 6, y, text=str(v), anchor="e",
                               fill=C["muted"], font=(FONT, 8))
        canvas.create_line(x0, y0, x0, y1, fill=INK, width=2)
        canvas.create_line(x0, y1, x1, y1, fill=INK, width=2)

        if not values:
            canvas.create_text((x0 + x1) / 2, (y0 + y1) / 2,
                               text="Belum ada data simulasi",
                               fill=C["muted"], font=(FONT, 10, "bold"))
            return

        n = len(values)
        pts = []
        for i, v in enumerate(values):
            frac = i / (n - 1) if n > 1 else 0.5
            pts.append((x0 + 20 + (x1 - x0 - 40) * frac,
                        y1 - (y1 - y0) * v / 100))
        if n > 1:
            poly = [c for p in pts for c in p] + [pts[-1][0], y1,
                                                   pts[0][0], y1]
            canvas.create_polygon(poly, fill=C["blue2"], outline="")
            canvas.create_line(*[c for p in pts for c in p],
                               fill=INK, width=3)
        for i, (x, y) in enumerate(pts):
            canvas.create_rectangle(x - 6, y - 6, x + 6, y + 6,
                                    fill=C["yellow"], outline=INK, width=2)
            canvas.create_text(x, y1 + 13, text="#" + str(i + 1),
                               fill=C["muted"], font=(FONT, 8))

    def draw_donut(self, canvas, counts, total):
        canvas.delete("all")
        w, h = canvas.winfo_width(), canvas.winfo_height()
        if w < 40 or h < 40:
            return
        r = min(w, h) / 2 - 6
        cx, cy = w / 2, h / 2
        box = (cx - r, cy - r, cx + r, cy + r)

        if total == 0:
            canvas.create_oval(box, fill=C["light"], outline=INK, width=2)
        else:
            nonzero = [(c, v) for c, v in counts if v]
            if len(nonzero) == 1:
                canvas.create_oval(box, fill=nonzero[0][0],
                                   outline=INK, width=2)
            else:
                start = 90
                for color, v in nonzero:
                    extent = -360 * v / total
                    canvas.create_arc(box, start=start, extent=extent,
                                      fill=color, outline=INK, width=2,
                                      style="pieslice")
                    start += extent
        hole = r * 0.52
        canvas.create_oval(cx - hole, cy - hole, cx + hole, cy + hole,
                           fill=C["white"], outline=INK, width=2)
        canvas.create_text(cx, cy - 6, text=str(total),
                           fill=INK, font=(FONT, 18, "bold"))
        canvas.create_text(cx, cy + 14, text="simulasi",
                           fill=C["muted"], font=(FONT, 8))

    def draw_bar(self, canvas, percent, color):
        canvas.delete("all")
        w, h = canvas.winfo_width(), canvas.winfo_height()
        if w < 10:
            return
        canvas.create_rectangle(2, 2, w - 2, h - 2, fill=C["white"],
                                outline=INK, width=2)
        fill_w = 2 + (w - 4) * max(0, min(100, percent)) / 100
        if percent > 0:
            canvas.create_rectangle(2, 2, fill_w, h - 2, fill=color,
                                    outline=INK, width=2)


# ==================================================
# APLIKASI UTAMA
# ==================================================

class DecideApp(NeoKit):

    MENUS = [
        ("overview", "Dashboard"),
        ("simulation", "Simulasi"),
        ("students", "Data Mahasiswa"),
        ("history", "Riwayat"),
        ("reports", "Laporan"),
        ("settings", "Pengaturan"),
    ]

    def __init__(self, root):
        self.root = root
        self.root.title("DECIDE | Simulator Keputusan Mahasiswa")
        self.root.geometry("1366x800")
        self.root.minsize(1180, 740)
        self.root.configure(bg=C["bg"])
        try:
            self.root.state("zoomed")
        except tk.TclError:
            pass

        self.db, self.db_error = connect_database()
        self.user = {"nama": "Mahasiswa", "email": ""}
        self.current_page = "overview"
        self.collapsed = False
        self.nav_labels = {}
        self.search_var = tk.StringVar()
        today = date.today()
        self.cal_year, self.cal_month = today.year, today.month

        self.setup_style()
        self.show_welcome()

        if self.db_error:
            self.root.after(
                400, lambda: messagebox.showwarning(
                    "Mode memori",
                    self.db_error + "\n\nAplikasi berjalan dalam mode memori. "
                    "Data tidak disimpan permanen."
                )
            )

    # ==================================================
    # STYLE TTK
    # ==================================================

    def setup_style(self):
        style = ttk.Style()
        style.theme_use("clam")

        style.configure(
            "Neo.Treeview", background=C["white"], foreground=INK,
            fieldbackground=C["white"], rowheight=34, font=(FONT, 10),
            borderwidth=0, relief="flat"
        )
        style.layout("Neo.Treeview",
                     [("Treeview.treearea", {"sticky": "nswe"})])
        style.configure(
            "Neo.Treeview.Heading", background=C["yellow"], foreground=INK,
            font=(FONT, 10, "bold"), relief="flat", padding=9,
            borderwidth=2, bordercolor=INK
        )
        style.map("Neo.Treeview",
                  background=[("selected", C["lavender"])],
                  foreground=[("selected", INK)])
        style.map("Neo.Treeview.Heading",
                  background=[("active", lighten(C["yellow"]))])

        style.configure(
            "Neo.Vertical.TScrollbar", background=C["yellow"],
            troughcolor=C["light"], bordercolor=INK, arrowcolor=INK,
            lightcolor=C["yellow"], darkcolor=C["yellow"]
        )
        style.configure(
            "Neo.TCombobox", fieldbackground=C["white"],
            background=C["yellow"], foreground=INK, bordercolor=INK,
            lightcolor=INK, darkcolor=INK, arrowcolor=INK,
            padding=7, borderwidth=2
        )
        style.map("Neo.TCombobox",
                  fieldbackground=[("readonly", C["white"])],
                  selectbackground=[("readonly", C["white"])],
                  selectforeground=[("readonly", INK)])

    # ==================================================
    # UTILITAS UMUM
    # ==================================================

    def clear(self):
        for widget in self.root.winfo_children():
            widget.destroy()

    def first_name(self):
        return (self.user.get("nama") or "Mahasiswa").split()[0]

    def new_page(self):
        page = tk.Frame(self.content, bg=C["bg"])
        page.pack(fill="both", expand=True)
        return page

    def page_header(self, parent, eyebrow, title, subtitle):
        head = tk.Frame(parent, bg=C["bg"])
        head.pack(fill="x", pady=(0, 14))
        self.lbl(head, eyebrow.upper(), 9, C["muted"], True).pack(anchor="w")
        self.lbl(head, title, 22, INK, True).pack(anchor="w", pady=(2, 0))
        self.lbl(head, subtitle, 10, C["muted"]).pack(anchor="w")
        return head

    def field(self, parent, label, widget_factory):
        group = tk.Frame(parent, bg=parent.cget("bg"))
        self.lbl(group, label, 9, INK, True).pack(anchor="w")
        widget = widget_factory(group)
        widget.pack(fill="x", pady=(4, 0), ipady=6)
        return group, widget

    # ==================================================
    # WELCOME
    # ==================================================

    def show_welcome(self):
        self.clear()
        page = tk.Frame(self.root, bg=C["bg"])
        page.pack(fill="both", expand=True)

        blocks = [
            (.07, .13, C["yellow"], 120), (.86, .16, C["pink"], 90),
            (.11, .70, C["mint"], 100), (.80, .66, C["lavender"], 140),
            (.45, .90, C["blue"], 70),
        ]
        for relx, rely, color, size in blocks:
            tk.Frame(page, bg=color, highlightbackground=INK,
                     highlightthickness=3, width=size,
                     height=size).place(relx=relx, rely=rely)

        card = self.card(page, C["white"], shadow=10)
        card.place(relx=.5, rely=.5, anchor="center")

        inner = tk.Frame(card, bg=C["white"])
        inner.pack(padx=70, pady=50)

        self.logo(inner, 60).pack()
        self.lbl(inner, "SIMULATOR KEPUTUSAN MAHASISWA", 11, C["muted"],
                 True).pack(pady=(6, 26))
        self.lbl(inner, "Every choice creates", 26, INK, True).pack()
        self.lbl(inner, "a different path.", 26, INK, True).pack()
        self.button(inner, "MULAI SIMULASI   →", self.show_login,
                    C["lavender"], size=12, padx=30, pady=12
                    ).pack(pady=(30, 0))

        self.lbl(page, "DECIDE  |  STUDENT DECISION SIMULATOR", 9,
                 C["muted"], True).pack(side="bottom", pady=14)

    # ==================================================
    # LOGIN
    # ==================================================

    def show_login(self):
        self.clear()
        page = tk.Frame(self.root, bg=C["bg"])
        page.pack(fill="both", expand=True)

        left = tk.Frame(page, bg=C["lavender"], width=520,
                        highlightbackground=INK, highlightthickness=2)
        left.pack(side="left", fill="y")
        left.pack_propagate(False)

        self.logo(left, 44).pack(anchor="w", padx=40, pady=(40, 0))
        self.lbl(left, "MAKE YOUR\nNEXT MOVE.", 34, INK, True,
                 justify="left").pack(anchor="w", padx=46, pady=(70, 28))

        for number, text, color in [
            ("01", "Kenali kemampuanmu.", C["white"]),
            ("02", "Pertimbangkan pilihanmu.", C["yellow"]),
            ("03", "Tentukan langkah terbaik.", C["mint"]),
        ]:
            sticker = self.card(left, color, shadow=5)
            sticker.pack(anchor="w", padx=46, pady=8)
            row = tk.Frame(sticker, bg=color)
            row.pack(padx=16, pady=10)
            self.lbl(row, number, 12, INK, True).pack(side="left")
            self.lbl(row, text, 12, INK, True).pack(side="left", padx=12)

        right = tk.Frame(page, bg=C["bg"])
        right.pack(side="left", fill="both", expand=True)

        form = self.card(right, C["white"], shadow=8)
        form.place(relx=.5, rely=.5, anchor="center")
        inner = tk.Frame(form, bg=C["white"])
        inner.pack(padx=44, pady=36)

        self.lbl(inner, "WELCOME BACK", 10, C["muted"], True).pack(anchor="w")
        self.lbl(inner, "Masuk ke DECIDE", 26, INK, True
                 ).pack(anchor="w", pady=(4, 2))
        self.lbl(inner, "Silakan masuk untuk melanjutkan.", 10, C["muted"]
                 ).pack(anchor="w", pady=(0, 20))

        self.lbl(inner, "EMAIL", 9, INK, True).pack(anchor="w")
        email = self.entry(inner, 36)
        email.pack(ipady=8, pady=(4, 12))

        self.lbl(inner, "PASSWORD", 9, INK, True).pack(anchor="w")
        password = self.entry(inner, 36, "*")
        password.pack(ipady=8, pady=(4, 6))

        if isinstance(self.db, MemoryDatabase):
            self.lbl(inner, "Akun demo: demo@decide.com / demo123", 9,
                     C["muted"]).pack(anchor="w", pady=(2, 0))

        def do_login(_event=None):
            if not email.get().strip() or not password.get():
                messagebox.showwarning("Login",
                                       "Email dan password wajib diisi.")
                return
            try:
                user = self.db.login(email.get().strip().lower(),
                                     password.get())
            except Exception as error:
                messagebox.showerror("Database", str(error))
                return
            if not user:
                messagebox.showerror("Login",
                                     "Email atau password salah.")
                return
            self.user = user
            self.show_dashboard()

        password.bind("<Return>", do_login)
        email.bind("<Return>", do_login)

        self.button(inner, "LOGIN   →", do_login, C["yellow"],
                    size=11, pady=11).pack(fill="x", pady=(18, 14))

        row = tk.Frame(inner, bg=C["white"])
        row.pack()
        self.lbl(row, "Belum punya akun?", 10, C["muted"]).pack(side="left")
        link = tk.Label(row, text="Daftar sekarang", bg=C["white"],
                        fg=INK, font=(FONT, 10, "bold", "underline"),
                        cursor="hand2")
        link.pack(side="left", padx=6)
        link.bind("<Button-1>", lambda e: self.show_register())

    # ==================================================
    # REGISTER
    # ==================================================

    def show_register(self):
        self.clear()
        page = tk.Frame(self.root, bg=C["bg"])
        page.pack(fill="both", expand=True)

        for relx, rely, color, size in [(.08, .12, C["pink"], 100),
                                        (.84, .70, C["mint"], 120)]:
            tk.Frame(page, bg=color, highlightbackground=INK,
                     highlightthickness=3, width=size,
                     height=size).place(relx=relx, rely=rely)

        form = self.card(page, C["white"], shadow=8)
        form.place(relx=.5, rely=.5, anchor="center")
        inner = tk.Frame(form, bg=C["white"])
        inner.pack(padx=48, pady=30)

        self.logo(inner, 34).pack()
        self.lbl(inner, "Buat akun baru", 22, INK, True).pack(pady=(8, 10))

        fields = {}
        for name in ["Nama lengkap", "NIM", "Email", "Password"]:
            self.lbl(inner, name.upper(), 9, INK, True
                     ).pack(anchor="w", pady=(8, 0))
            e = self.entry(inner, 38, "*" if name == "Password" else None)
            e.pack(ipady=7, pady=(3, 0))
            fields[name] = e

        def register():
            data = {k: v.get().strip() for k, v in fields.items()}
            if not all(data.values()):
                messagebox.showwarning("Registrasi", "Lengkapi semua data.")
                return
            if "@" not in data["Email"]:
                messagebox.showwarning("Registrasi", "Format email tidak valid.")
                return
            if len(fields["Password"].get()) < 6:
                messagebox.showwarning("Registrasi",
                                       "Password minimal 6 karakter.")
                return
            try:
                ok, msg = self.db.register_user(
                    data["Nama lengkap"], data["NIM"],
                    data["Email"].lower(), fields["Password"].get()
                )
            except Exception as error:
                messagebox.showerror("Database", str(error))
                return
            if ok:
                messagebox.showinfo("Registrasi", msg + " Silakan login.")
                self.show_login()
            else:
                messagebox.showwarning("Registrasi", msg)

        self.button(inner, "BUAT AKUN", register, C["lavender"],
                    size=11, pady=10).pack(fill="x", pady=(22, 10))
        back = tk.Label(inner, text="← Kembali ke login", bg=C["white"],
                        fg=INK, font=(FONT, 10, "bold"), cursor="hand2")
        back.pack()
        back.bind("<Button-1>", lambda e: self.show_login())

    # ==================================================
    # DASHBOARD LAYOUT
    # ==================================================

    def show_dashboard(self):
        self.clear()
        self.nav_labels = {}
        self.sidebar_host = tk.Frame(self.root, bg=C["bg"])
        self.sidebar_host.pack(side="left", fill="y", padx=(14, 0), pady=14)

        self.body = tk.Frame(self.root, bg=C["bg"])
        self.body.pack(side="left", fill="both", expand=True,
                       padx=14, pady=14)

        self.build_sidebar()
        self.build_topbar()
        self.content = tk.Frame(self.body, bg=C["bg"])
        self.content.pack(fill="both", expand=True, pady=(14, 0))
        self.navigate("overview")

    def build_sidebar(self):
        for w in self.sidebar_host.winfo_children():
            w.destroy()
        self.nav_labels = {}

        box = self.card(self.sidebar_host, C["lavender"], shadow=7)
        box.configure(width=84 if self.collapsed else 236)
        box.pack_propagate(False)
        box.pack(fill="y", expand=True)

        self.logo(box, 34, icon_only=self.collapsed).pack(pady=(18, 18))

        for key, text in self.MENUS:
            label = tk.Label(
                box,
                text=text,
                anchor="center" if self.collapsed else "w",
                bg=C["lavender"], fg=INK, font=(FONT, 11, "bold"),
                padx=14, pady=10, cursor="hand2",
                highlightthickness=2, highlightbackground=C["lavender"]
            )
            label.pack(fill="x", padx=12, pady=3)
            label.bind("<Button-1>", lambda e, k=key: self.navigate(k))
            label.bind("<Enter>", lambda e, k=key: self._menu_hover(k, True))
            label.bind("<Leave>", lambda e, k=key: self._menu_hover(k, False))
            self.nav_labels[key] = label

        # tombol ciutkan (paling bawah)
        toggle = tk.Label(
            box, text="»" if self.collapsed else "«   Ciutkan",
            bg=C["lavender"], fg=INK, font=(FONT, 10, "bold"),
            cursor="hand2", pady=8
        )
        toggle.pack(side="bottom", fill="x", padx=12, pady=(0, 10))
        toggle.bind("<Button-1>", lambda e: self.toggle_sidebar())

        if not self.collapsed:
            tip = self.card(box, C["yellow"], shadow=5)
            tip.pack(side="bottom", fill="x", padx=14, pady=10)
            self.lbl(tip, "★", 26, INK, True).pack(pady=(10, 0))
            self.lbl(tip, "Tips Keputusan", 11, INK, True).pack()
            self.lbl(tip, "Skor hanyalah alat bantu\npertimbangan, bukan\nkeputusan mutlak.",
                     9, INK, justify="center").pack(pady=(2, 8))
            self.button(tip, "Mulai Simulasi",
                        lambda: self.navigate("simulation"), C["white"],
                        size=9, padx=10, pady=6).pack(pady=(0, 12))

        self.set_active_menu(self.current_page)

    def _menu_hover(self, key, inside):
        if key == self.current_page or key not in self.nav_labels:
            return
        self.nav_labels[key].config(
            bg=lighten(C["lavender"]) if inside else C["lavender"],
            highlightbackground=lighten(C["lavender"]) if inside
            else C["lavender"]
        )

    def set_active_menu(self, key):
        for k, label in self.nav_labels.items():
            if k == key:
                label.config(bg=C["yellow"], highlightbackground=INK)
            else:
                label.config(bg=C["lavender"],
                             highlightbackground=C["lavender"])

    def toggle_sidebar(self):
        self.collapsed = not self.collapsed
        self.build_sidebar()

    def build_topbar(self):
        bar = tk.Frame(self.body, bg=C["bg"])
        bar.pack(fill="x")

        # profil (kanan)
        profile = self.card(bar, C["white"], shadow=4)
        profile.pack(side="right")
        pin = tk.Frame(profile, bg=C["white"])
        pin.pack(padx=12, pady=6)
        avatar = tk.Canvas(pin, width=38, height=38, bg=C["white"],
                           highlightthickness=0)
        avatar.create_oval(2, 2, 36, 36, fill=C["lavender"],
                           outline=INK, width=2)
        avatar.create_text(19, 19, text=self.first_name()[0].upper(),
                           fill=INK, font=(FONT, 13, "bold"))
        avatar.pack(side="left")
        info = tk.Frame(pin, bg=C["white"])
        info.pack(side="left", padx=(10, 2))
        self.lbl(info, self.user.get("nama", "Mahasiswa"), 10, INK, True
                 ).pack(anchor="w")
        self.lbl(info, "Mahasiswa", 8, C["muted"]).pack(anchor="w")

        # notifikasi
        self.notif_btn = self.button(bar, "⚑  0", self.show_notifications,
                                     C["pink"], padx=14, pady=10)
        self.notif_btn.pack(side="right", padx=14)

        # pencarian (kiri)
        search = self.card(bar, C["white"], shadow=4)
        search.pack(side="left", fill="x", expand=True, padx=(0, 6))
        sin = tk.Frame(search, bg=C["white"])
        sin.pack(fill="x", padx=12, pady=8)
        self.lbl(sin, "⌕", 14, INK, True).pack(side="left")
        entry = tk.Entry(sin, textvariable=self.search_var,
                         font=(FONT, 11), bg=C["white"], fg=INK, bd=0,
                         relief="flat", insertbackground=INK,
                         highlightthickness=0)
        entry.pack(side="left", fill="x", expand=True, padx=10, ipady=4)
        entry.bind("<Return>", lambda e: self.on_search())
        self.lbl(sin, "Enter untuk cari", 8, C["muted"]).pack(side="right")

    def on_search(self):
        if self.current_page == "students":
            self.navigate("students")
        else:
            self.navigate("history")

    def refresh_notif(self):
        try:
            count = sum(1 for s in self.db.list_simulations()
                        if s["score"] < 55)
        except Exception:
            count = 0
        self.notif_btn.set_text("⚑  {}".format(count))

    def show_notifications(self):
        low = [s for s in self.db.list_simulations() if s["score"] < 55]
        if not low:
            messagebox.showinfo("Notifikasi",
                                "Tidak ada simulasi yang perlu persiapan.")
            return
        lines = ["{} - {} ({})".format(s["nama"], s["organisasi"], s["score"])
                 for s in low[-8:]]
        messagebox.showinfo(
            "Perlu persiapan",
            "Simulasi dengan skor di bawah 55:\n\n" + "\n".join(lines)
        )

    def navigate(self, key):
        self.current_page = key
        for child in self.content.winfo_children():
            child.destroy()
        self.set_active_menu(key)
        self.refresh_notif()
        getattr(self, "page_" + key)()

    # ==================================================
    # OVERVIEW
    # ==================================================

    def page_overview(self):
        sims = self.db.list_simulations()
        total = len(sims)
        avg = round(sum(s["score"] for s in sims) / total) if total else 0
        rec = sum(1 for s in sims if s["score"] >= 75)
        low = sum(1 for s in sims if s["score"] < 55)
        n_students = len(self.db.list_students())

        page = self.new_page()
        page.columnconfigure(0, weight=1)
        page.columnconfigure(1, minsize=300)
        page.rowconfigure(0, weight=1)

        left = tk.Frame(page, bg=C["bg"])
        left.grid(row=0, column=0, sticky="nsew", padx=(0, 16))
        right = tk.Frame(page, bg=C["bg"])
        right.grid(row=0, column=1, sticky="nsew")

        # ---- sapaan
        head = tk.Frame(left, bg=C["bg"])
        head.pack(fill="x")
        text = tk.Frame(head, bg=C["bg"])
        text.pack(side="left")
        self.lbl(text, "Selamat datang, {}!".format(self.first_name()),
                 22, INK, True).pack(anchor="w")
        self.lbl(text, "Berikut ringkasan keputusan dan kesiapanmu hari ini.",
                 10, C["muted"]).pack(anchor="w")
        self.button(head, "+   Simulasi Baru",
                    lambda: self.navigate("simulation"), C["lavender"],
                    size=11, padx=20, pady=10).pack(side="right")

        # ---- statistik: 2 kolom ke samping x 2 baris ke bawah
        stats = tk.Frame(left, bg=C["bg"])
        stats.pack(fill="x", pady=14)
        items = [
            ("Total Simulasi", str(total), "semua aktivitas",
             C["lavender"], "▤"),
            ("Rata-rata Skor", "{}%".format(avg), "skor kesiapan",
             C["mint"], "◎"),
            ("Direkomendasikan", str(rec), "skor minimal 75",
             C["yellow"], "✓"),
            ("Perlu Persiapan", str(low), "skor di bawah 55",
             C["pink"], "⚑"),
        ]
        # Susunan statistik: tepat 2 kartu per baris (total 2 baris).
        # Kolom dibuat sama lebar dan baris diberi ruang untuk teks.
        for col in range(2):
            stats.columnconfigure(col, weight=1, uniform="stat", minsize=250)
        for row in range(2):
            stats.rowconfigure(row, weight=1)

        for i, (title, value, detail, color, icon) in enumerate(items):
            row_index = i // 2
            col_index = i % 2

            box = self.card(stats, color, shadow=5)
            box.grid(
                row=row_index,
                column=col_index,
                sticky="nsew",
                padx=(0, 10) if col_index == 0 else (5, 0),
                pady=(0, 12) if row_index == 0 else (0, 0)
            )

            row = tk.Frame(box, bg=color)
            row.pack(fill="both", expand=True, padx=16, pady=15)

            tk.Label(
                row, text=icon, bg=C["white"], fg=INK,
                font=(FONT, 16, "bold"), width=3, height=1,
                highlightbackground=INK, highlightthickness=2
            ).pack(side="left", padx=(0, 14))

            info = tk.Frame(row, bg=color)
            info.pack(side="left", fill="both", expand=True)

            title_label = self.lbl(info, title, 10, INK, True)
            title_label.pack(anchor="w", fill="x")
            title_label.configure(wraplength=220, justify="left")

            self.lbl(info, value, 24, INK, True).pack(anchor="w", pady=(2, 0))

            detail_label = self.lbl(info, detail, 9, INK)
            detail_label.pack(anchor="w", fill="x")
            detail_label.configure(wraplength=220, justify="left")

        # ---- simulasi terbaru
        box = self.card(left, C["white"])
        box.pack(fill="x")
        top = tk.Frame(box, bg=C["white"])
        top.pack(fill="x", padx=18, pady=(12, 4))
        self.lbl(top, "Simulasi Terbaru", 14, INK, True).pack(side="left")
        self.lbl(top, "{} mahasiswa terdaftar".format(n_students), 9,
                 C["muted"], True).pack(side="right")

        tabs = tk.Frame(box, bg=C["white"])
        tabs.pack(fill="x", padx=18, pady=(0, 4))
        listing = tk.Frame(box, bg=C["white"])
        listing.pack(fill="x", padx=18, pady=(2, 12))

        tab_defs = [("all", "Semua"), ("rec", "Direkomendasikan"),
                    ("mid", "Pertimbangan"), ("low", "Persiapan")]
        tab_labels = {}

        def match(key, s):
            return (key == "all"
                    or (key == "rec" and s["score"] >= 75)
                    or (key == "mid" and 55 <= s["score"] < 75)
                    or (key == "low" and s["score"] < 55))

        def render(key):
            for k, lab in tab_labels.items():
                active = k == key
                lab.config(bg=C["yellow"] if active else C["white"],
                           highlightbackground=INK if active else C["white"])
            for w in listing.winfo_children():
                w.destroy()
            rows = [s for s in reversed(sims) if match(key, s)][:4]
            if not rows:
                self.lbl(listing,
                         "Belum ada simulasi. Klik 'Simulasi Baru' untuk mulai.",
                         10, C["muted"]).pack(pady=18)
                return
            for s in rows:
                color = CAT_COLOR[categorize(s["score"])]
                row = tk.Frame(listing, bg=C["white"])
                row.pack(fill="x")
                row.columnconfigure(1, weight=1)
                tk.Frame(row, bg=color, width=14, height=14,
                         highlightbackground=INK, highlightthickness=2
                         ).grid(row=0, column=0, padx=(0, 12), pady=9)
                self.lbl(row, s["nama"], 10, INK, True
                         ).grid(row=0, column=1, sticky="w")
                self.badge(row, s["organisasi"], C["blue2"]
                           ).grid(row=0, column=2, padx=10)
                self.lbl(row, fmt_dt(s["created_at"]), 9, C["muted"]
                         ).grid(row=0, column=3, padx=10)
                self.badge(row, "{}  |  {}".format(s["score"],
                                                   categorize(s["score"])),
                           color).grid(row=0, column=4)
                tk.Frame(listing, bg="#E3DCC8", height=1).pack(fill="x")

        for key, title in tab_defs:
            lab = tk.Label(tabs, text=title, font=(FONT, 9, "bold"),
                           bg=C["white"], fg=INK, padx=10, pady=3,
                           cursor="hand2", highlightthickness=2,
                           highlightbackground=C["white"])
            lab.pack(side="left", padx=(0, 6))
            lab.bind("<Button-1>", lambda e, k=key: render(k))
            tab_labels[key] = lab
        render("all")

        # ---- grafik
        charts = tk.Frame(left, bg=C["bg"])
        charts.pack(fill="both", expand=True, pady=(14, 0))
        charts.columnconfigure(0, weight=3, uniform="ch")
        charts.columnconfigure(1, weight=2, uniform="ch")
        charts.rowconfigure(0, weight=1)

        c1 = self.card(charts, C["white"])
        c1.grid(row=0, column=0, sticky="nsew", padx=(0, 8))
        self.lbl(c1, "Aktivitas Skor", 13, INK, True
                 ).pack(anchor="w", padx=16, pady=(10, 0))
        self.lbl(c1, "7 simulasi terakhir", 9, C["muted"]
                 ).pack(anchor="w", padx=16)
        values = [s["score"] for s in sims[-7:]]
        line = tk.Canvas(c1, bg=C["white"], height=120,
                         highlightthickness=0)
        line.pack(fill="both", expand=True, padx=12, pady=(2, 8))
        line.bind("<Configure>",
                  lambda e: self.draw_line_chart(line, values))

        c2 = self.card(charts, C["white"])
        c2.grid(row=0, column=1, sticky="nsew", padx=(8, 0))
        self.lbl(c2, "Distribusi Hasil", 13, INK, True
                 ).pack(anchor="w", padx=16, pady=(10, 0))
        body = tk.Frame(c2, bg=C["white"])
        body.pack(fill="both", expand=True, padx=12, pady=(2, 10))
        counts = [(C["mint"], rec),
                  (C["yellow"], sum(1 for s in sims
                                    if 55 <= s["score"] < 75)),
                  (C["pink"], low)]
        donut = tk.Canvas(body, bg=C["white"], width=130, height=120,
                          highlightthickness=0)
        donut.pack(side="left")
        donut.bind("<Configure>",
                   lambda e: self.draw_donut(donut, counts, total))
        legend = tk.Frame(body, bg=C["white"])
        legend.pack(side="left", padx=8)
        for (color, n), name in zip(counts, ["Rekomendasi", "Pertimbangan",
                                             "Persiapan"]):
            r = tk.Frame(legend, bg=C["white"])
            r.pack(anchor="w", pady=3)
            tk.Frame(r, bg=color, width=12, height=12,
                     highlightbackground=INK, highlightthickness=2
                     ).pack(side="left")
            self.lbl(r, "{} ({})".format(name, n), 9, INK
                     ).pack(side="left", padx=6)

        # ---- kolom kanan: kalender
        self.build_calendar(right, sims)

        # progres
        prog = self.card(right, C["white"])
        prog.pack(fill="x", pady=14)
        ph = tk.Frame(prog, bg=C["white"])
        ph.pack(fill="x", padx=16, pady=(12, 4))
        self.lbl(ph, "Kesiapan Rata-rata", 12, INK, True).pack(side="left")
        self.lbl(ph, "{}%".format(avg), 14, INK, True).pack(side="right")
        bar = tk.Canvas(prog, bg=C["white"], height=24,
                        highlightthickness=0)
        bar.pack(fill="x", padx=16)
        bar.bind("<Configure>",
                 lambda e: self.draw_bar(bar, avg, C["green"]))
        self.lbl(prog, "{} dari {} simulasi direkomendasikan".format(rec, total),
                 9, C["muted"]).pack(anchor="w", padx=16, pady=(6, 12))

        # aksi cepat
        qa = self.card(right, C["yellow"])
        qa.pack(fill="x")
        self.lbl(qa, "Aksi Cepat", 12, INK, True
                 ).pack(anchor="w", padx=16, pady=(12, 6))
        for text, key in [("Mulai simulasi keputusan", "simulation"),
                          ("Kelola data mahasiswa", "students"),
                          ("Lihat riwayat simulasi", "history")]:
            self.button(qa, text, lambda k=key: self.navigate(k),
                        C["white"], size=9, pady=7
                        ).pack(fill="x", padx=16, pady=4)
        tk.Frame(qa, bg=C["yellow"], height=8).pack()

    def build_calendar(self, parent, sims):
        cal = self.card(parent, C["white"])
        cal.pack(fill="x")
        head = tk.Frame(cal, bg=C["white"])
        head.pack(fill="x", padx=14, pady=(12, 6))
        title = self.lbl(head, "", 12, INK, True)
        title.pack(side="left")
        grid = tk.Frame(cal, bg=C["white"])
        grid.pack(padx=12, pady=(0, 12))

        marked = {}
        for s in sims:
            d = s["created_at"]
            if isinstance(d, datetime):
                marked[(d.year, d.month, d.day)] = True

        def render():
            for w in grid.winfo_children():
                w.destroy()
            title.config(text="{} {}".format(MONTHS[self.cal_month],
                                             self.cal_year))
            for c, name in enumerate(WEEKDAYS):
                self.lbl(grid, name, 8, C["muted"], True, width=4
                         ).grid(row=0, column=c, pady=(0, 4))
            weeks = calendar.monthcalendar(self.cal_year, self.cal_month)
            today = date.today()
            for r, week in enumerate(weeks, start=1):
                for c, day in enumerate(week):
                    if day == 0:
                        tk.Label(grid, text="", bg=C["white"], width=4
                                 ).grid(row=r, column=c)
                        continue
                    is_today = (day, self.cal_month, self.cal_year) == \
                               (today.day, today.month, today.year)
                    has_sim = (self.cal_year, self.cal_month, day) in marked
                    bg = (C["yellow"] if is_today
                          else C["pink"] if has_sim else C["white"])
                    border = INK if (is_today or has_sim) else C["white"]
                    tk.Label(
                        grid, text=str(day), bg=bg, fg=INK, width=4,
                        font=(FONT, 9, "bold" if is_today or has_sim
                              else "normal"),
                        highlightthickness=2, highlightbackground=border
                    ).grid(row=r, column=c, padx=1, pady=1)

        def shift(delta):
            m = self.cal_month + delta
            y = self.cal_year
            if m < 1:
                m, y = 12, y - 1
            elif m > 12:
                m, y = 1, y + 1
            self.cal_month, self.cal_year = m, y
            render()

        self.button(head, ">", lambda: shift(1), C["lavender"], shadow=2,
                    padx=8, pady=1).pack(side="right")
        self.button(head, "<", lambda: shift(-1), C["lavender"], shadow=2,
                    padx=8, pady=1).pack(side="right", padx=8)
        render()

    # ==================================================
    # SIMULASI
    # ==================================================

    def page_simulation(self):
        page = self.new_page()
        self.page_header(page, "Decision Lab", "Simulator Keputusan",
                         "Analisis kesiapanmu sebelum bergabung dalam "
                         "organisasi kampus.")
        page.columnconfigure(0, weight=1)
        page.columnconfigure(1, minsize=320)

        wrap = tk.Frame(page, bg=C["bg"])
        wrap.pack(fill="both", expand=True)
        wrap.columnconfigure(0, weight=1)
        wrap.columnconfigure(1, minsize=320)
        wrap.rowconfigure(0, weight=1)

        form = self.card(wrap, C["white"])
        form.grid(row=0, column=0, sticky="nsew", padx=(0, 16))
        inner = tk.Frame(form, bg=C["white"])
        inner.pack(fill="both", expand=True, padx=22, pady=12)
        inner.columnconfigure(0, weight=1, uniform="f")
        inner.columnconfigure(1, weight=1, uniform="f")

        w = {}

        self.lbl(inner, "01  |  INFORMASI MAHASISWA", 11, C["muted"], True
                 ).grid(row=0, column=0, columnspan=2, sticky="w",
                        pady=(0, 6))

        def add(label, key, row, col, combo=None):
            group = tk.Frame(inner, bg=C["white"])
            group.grid(row=row, column=col, sticky="ew", pady=5,
                       padx=(0 if col == 0 else 8, 8 if col == 0 else 0))
            self.lbl(group, label.upper(), 9, INK, True).pack(anchor="w")
            if combo:
                widget = ttk.Combobox(group, style="Neo.TCombobox",
                                      values=combo, state="readonly",
                                      font=(FONT, 11))
                widget.set(combo[0])
                widget.pack(fill="x", pady=(4, 0))
            else:
                widget = self.entry(group, 20)
                widget.pack(fill="x", pady=(4, 0), ipady=6)
            w[key] = widget

        add("Nama mahasiswa", "nama", 1, 0)
        add("NIM", "nim", 1, 1)
        add("Minat organisasi", "minat", 2, 0)
        add("Nama organisasi", "organisasi", 2, 1)

        self.lbl(inner, "02  |  PENILAIAN KESIAPAN", 11, C["muted"], True
                 ).grid(row=3, column=0, columnspan=2, sticky="w",
                        pady=(16, 6))
        add("Waktu luang per minggu (jam)", "waktu", 4, 0)
        add("Beban akademik", "beban", 4, 1, ["Ringan", "Sedang", "Berat"])
        add("Jam kegiatan organisasi per minggu", "jam", 5, 0)

        def calculate():
            try:
                nama = w["nama"].get().strip()
                nim = w["nim"].get().strip()
                minat = w["minat"].get().strip()
                organisasi = w["organisasi"].get().strip()
                if not all([nama, nim, minat, organisasi]):
                    raise ValueError("Semua informasi mahasiswa harus diisi.")
                waktu = to_int(w["waktu"].get(), "Waktu luang")
                jam = to_int(w["jam"].get(), "Jam kegiatan organisasi")
                beban = w["beban"].get()

                # Perhitungan awal. Bobot dapat disesuaikan dengan metode
                # penelitian.
                score = (
                    min(waktu * 3, 30)
                    + {"Ringan": 30, "Sedang": 20, "Berat": 10}[beban]
                    + max(0, 25 - jam)
                    + 15
                )
                score = min(100, max(0, score))

                record = {
                    "nama": nama, "nim": nim, "minat": minat,
                    "organisasi": organisasi, "waktu": waktu,
                    "beban": beban, "jam": jam, "score": score,
                    "result": categorize(score),
                    "created_at": datetime.now().replace(microsecond=0),
                }
                self.db.add_simulation(record)
            except ValueError as error:
                messagebox.showwarning("Periksa data", str(error))
                return
            except Exception as error:
                messagebox.showerror("Database", str(error))
                return
            self.refresh_notif()
            self.show_result(record)

        self.button(inner, "ANALISIS KEPUTUSAN   →", calculate,
                    C["lavender"], size=11, padx=24, pady=11
                    ).grid(row=6, column=0, columnspan=2, sticky="e",
                           pady=(14, 2))

        # panel panduan
        guide = self.card(wrap, C["yellow"])
        guide.grid(row=0, column=1, sticky="nsew")
        gin = tk.Frame(guide, bg=C["yellow"])
        gin.pack(fill="both", expand=True, padx=20, pady=18)
        self.lbl(gin, "CARA MEMBACA SKOR", 10, INK, True).pack(anchor="w")
        self.lbl(gin, "Komponen penilaian", 16, INK, True
                 ).pack(anchor="w", pady=(2, 10))
        for text in ["• Waktu luang (maks. 30 poin)",
                     "• Beban akademik (10 - 30 poin)",
                     "• Jam organisasi (makin kecil makin baik)",
                     "• Nilai dasar 15 poin"]:
            self.lbl(gin, text, 10, INK).pack(anchor="w", pady=2)
        tk.Frame(gin, bg=INK, height=2).pack(fill="x", pady=14)
        for label, color in [("75 - 100   Sangat direkomendasikan", C["mint"]),
                             ("55 - 74   Perlu pertimbangan", C["white"]),
                             ("0 - 54   Perlu persiapan", C["pink"])]:
            self.badge(gin, label, color, 9).pack(anchor="w", pady=4)
        self.lbl(gin, "Hasil simulasi adalah alat bantu,\nbukan penilaian "
                      "mutlak kemampuan.", 9, INK, justify="left"
                 ).pack(anchor="w", pady=(16, 0))

    def show_result(self, record):
        win = tk.Toplevel(self.root)
        win.title("Hasil Simulasi DECIDE")
        win.geometry("540x600")
        win.configure(bg=C["bg"])
        win.transient(self.root)
        win.grab_set()

        self.logo(win, 32).pack(pady=(18, 8))

        box = self.card(win, C["white"], shadow=8)
        box.pack(fill="both", expand=True, padx=34, pady=(4, 24))
        score = record["score"]
        cat = categorize(score)
        color = CAT_COLOR[cat]

        self.lbl(box, "YOUR DECISION RESULT", 10, C["muted"], True
                 ).pack(pady=(18, 4))
        self.lbl(box, record["nama"], 20, INK, True).pack()
        self.lbl(box, record["organisasi"], 11, C["muted"]).pack(pady=3)
        self.lbl(box, "{}/100".format(score), 44, INK, True
                 ).pack(pady=(10, 4))

        bar = tk.Canvas(box, bg=C["white"], height=24, highlightthickness=0)
        bar.pack(fill="x", padx=36)
        bar.bind("<Configure>", lambda e: self.draw_bar(bar, score, color))

        self.badge(box, cat.upper(), color, 11).pack(pady=14)

        advice = {
            CAT_REC: "Waktu dan beban akademikmu mendukung. Kamu siap "
                     "bergabung, tetap jaga keseimbangan.",
            CAT_MID: "Kamu bisa bergabung, tetapi atur jadwal dengan hati-hati "
                     "dan pertimbangkan peran yang lebih ringan.",
            CAT_LOW: "Beban saat ini cukup berat. Pertimbangkan menunda atau "
                     "mengurangi jam kegiatan organisasi.",
        }[cat]
        self.lbl(box, advice, 10, INK, wraplength=380, justify="center"
                 ).pack(pady=4)
        self.lbl(box, "Hasil ini merupakan alat bantu pertimbangan,\n"
                      "bukan keputusan mutlak mengenai kemampuan mahasiswa.",
                 9, C["muted"], justify="center").pack(pady=14)

        def finish():
            win.destroy()
            self.navigate("history")

        self.button(box, "LIHAT RIWAYAT", finish, C["lavender"], size=10
                    ).pack(pady=(0, 6))
        self.button(box, "SELESAI", win.destroy, C["yellow"], size=10
                    ).pack(pady=(6, 16))

    # ==================================================
    # DATA MAHASISWA (CRUD)
    # ==================================================

    def page_students(self):
        page = self.new_page()
        self.page_header(page, "Database Management", "Data Mahasiswa",
                         "Tambah, lihat, edit, dan hapus data mahasiswa "
                         "(tersimpan di " + self.db.mode + ").")

        form = self.card(page, C["white"])
        form.pack(fill="x")
        fin = tk.Frame(form, bg=C["white"])
        fin.pack(fill="x", padx=18, pady=14)

        entries = {}
        row = tk.Frame(fin, bg=C["white"])
        row.pack(fill="x")
        for i, name in enumerate(["Nama", "NIM", "Program Studi"]):
            row.columnconfigure(i, weight=1, uniform="sf")
            group = tk.Frame(row, bg=C["white"])
            group.grid(row=0, column=i, sticky="ew",
                       padx=(0 if i == 0 else 8, 0))
            self.lbl(group, name.upper(), 9, INK, True).pack(anchor="w")
            e = self.entry(group, 20)
            e.pack(fill="x", pady=(4, 0), ipady=6)
            entries[name] = e

        tablebox = self.card(page, C["white"])
        tablebox.pack(fill="both", expand=True, pady=(14, 0))
        wrap, tree = self.make_tree(
            tablebox,
            [("nama", "Nama Mahasiswa", 280), ("nim", "NIM", 180),
             ("prodi", "Program Studi", 260)],
            height=9
        )
        wrap.pack(fill="both", expand=True, padx=14, pady=14)

        def values():
            return tuple(entries[k].get().strip() for k in entries)

        def clear_form():
            for e in entries.values():
                e.delete(0, "end")

        def refresh():
            tree.delete(*tree.get_children())
            q = self.search_var.get().strip().lower()
            for s in self.db.list_students():
                if q and q not in (s["nama"] + s["nim"] + s["prodi"]).lower():
                    continue
                tree.insert("", "end", iid=str(s["id"]),
                            values=(s["nama"], s["nim"], s["prodi"]))

        def selected_id():
            sel = tree.selection()
            if not sel:
                messagebox.showwarning("Data", "Pilih data mahasiswa dahulu.")
                return None
            return int(sel[0])

        def add():
            v = values()
            if not all(v):
                messagebox.showwarning("Data", "Lengkapi semua kolom.")
                return
            try:
                ok, msg = self.db.add_student(*v)
            except Exception as error:
                messagebox.showerror("Database", str(error))
                return
            if ok:
                clear_form()
                refresh()
            else:
                messagebox.showwarning("Data", msg)

        def edit():
            sid = selected_id()
            if sid is None:
                return
            v = values()
            if not all(v):
                messagebox.showwarning("Data", "Isi data baru terlebih dahulu.")
                return
            try:
                ok, msg = self.db.update_student(sid, *v)
            except Exception as error:
                messagebox.showerror("Database", str(error))
                return
            if ok:
                clear_form()
                refresh()
            else:
                messagebox.showwarning("Data", msg)

        def delete():
            sid = selected_id()
            if sid is None:
                return
            if not messagebox.askyesno("Konfirmasi",
                                       "Hapus data mahasiswa ini?"):
                return
            try:
                self.db.delete_student(sid)
            except Exception as error:
                messagebox.showerror("Database", str(error))
                return
            clear_form()
            refresh()

        def load_selected(_event=None):
            sel = tree.selection()
            if not sel:
                return
            for e, value in zip(entries.values(),
                                tree.item(sel[0], "values")):
                e.delete(0, "end")
                e.insert(0, value)

        tree.bind("<<TreeviewSelect>>", load_selected)

        actions = tk.Frame(fin, bg=C["white"])
        actions.pack(anchor="w", pady=(14, 0))
        for text, cmd, color in [("+ TAMBAH", add, C["mint"]),
                                 ("EDIT", edit, C["yellow"]),
                                 ("HAPUS", delete, C["pink"]),
                                 ("BERSIHKAN", clear_form, C["blue"])]:
            self.button(actions, text, cmd, color).pack(side="left",
                                                        padx=(0, 12))
        refresh()

    # ==================================================
    # RIWAYAT
    # ==================================================

    def page_history(self):
        page = self.new_page()
        head = self.page_header(page, "Simulation Records",
                                "Riwayat Simulasi",
                                "Semua hasil simulasi yang dilakukan.")
        box = self.card(page, C["white"])
        box.pack(fill="both", expand=True)
        wrap, tree = self.make_tree(
            box,
            [("nama", "Mahasiswa", 170), ("nim", "NIM", 110),
             ("organisasi", "Organisasi", 150), ("score", "Skor", 60),
             ("result", "Rekomendasi", 180), ("date", "Tanggal", 140)],
            height=12
        )
        wrap.pack(fill="both", expand=True, padx=14, pady=14)

        def refresh():
            tree.delete(*tree.get_children())
            q = self.search_var.get().strip().lower()
            for s in reversed(self.db.list_simulations()):
                hay = (s["nama"] + s["nim"] + s["organisasi"]).lower()
                if q and q not in hay:
                    continue
                tree.insert("", "end", iid=str(s["id"]), values=(
                    s["nama"], s["nim"], s["organisasi"], s["score"],
                    s["result"], fmt_dt(s["created_at"])))

        def delete():
            sel = tree.selection()
            if not sel:
                messagebox.showwarning("Riwayat", "Pilih data yang dihapus.")
                return
            if not messagebox.askyesno("Konfirmasi",
                                       "Hapus riwayat simulasi ini?"):
                return
            try:
                self.db.delete_simulation(int(sel[0]))
            except Exception as error:
                messagebox.showerror("Database", str(error))
                return
            refresh()
            self.refresh_notif()

        def export():
            path = filedialog.asksaveasfilename(
                defaultextension=".csv",
                filetypes=[("CSV", "*.csv")],
                initialfile="riwayat_decide.csv"
            )
            if not path:
                return
            with open(path, "w", newline="", encoding="utf-8-sig") as f:
                writer = csv.writer(f)
                writer.writerow(["Mahasiswa", "NIM", "Organisasi", "Skor",
                                 "Rekomendasi", "Tanggal"])
                for s in self.db.list_simulations():
                    writer.writerow([s["nama"], s["nim"], s["organisasi"],
                                     s["score"], s["result"],
                                     fmt_dt(s["created_at"])])
            messagebox.showinfo("Ekspor", "Riwayat berhasil diekspor.")

        btns = tk.Frame(head, bg=C["bg"])
        btns.pack(anchor="e", pady=(0, 0))
        self.button(btns, "EKSPOR CSV", export, C["mint"]
                    ).pack(side="left", padx=(0, 12))
        self.button(btns, "HAPUS TERPILIH", delete, C["pink"]
                    ).pack(side="left")
        refresh()

    # ==================================================
    # LAPORAN
    # ==================================================

    def page_reports(self):
        sims = self.db.list_simulations()
        total = len(sims)
        avg = round(sum(s["score"] for s in sims) / total) if total else 0
        best = max((s["score"] for s in sims), default=0)
        rec = sum(1 for s in sims if s["score"] >= 75)

        page = self.new_page()
        self.page_header(page, "Analytics", "Laporan Simulasi",
                         "Ringkasan hasil analisis keputusan mahasiswa.")

        row = tk.Frame(page, bg=C["bg"])
        row.pack(fill="x")
        for i, (title, value, color) in enumerate([
            ("TOTAL SIMULASI", total, C["lavender"]),
            ("RATA-RATA SKOR", "{}%".format(avg), C["yellow"]),
            ("SKOR TERTINGGI", best, C["pink"]),
            ("DIREKOMENDASIKAN", rec, C["mint"]),
        ]):
            row.columnconfigure(i, weight=1, uniform="r")
            box = self.card(row, color)
            box.grid(row=0, column=i, sticky="nsew",
                     padx=(0 if i == 0 else 10, 0))
            self.lbl(box, title, 9, INK, True
                     ).pack(anchor="w", padx=16, pady=(14, 2))
            self.lbl(box, str(value), 26, INK, True
                     ).pack(anchor="w", padx=16, pady=(0, 14))

        lower = tk.Frame(page, bg=C["bg"])
        lower.pack(fill="both", expand=True, pady=(16, 0))
        lower.columnconfigure(0, weight=1, uniform="l")
        lower.columnconfigure(1, weight=1, uniform="l")
        lower.rowconfigure(0, weight=1)

        # distribusi kategori
        dist = self.card(lower, C["white"])
        dist.grid(row=0, column=0, sticky="nsew", padx=(0, 8))
        self.lbl(dist, "Distribusi Rekomendasi", 13, INK, True
                 ).pack(anchor="w", padx=18, pady=(14, 8))
        for cat in (CAT_REC, CAT_MID, CAT_LOW):
            n = sum(1 for s in sims if categorize(s["score"]) == cat)
            pct = round(n * 100 / total) if total else 0
            self.hbar(dist, "{} ({})".format(cat, n), pct, CAT_COLOR[cat])

        # rata-rata per organisasi
        org = self.card(lower, C["white"])
        org.grid(row=0, column=1, sticky="nsew", padx=(8, 0))
        self.lbl(org, "Rata-rata Skor per Organisasi", 13, INK, True
                 ).pack(anchor="w", padx=18, pady=(14, 8))
        groups = {}
        for s in sims:
            groups.setdefault(s["organisasi"], []).append(s["score"])
        if not groups:
            self.lbl(org, "Belum ada data simulasi.", 10, C["muted"]
                     ).pack(anchor="w", padx=18, pady=10)
        ranked = sorted(groups.items(),
                        key=lambda kv: -sum(kv[1]) / len(kv[1]))[:6]
        for name, scores in ranked:
            mean = round(sum(scores) / len(scores))
            self.hbar(org, "{} ({} sim.)".format(name, len(scores)), mean,
                      C["lavender"])

    def hbar(self, parent, label, percent, color):
        row = tk.Frame(parent, bg=parent.cget("bg"))
        row.pack(fill="x", padx=18, pady=6)
        top = tk.Frame(row, bg=parent.cget("bg"))
        top.pack(fill="x")
        self.lbl(top, label, 9, INK, True).pack(side="left")
        self.lbl(top, "{}%".format(percent), 9, INK, True).pack(side="right")
        bar = tk.Canvas(row, bg=parent.cget("bg"), height=22,
                        highlightthickness=0)
        bar.pack(fill="x", pady=(3, 0))
        bar.bind("<Configure>",
                 lambda e, b=bar: self.draw_bar(b, percent, color))

    # ==================================================
    # PENGATURAN
    # ==================================================

    def page_settings(self):
        page = self.new_page()
        self.page_header(page, "Preferences", "Pengaturan",
                         "Informasi aplikasi dan koneksi database DECIDE.")
        page.columnconfigure(0, weight=1, uniform="s")
        page.columnconfigure(1, weight=1, uniform="s")

        about = self.card(page, C["white"])
        about.grid(row=1, column=0, sticky="nsew", padx=(0, 8))
        self.logo(about, 46).pack(pady=(24, 6))
        self.lbl(about, "Simulator Keputusan Mahasiswa", 12, C["muted"]
                 ).pack()
        self.lbl(about, "Every choice creates a different path.", 11, INK,
                 True).pack(pady=12)
        self.lbl(about, "Version 1.0  |  Python Desktop Application", 9,
                 C["muted"]).pack(pady=(0, 6))
        self.lbl(about, "Login sebagai: {}".format(self.user.get("email") or "-"),
                 9, C["muted"]).pack(pady=(0, 24))

        dbc = self.card(page, C["yellow"])
        dbc.grid(row=1, column=1, sticky="nsew", padx=(8, 0))
        din = tk.Frame(dbc, bg=C["yellow"])
        din.pack(fill="both", expand=True, padx=22, pady=20)
        self.lbl(din, "KONEKSI DATABASE", 10, INK, True).pack(anchor="w")
        self.lbl(din, "Mode: " + self.db.mode, 16, INK, True
                 ).pack(anchor="w", pady=(4, 10))
        for k in ("host", "user", "database"):
            self.lbl(din, "{:<10}: {}".format(k, DB_CONFIG[k]), 10, INK
                     ).pack(anchor="w", pady=1)
        if self.db_error:
            self.lbl(din, self.db_error, 9, INK, wraplength=380,
                     justify="left").pack(anchor="w", pady=12)
        self.button(din, "TES / SAMBUNG ULANG MYSQL", self.reconnect_db,
                    C["white"]).pack(anchor="w", pady=(10, 0))

    def reconnect_db(self):
        new_db, error = connect_database()
        if error:
            messagebox.showwarning("Koneksi", error)
            return
        self.db, self.db_error = new_db, None
        messagebox.showinfo("Koneksi", "Terhubung ke MySQL.")
        self.navigate("settings")


# ==================================================
# JALANKAN APLIKASI
# ==================================================

if __name__ == "__main__":
    root = tk.Tk()
    app = DecideApp(root)
    root.mainloop()