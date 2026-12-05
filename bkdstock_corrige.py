"""
=============================================================
  BKDSTOCK - Application de Gestion Commerciale
  Interface en français | Tkinter + SQLite
  Devise: Dinar Algérien (DA)
=============================================================
  Installation requise:
    pip install pillow
  Optionnel (impression barcode):
    pip install python-barcode
=============================================================
"""

import tkinter as tk
from tkinter import ttk, messagebox, filedialog
import sqlite3
import os
import random
import hashlib
from datetime import datetime, date
import json
import tempfile
import subprocess
import sys
from desktop_update import check_for_updates, configure_pilot_code

DB_FILE = "bkdstock.db"
DEVISE = "DA"
APP_NAME = "BKDSTOCK"
APP_VERSION = "1.0.0"

ALL_PAGES = [
    ("dashboard",      "🏠 Tableau de Bord"),
    ("produits",       "📦 Produits"),
    ("categories",     "🏷️ Catégories"),
    ("marques",        "⭐ Marques"),
    ("fournisseurs",   "🏭 Fournisseurs"),
    ("achats",         "🛍️ Achats"),
    ("clients",        "👥 Clients"),
    ("nouvelle_vente", "🛒 Nouvelle Vente"),
    ("historique",     "📋 Historique Ventes"),
    ("stock",          "📊 Stock"),
    ("caisse",         "💰 Caisse"),
    ("employes",       "👨‍💼 Employés"),
    ("rapports",       "📈 Rapports"),
]

DEFAULT_PERMISSIONS = {
    "Admin":      [p[0] for p in ALL_PAGES],
    "Vendeur":    ["dashboard","produits","clients","nouvelle_vente","historique","stock"],
    "Caissier":   ["dashboard","nouvelle_vente","historique","caisse"],
    "Magasinier": ["dashboard","produits","stock","achats"],
}

# ─────────────────────────────────────────────────────────────────────────────
#  BASE DE DONNÉES
# ─────────────────────────────────────────────────────────────────────────────

def init_db():
    conn = sqlite3.connect(DB_FILE)
    c = conn.cursor()

    c.execute("""
        CREATE TABLE IF NOT EXISTS categories (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            nom TEXT NOT NULL UNIQUE
        )
    """)
    c.execute("""
        CREATE TABLE IF NOT EXISTS marques (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            nom TEXT NOT NULL UNIQUE
        )
    """)
    c.execute("""
        CREATE TABLE IF NOT EXISTS produits (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            reference TEXT NOT NULL UNIQUE,
            code_barre TEXT UNIQUE,
            nom TEXT NOT NULL,
            description TEXT,
            categorie_id INTEGER,
            marque_id INTEGER,
            prix_achat REAL DEFAULT 0,
            prix_vente REAL DEFAULT 0,
            quantite INTEGER DEFAULT 0,
            seuil_alerte INTEGER DEFAULT 5,
            date_creation TEXT DEFAULT CURRENT_DATE,
            FOREIGN KEY (categorie_id) REFERENCES categories(id),
            FOREIGN KEY (marque_id) REFERENCES marques(id)
        )
    """)
    c.execute("""
        CREATE TABLE IF NOT EXISTS clients (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            nom TEXT NOT NULL,
            prenom TEXT,
            telephone TEXT,
            email TEXT,
            adresse TEXT,
            solde REAL DEFAULT 0,
            date_inscription TEXT DEFAULT CURRENT_DATE
        )
    """)
    c.execute("""
        CREATE TABLE IF NOT EXISTS client_versements (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            client_id INTEGER NOT NULL,
            type TEXT NOT NULL,
            montant REAL NOT NULL,
            date_versement TEXT DEFAULT CURRENT_TIMESTAMP,
            motif TEXT,
            FOREIGN KEY (client_id) REFERENCES clients(id)
        )
    """)
    c.execute("""
        CREATE TABLE IF NOT EXISTS fournisseurs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            nom TEXT NOT NULL,
            telephone TEXT,
            email TEXT,
            adresse TEXT,
            contact TEXT,
            solde REAL DEFAULT 0,
            date_creation TEXT DEFAULT CURRENT_DATE
        )
    """)
    c.execute("""
        CREATE TABLE IF NOT EXISTS fournisseur_paiements (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            fournisseur_id INTEGER NOT NULL,
            type TEXT NOT NULL,
            montant REAL NOT NULL,
            date_paiement TEXT DEFAULT CURRENT_TIMESTAMP,
            motif TEXT,
            FOREIGN KEY (fournisseur_id) REFERENCES fournisseurs(id)
        )
    """)
    c.execute("""
        CREATE TABLE IF NOT EXISTS achats (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            numero TEXT NOT NULL UNIQUE,
            fournisseur_id INTEGER,
            date_achat TEXT DEFAULT CURRENT_TIMESTAMP,
            total REAL DEFAULT 0,
            statut TEXT DEFAULT 'Payé',
            notes TEXT,
            FOREIGN KEY (fournisseur_id) REFERENCES fournisseurs(id)
        )
    """)
    c.execute("""
        CREATE TABLE IF NOT EXISTS achat_details (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            achat_id INTEGER,
            produit_id INTEGER,
            quantite INTEGER,
            prix_unitaire REAL,
            sous_total REAL,
            FOREIGN KEY (achat_id) REFERENCES achats(id),
            FOREIGN KEY (produit_id) REFERENCES produits(id)
        )
    """)
    c.execute("""
        CREATE TABLE IF NOT EXISTS ventes (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            numero TEXT NOT NULL UNIQUE,
            client_id INTEGER,
            employe_id INTEGER,
            date_vente TEXT DEFAULT CURRENT_TIMESTAMP,
            total REAL DEFAULT 0,
            remise REAL DEFAULT 0,
            statut TEXT DEFAULT 'Payée',
            notes TEXT,
            FOREIGN KEY (client_id) REFERENCES clients(id)
        )
    """)
    c.execute("""
        CREATE TABLE IF NOT EXISTS vente_details (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            vente_id INTEGER,
            produit_id INTEGER,
            quantite INTEGER,
            prix_unitaire REAL,
            sous_total REAL,
            FOREIGN KEY (vente_id) REFERENCES ventes(id),
            FOREIGN KEY (produit_id) REFERENCES produits(id)
        )
    """)
    c.execute("""
        CREATE TABLE IF NOT EXISTS mouvements_stock (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            produit_id INTEGER,
            type TEXT,
            quantite INTEGER,
            motif TEXT,
            date_mouvement TEXT DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (produit_id) REFERENCES produits(id)
        )
    """)
    c.execute("""
        CREATE TABLE IF NOT EXISTS caisse (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            type TEXT NOT NULL,
            montant REAL NOT NULL,
            motif TEXT,
            reference TEXT,
            date_operation TEXT DEFAULT CURRENT_TIMESTAMP
        )
    """)
    c.execute("""
        CREATE TABLE IF NOT EXISTS employes (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            nom TEXT NOT NULL,
            prenom TEXT,
            telephone TEXT,
            username TEXT NOT NULL UNIQUE,
            password_hash TEXT NOT NULL,
            role TEXT DEFAULT 'Vendeur',
            actif INTEGER DEFAULT 1,
            date_creation TEXT DEFAULT CURRENT_DATE
        )
    """)
    # ── NOUVELLE TABLE: permissions par rôle ──
    c.execute("""
        CREATE TABLE IF NOT EXISTS permissions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            role TEXT NOT NULL,
            page TEXT NOT NULL,
            UNIQUE(role, page)
        )
    """)

    # Données de démonstration
    c.execute("SELECT COUNT(*) FROM categories")
    if c.fetchone()[0] == 0:
        cats = [("Électronique",), ("Vêtements",), ("Alimentation",), ("Papeterie",), ("Autres",)]
        c.executemany("INSERT INTO categories (nom) VALUES (?)", cats)

        c.executemany("INSERT INTO marques (nom) VALUES (?)", [
            ("Samsung",), ("Apple",), ("Adidas",), ("Nike",), ("Générique",)
        ])

        prods = [
            ("REF001", gen_barcode(), "Ordinateur Portable", "PC portable 15 pouces", 1, 1, 75000.00, 110000.00, 12, 3),
            ("REF002", gen_barcode(), "Souris Wireless",     "Souris sans fil optique", 1, 1, 2500.00, 4500.00, 50, 10),
            ("REF003", gen_barcode(), "Clavier USB",         "Clavier azerty filaire",  1, 5, 2000.00, 3500.00, 35, 8),
            ("REF004", gen_barcode(), "T-Shirt Blanc L",     "T-shirt coton 100%",      2, 3, 1500.00, 3000.00, 100, 20),
            ("REF005", gen_barcode(), "Jean Bleu M",         "Jean classique",          2, 4, 3000.00, 6500.00, 45, 10),
            ("REF006", gen_barcode(), "Café 1kg",            "Café arabica premium",    3, 5, 900.00,  1500.00, 80, 15),
            ("REF007", gen_barcode(), "Stylo Bille Noir",    "Lot de 10 stylos",        4, 5, 200.00,   500.00, 200, 30),
            ("REF008", gen_barcode(), "Cahier A4",           "Cahier 200 pages",        4, 5, 150.00,   350.00, 150, 25),
        ]
        c.executemany(
            "INSERT INTO produits (reference,code_barre,nom,description,categorie_id,marque_id,prix_achat,prix_vente,quantite,seuil_alerte) VALUES (?,?,?,?,?,?,?,?,?,?)",
            prods
        )

        clients_data = [
            ("Benali",  "Karim",  "0555010203", "karim@mail.dz",   "10 Rue de la Paix, Alger",   0),
            ("Mansouri","Farida", "0661040506", "farida@mail.dz",  "25 Bd Krim Belkacem, Oran",  0),
            ("Boudali", "Ahmed",  "0770070809", "ahmed@mail.dz",   "5 Rue des Frères, Constantine", 0),
        ]
        c.executemany("INSERT INTO clients (nom,prenom,telephone,email,adresse,solde) VALUES (?,?,?,?,?,?)", clients_data)

        fournisseurs_data = [
            ("Dist. El Djazair", "0550112233", "info@djazair.dz", "Zone Industrielle, Alger", "M. Samir", 0),
            ("Import Export DZ", "0661223344", "contact@iedz.dz", "Port d'Oran", "Mme. Leila", 0),
        ]
        c.executemany("INSERT INTO fournisseurs (nom,telephone,email,adresse,contact,solde) VALUES (?,?,?,?,?,?)", fournisseurs_data)

        admin_hash = hash_password("admin123")
        c.execute("INSERT INTO employes (nom,prenom,username,password_hash,role) VALUES (?,?,?,?,?)",
                  ("Administrateur", "", "admin", admin_hash, "Admin"))

    # Initialiser les permissions par défaut si vide
    c.execute("SELECT COUNT(*) FROM permissions")
    if c.fetchone()[0] == 0:
        for role, pages in DEFAULT_PERMISSIONS.items():
            for page in pages:
                c.execute("INSERT OR IGNORE INTO permissions (role, page) VALUES (?,?)", (role, page))

    conn.commit()
    conn.close()

def gen_barcode():
    return str(random.randint(1000000000000, 9999999999999))

def hash_password(pwd):
    return hashlib.sha256(pwd.encode()).hexdigest()

def get_conn():
    conn = sqlite3.connect(DB_FILE)
    conn.execute("PRAGMA foreign_keys = ON")
    return conn

def get_allowed_pages(role):
    conn = get_conn()
    rows = conn.execute("SELECT page FROM permissions WHERE role=?", (role,)).fetchall()
    conn.close()
    return [r[0] for r in rows]

# ─────────────────────────────────────────────────────────────────────────────
#  COULEURS ET STYLES
# ─────────────────────────────────────────────────────────────────────────────

COLORS = {
    "primary":    "#1B2A3B",
    "secondary":  "#2563EB",
    "accent":     "#EF4444",
    "success":    "#16A34A",
    "warning":    "#D97706",
    "light":      "#F1F5F9",
    "white":      "#FFFFFF",
    "dark":       "#0F172A",
    "sidebar":    "#1E293B",
    "hover":      "#1D4ED8",
    "card1":      "#2563EB",
    "card2":      "#16A34A",
    "card3":      "#EF4444",
    "card4":      "#7C3AED",
    "card5":      "#0891B2",
    "card6":      "#B45309",
    "text_light": "#94A3B8",
}

# ─────────────────────────────────────────────────────────────────────────────
#  ÉCRAN DE CONNEXION
# ─────────────────────────────────────────────────────────────────────────────

class LoginWindow(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title(f"🔐 {APP_NAME} — v{APP_VERSION} — Connexion")
        self.geometry("420x540")
        self.resizable(False, False)
        self.configure(bg=COLORS["dark"])
        self.logged_user = None
        init_db()
        self._build()
        self.protocol("WM_DELETE_WINDOW", self.destroy)

    def _build(self):
        top = tk.Frame(self, bg=COLORS["dark"])
        top.pack(fill="x", pady=(50, 20))
        tk.Label(top, text="📦", font=("Segoe UI", 48), bg=COLORS["dark"], fg="white").pack()
        tk.Label(top, text=APP_NAME, font=("Segoe UI", 28, "bold"), bg=COLORS["dark"], fg="white").pack()
        tk.Label(top, text="Gestion Commerciale", font=("Segoe UI", 12), bg=COLORS["dark"], fg=COLORS["text_light"]).pack()

        form = tk.Frame(self, bg=COLORS["primary"], padx=32, pady=28)
        form.pack(fill="x", padx=40)

        tk.Label(form, text="Nom d'utilisateur", font=("Segoe UI", 10, "bold"),
                 bg=COLORS["primary"], fg="white").pack(anchor="w")
        self.user_var = tk.StringVar()
        ttk.Entry(form, textvariable=self.user_var, font=("Segoe UI", 11), width=26).pack(fill="x", pady=(4, 12))

        tk.Label(form, text="Mot de passe", font=("Segoe UI", 10, "bold"),
                 bg=COLORS["primary"], fg="white").pack(anchor="w")
        self.pwd_var = tk.StringVar()
        ttk.Entry(form, textvariable=self.pwd_var, show="●", font=("Segoe UI", 11), width=26).pack(fill="x", pady=(4, 16))

        tk.Button(form, text="Se connecter", font=("Segoe UI", 11, "bold"),
                  bg=COLORS["secondary"], fg="white", relief="flat", pady=10, cursor="hand2",
                  command=self._login).pack(fill="x")

        update_actions = tk.Frame(self, bg=COLORS["dark"])
        update_actions.pack(fill="x", padx=40, pady=(8, 0))
        tk.Button(
            update_actions,
            text="Rechercher les mises à jour",
            command=lambda: check_for_updates(self, APP_VERSION, manual=True),
            bg=COLORS["dark"],
            fg=COLORS["text_light"],
            relief="flat",
            cursor="hand2",
        ).pack(side="left", expand=True)
        tk.Button(
            update_actions,
            text="Code d'accès testeur",
            command=lambda: configure_pilot_code(self),
            bg=COLORS["dark"],
            fg=COLORS["text_light"],
            relief="flat",
            cursor="hand2",
        ).pack(side="left", expand=True)

        tk.Label(self, text="admin / admin123  (par défaut)", font=("Segoe UI", 9),
                 bg=COLORS["dark"], fg=COLORS["text_light"]).pack(pady=12)

        self.bind("<Return>", lambda e: self._login())

    def _login(self):
        username = self.user_var.get().strip()
        pwd = self.pwd_var.get().strip()
        if not username or not pwd:
            messagebox.showwarning("Connexion", "Entrez votre identifiant et mot de passe.", parent=self)
            return
        conn = get_conn()
        row = conn.execute(
            "SELECT id, nom, prenom, role FROM employes WHERE username=? AND password_hash=? AND actif=1",
            (username, hash_password(pwd))
        ).fetchone()
        conn.close()
        if not row:
            messagebox.showerror("Erreur", "Identifiant ou mot de passe incorrect.", parent=self)
            return
        self.logged_user = {"id": row[0], "nom": row[1], "prenom": row[2], "role": row[3], "username": username}
        self.destroy()

# ─────────────────────────────────────────────────────────────────────────────
#  APPLICATION PRINCIPALE
# ─────────────────────────────────────────────────────────────────────────────

class App(tk.Tk):
    def __init__(self, user):
        super().__init__()
        self.current_user = user
        self.title(f"📦 {APP_NAME} — v{APP_VERSION} — {user['nom']} ({user['role']})")
        self.geometry("1366x780")
        self.minsize(1100, 680)
        self.configure(bg=COLORS["primary"])
        self._setup_style()
        self._build_ui()
        self._show_page("dashboard")
        self.after(1600, lambda: check_for_updates(self, APP_VERSION, manual=False))

    def _setup_style(self):
        style = ttk.Style(self)
        style.theme_use("clam")
        style.configure("TFrame", background=COLORS["light"])
        style.configure("TLabel", background=COLORS["light"], foreground=COLORS["primary"], font=("Segoe UI", 10))
        style.configure("TButton", font=("Segoe UI", 10, "bold"), padding=(14, 8), relief="flat", borderwidth=0)
        style.configure("Primary.TButton", background=COLORS["secondary"], foreground="white")
        style.map("Primary.TButton", background=[("active", COLORS["hover"])])
        style.configure("Danger.TButton", background=COLORS["accent"], foreground="white")
        style.map("Danger.TButton", background=[("active", "#B91C1C")])
        style.configure("Success.TButton", background=COLORS["success"], foreground="white")
        style.map("Success.TButton", background=[("active", "#15803D")])
        style.configure("Treeview", font=("Segoe UI", 10), rowheight=32,
                        background="white", fieldbackground="white", foreground=COLORS["primary"])
        style.configure("Treeview.Heading", font=("Segoe UI", 10, "bold"),
                        background=COLORS["primary"], foreground="white", relief="flat", padding=8)
        style.map("Treeview", background=[("selected", COLORS["secondary"])], foreground=[("selected", "white")])
        style.configure("TEntry", padding=8, font=("Segoe UI", 10))
        style.configure("TCombobox", padding=8, font=("Segoe UI", 10))

    def _build_ui(self):
        self.grid_rowconfigure(0, weight=1)
        self.grid_columnconfigure(1, weight=1)
        self.sidebar = tk.Frame(self, bg=COLORS["sidebar"], width=230)
        self.sidebar.grid(row=0, column=0, sticky="nsew")
        self.sidebar.grid_propagate(False)
        self._build_sidebar()
        self.content = tk.Frame(self, bg=COLORS["light"])
        self.content.grid(row=0, column=1, sticky="nsew")
        self.content.grid_rowconfigure(0, weight=1)
        self.content.grid_columnconfigure(0, weight=1)
        self.pages = {}
        self.current_page = ""

    def _build_sidebar(self):
        logo_frame = tk.Frame(self.sidebar, bg=COLORS["dark"], height=90)
        logo_frame.pack(fill="x")
        logo_frame.pack_propagate(False)
        tk.Label(logo_frame, text="📦", font=("Segoe UI", 26), bg=COLORS["dark"], fg="white").pack(pady=(10, 0))
        tk.Label(logo_frame, text=APP_NAME, font=("Segoe UI", 14, "bold"), bg=COLORS["dark"], fg="white").pack()
        tk.Label(logo_frame, text=self.current_user['role'], font=("Segoe UI", 8),
                 bg=COLORS["dark"], fg=COLORS["text_light"]).pack()

        tk.Frame(self.sidebar, bg="#334155", height=1).pack(fill="x", pady=(0, 6))

        all_menus = [
            ("🏠", "Tableau de Bord",   "dashboard"),
            ("📦", "Produits",          "produits"),
            ("🏷️", "Catégories",       "categories"),
            ("⭐", "Marques",           "marques"),
            ("🏭", "Fournisseurs",      "fournisseurs"),
            ("🛍️", "Achats",           "achats"),
            ("👥", "Clients",           "clients"),
            ("🛒", "Nouvelle Vente",    "nouvelle_vente"),
            ("📋", "Historique Ventes", "historique"),
            ("📊", "Stock",             "stock"),
            ("💰", "Caisse",            "caisse"),
            ("👨‍💼", "Employés",        "employes"),
            ("📈", "Rapports",          "rapports"),
        ]

        allowed = get_allowed_pages(self.current_user['role'])
        self.nav_buttons = {}
        for icon, label, page_id in all_menus:
            if page_id in allowed:
                btn = self._make_nav_btn(icon, label, page_id)
                self.nav_buttons[page_id] = btn

        tk.Frame(self.sidebar, bg=COLORS["sidebar"]).pack(fill="both", expand=True)
        bottom = tk.Frame(self.sidebar, bg=COLORS["dark"])
        bottom.pack(fill="x", side="bottom")
        tk.Label(bottom, text=f"👤 {self.current_user['nom']}", font=("Segoe UI", 9, "bold"),
                 bg=COLORS["dark"], fg="white").pack(pady=(6, 0))
        tk.Button(
            bottom,
            text="Rechercher les mises à jour",
            font=("Segoe UI", 8),
            bg=COLORS["dark"],
            fg=COLORS["text_light"],
            relief="flat",
            cursor="hand2",
            command=lambda: check_for_updates(self, APP_VERSION, manual=True),
        ).pack(fill="x", padx=8, pady=(3, 0))
        tk.Button(
            bottom,
            text="Code d'accès testeur",
            font=("Segoe UI", 8),
            bg=COLORS["dark"],
            fg=COLORS["text_light"],
            relief="flat",
            cursor="hand2",
            command=lambda: configure_pilot_code(self),
        ).pack(fill="x", padx=8, pady=(0, 3))
        tk.Button(bottom, text="🚪 Déconnexion", font=("Segoe UI", 9),
                  bg=COLORS["accent"], fg="white", relief="flat", cursor="hand2",
                  command=self._logout).pack(fill="x", padx=8, pady=6)

    def _make_nav_btn(self, icon, label, page_id):
        frame = tk.Frame(self.sidebar, bg=COLORS["sidebar"], cursor="hand2")
        frame.pack(fill="x", padx=6, pady=1)
        icon_l = tk.Label(frame, text=icon, font=("Segoe UI", 13), bg=COLORS["sidebar"], fg="white", width=3)
        icon_l.pack(side="left", padx=(8, 4), pady=8)
        text_l = tk.Label(frame, text=label, font=("Segoe UI", 10), bg=COLORS["sidebar"], fg=COLORS["text_light"], anchor="w")
        text_l.pack(side="left", fill="x", expand=True)

        def _click(e=None): self._show_page(page_id)
        def _enter(e):
            if self.current_page != page_id:
                for w in (frame, icon_l, text_l): w.config(bg=COLORS["hover"])
        def _leave(e):
            if self.current_page != page_id:
                frame.config(bg=COLORS["sidebar"]); icon_l.config(bg=COLORS["sidebar"]); text_l.config(bg=COLORS["sidebar"])

        for w in (frame, icon_l, text_l):
            w.bind("<Button-1>", _click)
            w.bind("<Enter>", _enter)
            w.bind("<Leave>", _leave)

        frame._icon_l = icon_l
        frame._text_l = text_l
        return frame

    def _set_active_nav(self, page_id):
        for pid, frame in self.nav_buttons.items():
            if pid == page_id:
                frame.config(bg=COLORS["secondary"])
                frame._icon_l.config(bg=COLORS["secondary"], fg="white")
                frame._text_l.config(bg=COLORS["secondary"], fg="white")
            else:
                frame.config(bg=COLORS["sidebar"])
                frame._icon_l.config(bg=COLORS["sidebar"], fg="white")
                frame._text_l.config(bg=COLORS["sidebar"], fg=COLORS["text_light"])

    def _show_page(self, page_id):
        allowed = get_allowed_pages(self.current_user['role'])
        if page_id not in allowed:
            messagebox.showwarning("Accès refusé", "Vous n'avez pas accès à cette page.")
            return
        self.current_page = page_id
        self._set_active_nav(page_id)
        for w in self.content.winfo_children():
            w.destroy()
        builders = {
            "dashboard":     DashboardPage,
            "produits":      ProduitsPage,
            "categories":    CategoriesPage,
            "marques":       MarquesPage,
            "fournisseurs":  FournisseursPage,
            "achats":        AchatsPage,
            "clients":       ClientsPage,
            "nouvelle_vente":NouvelleVentePage,
            "historique":    HistoriquePage,
            "stock":         StockPage,
            "caisse":        CaissePage,
            "employes":      EmployesPage,
            "rapports":      RapportsPage,
        }
        cls = builders.get(page_id)
        if cls:
            page = cls(self.content, self)
            page.pack(fill="both", expand=True)

    def _logout(self):
        self.destroy()

# ─────────────────────────────────────────────────────────────────────────────
#  COMPOSANTS RÉUTILISABLES
# ─────────────────────────────────────────────────────────────────────────────

def page_header(parent, titre, sous_titre=""):
    hdr = tk.Frame(parent, bg="white", height=80)
    hdr.pack(fill="x")
    hdr.pack_propagate(False)
    inner = tk.Frame(hdr, bg="white")
    inner.pack(fill="both", expand=True, padx=24, pady=12)
    tk.Label(inner, text=titre, font=("Segoe UI", 18, "bold"), bg="white", fg=COLORS["primary"]).pack(anchor="w")
    if sous_titre:
        tk.Label(inner, text=sous_titre, font=("Segoe UI", 10), bg="white", fg="#64748B").pack(anchor="w")
    tk.Frame(parent, bg=COLORS["secondary"], height=3).pack(fill="x")

def stat_card(parent, titre, valeur, couleur, icone, small=False):
    card = tk.Frame(parent, bg=couleur, relief="flat", bd=0)
    card.pack(side="left", fill="both", expand=True, padx=5, pady=5)
    top = tk.Frame(card, bg=couleur)
    top.pack(fill="x", padx=14, pady=(12, 2))
    tk.Label(top, text=icone, font=("Segoe UI", 22 if not small else 18), bg=couleur, fg="white").pack(side="left")
    mid = tk.Frame(card, bg=couleur)
    mid.pack(fill="x", padx=14)
    tk.Label(mid, text=str(valeur), font=("Segoe UI", 20 if not small else 15, "bold"), bg=couleur, fg="white").pack(anchor="w")
    tk.Label(mid, text=titre, font=("Segoe UI", 9), bg=couleur, fg="#DDEEFF").pack(anchor="w")
    tk.Frame(card, height=10, bg=couleur).pack()
    return card

def make_tree(parent, cols, widths, show_scroll=True):
    frame = tk.Frame(parent, bg="white")
    tree = ttk.Treeview(frame, columns=cols, show="headings", selectmode="browse")
    for col, w in zip(cols, widths):
        tree.heading(col, text=col)
        tree.column(col, width=w, minwidth=50, anchor="center")
    tree.tag_configure("odd", background="#F8FAFC")
    tree.tag_configure("even", background="white")
    tree.tag_configure("alerte", background="#FEE2E2")
    tree.tag_configure("success", background="#DCFCE7")
    vsb = ttk.Scrollbar(frame, orient="vertical", command=tree.yview)
    tree.configure(yscrollcommand=vsb.set)
    tree.pack(side="left", fill="both", expand=True)
    if show_scroll:
        vsb.pack(side="right", fill="y")
    return frame, tree

def label_entry(parent, label_text, row, col=0, bg="white", width=20):
    tk.Label(parent, text=label_text, font=("Segoe UI", 10, "bold"),
             bg=bg, fg=COLORS["primary"]).grid(row=row, column=col, sticky="w", pady=4, padx=4)
    var = tk.StringVar()
    e = ttk.Entry(parent, textvariable=var, width=width, font=("Segoe UI", 10))
    e.grid(row=row, column=col+1, sticky="ew", pady=4, padx=4)
    return var, e

# ─────────────────────────────────────────────────────────────────────────────
#  PAGE TABLEAU DE BORD
# ─────────────────────────────────────────────────────────────────────────────

class DashboardPage(tk.Frame):
    def __init__(self, parent, app):
        super().__init__(parent, bg=COLORS["light"])
        self.app = app
        page_header(self, f"🏠 Tableau de Bord — {APP_NAME}",
                    f"Bienvenue {app.current_user['nom']} • {datetime.now().strftime('%A %d %B %Y').capitalize()}")
        self._build()

    def _build(self):
        conn = get_conn()
        c = conn.cursor()

        c.execute("SELECT COUNT(*) FROM produits")
        nb_produits = c.fetchone()[0]
        c.execute("SELECT COUNT(*) FROM clients")
        nb_clients = c.fetchone()[0]
        c.execute("SELECT COUNT(*),COALESCE(SUM(total),0) FROM ventes WHERE date(date_vente)=date('now')")
        ventes_jour, ca_jour = c.fetchone()
        c.execute("SELECT COUNT(*) FROM produits WHERE quantite<=seuil_alerte")
        nb_alertes = c.fetchone()[0]
        c.execute("SELECT COALESCE(SUM(total),0) FROM ventes WHERE strftime('%Y-%m',date_vente)=strftime('%Y-%m','now') AND statut='Payée'")
        ca_mois = c.fetchone()[0]
        c.execute("SELECT COALESCE(SUM(total),0) FROM ventes WHERE strftime('%Y',date_vente)=strftime('%Y','now') AND statut='Payée'")
        ca_annee = c.fetchone()[0]
        c.execute("SELECT COALESCE(SUM(quantite*prix_achat),0) FROM produits")
        val_stock = c.fetchone()[0]
        c.execute("SELECT COALESCE(SUM(CASE WHEN type='Entrée' THEN montant ELSE -montant END),0) FROM caisse")
        solde_caisse = c.fetchone()[0]
        c.execute("""
            SELECT COALESCE(SUM((vd.prix_unitaire - p.prix_achat)*vd.quantite),0)
            FROM vente_details vd JOIN produits p ON vd.produit_id=p.id
            JOIN ventes v ON vd.vente_id=v.id
            WHERE date(v.date_vente)=date('now') AND v.statut='Payée'
        """)
        benef_brut_jour = c.fetchone()[0]
        c.execute("""
            SELECT COALESCE(SUM((vd.prix_unitaire - p.prix_achat)*vd.quantite),0)
            FROM vente_details vd JOIN produits p ON vd.produit_id=p.id
            JOIN ventes v ON vd.vente_id=v.id
            WHERE strftime('%Y-%m',v.date_vente)=strftime('%Y-%m','now') AND v.statut='Payée'
        """)
        benef_brut_mois = c.fetchone()[0]
        c.execute("""
            SELECT COALESCE(SUM((vd.prix_unitaire - p.prix_achat)*vd.quantite),0)
            FROM vente_details vd JOIN produits p ON vd.produit_id=p.id
            JOIN ventes v ON vd.vente_id=v.id
            WHERE strftime('%Y',v.date_vente)=strftime('%Y','now') AND v.statut='Payée'
        """)
        benef_brut_annee = c.fetchone()[0]
        conn.close()

        scroll_frame = tk.Frame(self, bg=COLORS["light"])
        scroll_frame.pack(fill="both", expand=True)

        row1 = tk.Frame(scroll_frame, bg=COLORS["light"])
        row1.pack(fill="x", padx=16, pady=(10, 0))
        stat_card(row1, "Produits",          nb_produits,              COLORS["card1"], "📦")
        stat_card(row1, "Clients",           nb_clients,               COLORS["card2"], "👥")
        stat_card(row1, "Ventes Aujourd'hui",ventes_jour,              COLORS["card3"], "🛒")
        stat_card(row1, "Alertes Stock",     nb_alertes,               COLORS["card4"], "⚠️")

        row2 = tk.Frame(scroll_frame, bg=COLORS["light"])
        row2.pack(fill="x", padx=16, pady=(0, 0))
        stat_card(row2, f"CA Aujourd'hui ({DEVISE})",  f"{ca_jour:,.0f}",   "#0891B2", "💰")
        stat_card(row2, f"CA Ce Mois ({DEVISE})",      f"{ca_mois:,.0f}",   "#7C3AED", "📅")
        stat_card(row2, f"CA Année ({DEVISE})",         f"{ca_annee:,.0f}", "#B45309", "📆")
        stat_card(row2, f"Caisse ({DEVISE})",           f"{solde_caisse:,.0f}", COLORS["success"], "🏦")

        row3 = tk.Frame(scroll_frame, bg=COLORS["light"])
        row3.pack(fill="x", padx=16, pady=(0, 8))
        stat_card(row3, f"Stock Global {DEVISE}", f"{val_stock:,.0f}", "#374151", "🏪", small=True)
        stat_card(row3, f"Bénéfice Brut Jour {DEVISE}",  f"{benef_brut_jour:,.0f}", "#166534", "📊", small=True)
        stat_card(row3, f"Bénéfice Brut Mois {DEVISE}",  f"{benef_brut_mois:,.0f}", "#1E3A5F", "📈", small=True)
        stat_card(row3, f"Bénéfice Brut Année {DEVISE}", f"{benef_brut_annee:,.0f}", "#4C1D95", "🏆", small=True)

        body = tk.Frame(scroll_frame, bg=COLORS["light"])
        body.pack(fill="both", expand=True, padx=16, pady=4)
        body.grid_columnconfigure(0, weight=3)
        body.grid_columnconfigure(1, weight=2)

        lv = tk.Frame(body, bg="white", relief="flat")
        lv.grid(row=0, column=0, sticky="nsew", padx=(0, 8))
        tk.Label(lv, text="🛒 Dernières Ventes", font=("Segoe UI", 11, "bold"),
                 bg="white", fg=COLORS["primary"]).pack(anchor="w", padx=14, pady=(10, 4))
        tk.Frame(lv, bg=COLORS["secondary"], height=2).pack(fill="x", padx=14)
        cols = ("N°", "Client", "Date", f"Total ({DEVISE})", "Statut")
        tf, tv = make_tree(lv, cols, [100, 140, 130, 100, 80])
        tf.pack(fill="both", expand=True, padx=8, pady=8)
        conn = get_conn()
        c = conn.cursor()
        c.execute("""
            SELECT v.numero, COALESCE(cl.nom||' '||COALESCE(cl.prenom,''),'Comptant'),
                   strftime('%d/%m/%Y %H:%M',v.date_vente), v.total, v.statut
            FROM ventes v LEFT JOIN clients cl ON v.client_id=cl.id
            ORDER BY v.date_vente DESC LIMIT 12
        """)
        for i, row in enumerate(c.fetchall()):
            tag = "even" if i%2==0 else "odd"
            tv.insert("", "end", values=(row[0], row[1].strip(), row[2], f"{row[3]:,.0f}", row[4]), tags=(tag,))

        al = tk.Frame(body, bg="white", relief="flat")
        al.grid(row=0, column=1, sticky="nsew")
        tk.Label(al, text="⚠️ Alertes Stock", font=("Segoe UI", 11, "bold"),
                 bg="white", fg=COLORS["accent"]).pack(anchor="w", padx=14, pady=(10, 4))
        tk.Frame(al, bg=COLORS["accent"], height=2).pack(fill="x", padx=14)
        cols2 = ("Produit", "Qté", "Seuil")
        tf2, tv2 = make_tree(al, cols2, [180, 60, 60])
        tf2.pack(fill="both", expand=True, padx=8, pady=8)
        c.execute("SELECT nom, quantite, seuil_alerte FROM produits WHERE quantite<=seuil_alerte ORDER BY quantite")
        for row in c.fetchall():
            tv2.insert("", "end", values=row, tags=("alerte",))
        conn.close()

# ─────────────────────────────────────────────────────────────────────────────
#  PAGE PRODUITS
# ─────────────────────────────────────────────────────────────────────────────

class ProduitsPage(tk.Frame):
    def __init__(self, parent, app):
        super().__init__(parent, bg=COLORS["light"])
        self.app = app
        page_header(self, "📦 Gestion des Produits", "Ajouter, modifier et consulter vos produits")
        self._build()

    def _build(self):
        bar = tk.Frame(self, bg=COLORS["light"])
        bar.pack(fill="x", padx=18, pady=8)
        tk.Button(bar, text="+ Nouveau Produit", font=("Segoe UI", 10, "bold"),
                  bg=COLORS["success"], fg="white", relief="flat", padx=14, pady=7, cursor="hand2",
                  command=self._new).pack(side="left", padx=(0, 6))
        tk.Button(bar, text="✏️ Modifier", font=("Segoe UI", 10, "bold"),
                  bg=COLORS["secondary"], fg="white", relief="flat", padx=14, pady=7, cursor="hand2",
                  command=self._edit).pack(side="left", padx=(0, 6))
        tk.Button(bar, text="🗑️ Supprimer", font=("Segoe UI", 10, "bold"),
                  bg=COLORS["accent"], fg="white", relief="flat", padx=14, pady=7, cursor="hand2",
                  command=self._delete).pack(side="left", padx=(0, 6))
        # ── NOUVEAU: bouton impression code barre ──
        tk.Button(bar, text="🏷️ Imprimer Barcode", font=("Segoe UI", 10, "bold"),
                  bg=COLORS["warning"], fg="white", relief="flat", padx=14, pady=7, cursor="hand2",
                  command=self._print_barcode).pack(side="left", padx=(0, 6))

        sf = tk.Frame(bar, bg=COLORS["light"])
        sf.pack(side="left", padx=(20, 0))
        tk.Label(sf, text="🔍 Recherche:", font=("Segoe UI", 10), bg=COLORS["light"]).pack(side="left", padx=(0, 4))
        self.search_var = tk.StringVar()
        self.search_var.trace("w", lambda *a: self._refresh())
        ttk.Entry(sf, textvariable=self.search_var, width=20).pack(side="left", padx=(0, 6))
        tk.Label(sf, text="par:", font=("Segoe UI", 9), bg=COLORS["light"]).pack(side="left")
        self.search_type = tk.StringVar(value="Tout")
        ttk.Combobox(sf, textvariable=self.search_type, values=["Tout", "Nom", "Code Barre", "Prix", "Marque", "Catégorie"],
                     state="readonly", width=12).pack(side="left", padx=4)
        self.search_type.trace("w", lambda *a: self._refresh())

        tk.Button(bar, text="🔄", font=("Segoe UI", 12), bg=COLORS["light"], relief="flat",
                  cursor="hand2", command=self._refresh).pack(side="right")

        cols = ("Réf.", "Code Barre", "Nom", "Marque", "Catégorie", f"P.Achat ({DEVISE})", f"P.Vente ({DEVISE})", "Stock", "Seuil", "Statut")
        frame, self.tree = make_tree(self, cols, [70, 120, 160, 90, 90, 100, 100, 60, 55, 80])
        frame.pack(fill="both", expand=True, padx=18, pady=(0, 12))
        self._refresh()

    def _refresh(self):
        for row in self.tree.get_children():
            self.tree.delete(row)
        q = self.search_var.get().strip()
        stype = self.search_type.get()
        conn = get_conn()
        c = conn.cursor()

        if stype == "Tout" or not q:
            c.execute("""
                SELECT p.id, p.reference, COALESCE(p.code_barre,'—'), p.nom,
                       COALESCE(m.nom,'—'), COALESCE(cat.nom,'—'),
                       p.prix_achat, p.prix_vente, p.quantite, p.seuil_alerte
                FROM produits p
                LEFT JOIN categories cat ON p.categorie_id=cat.id
                LEFT JOIN marques m ON p.marque_id=m.id
                WHERE p.nom LIKE ? OR p.reference LIKE ? OR COALESCE(p.code_barre,'') LIKE ?
                   OR COALESCE(m.nom,'') LIKE ? OR COALESCE(cat.nom,'') LIKE ?
                ORDER BY p.nom
            """, (f"%{q}%",)*5)
        elif stype == "Code Barre":
            c.execute("""
                SELECT p.id, p.reference, COALESCE(p.code_barre,'—'), p.nom,
                       COALESCE(m.nom,'—'), COALESCE(cat.nom,'—'),
                       p.prix_achat, p.prix_vente, p.quantite, p.seuil_alerte
                FROM produits p
                LEFT JOIN categories cat ON p.categorie_id=cat.id
                LEFT JOIN marques m ON p.marque_id=m.id
                WHERE COALESCE(p.code_barre,'') LIKE ? ORDER BY p.nom
            """, (f"%{q}%",))
        elif stype == "Marque":
            c.execute("""
                SELECT p.id, p.reference, COALESCE(p.code_barre,'—'), p.nom,
                       COALESCE(m.nom,'—'), COALESCE(cat.nom,'—'),
                       p.prix_achat, p.prix_vente, p.quantite, p.seuil_alerte
                FROM produits p
                LEFT JOIN categories cat ON p.categorie_id=cat.id
                LEFT JOIN marques m ON p.marque_id=m.id
                WHERE COALESCE(m.nom,'') LIKE ? ORDER BY p.nom
            """, (f"%{q}%",))
        elif stype == "Catégorie":
            c.execute("""
                SELECT p.id, p.reference, COALESCE(p.code_barre,'—'), p.nom,
                       COALESCE(m.nom,'—'), COALESCE(cat.nom,'—'),
                       p.prix_achat, p.prix_vente, p.quantite, p.seuil_alerte
                FROM produits p
                LEFT JOIN categories cat ON p.categorie_id=cat.id
                LEFT JOIN marques m ON p.marque_id=m.id
                WHERE COALESCE(cat.nom,'') LIKE ? ORDER BY p.nom
            """, (f"%{q}%",))
        elif stype == "Prix":
            c.execute("""
                SELECT p.id, p.reference, COALESCE(p.code_barre,'—'), p.nom,
                       COALESCE(m.nom,'—'), COALESCE(cat.nom,'—'),
                       p.prix_achat, p.prix_vente, p.quantite, p.seuil_alerte
                FROM produits p
                LEFT JOIN categories cat ON p.categorie_id=cat.id
                LEFT JOIN marques m ON p.marque_id=m.id
                WHERE CAST(p.prix_vente AS TEXT) LIKE ? ORDER BY p.nom
            """, (f"%{q}%",))
        else:
            c.execute("""
                SELECT p.id, p.reference, COALESCE(p.code_barre,'—'), p.nom,
                       COALESCE(m.nom,'—'), COALESCE(cat.nom,'—'),
                       p.prix_achat, p.prix_vente, p.quantite, p.seuil_alerte
                FROM produits p
                LEFT JOIN categories cat ON p.categorie_id=cat.id
                LEFT JOIN marques m ON p.marque_id=m.id
                WHERE p.nom LIKE ? ORDER BY p.nom
            """, (f"%{q}%",))

        for i, row in enumerate(c.fetchall()):
            etat = "🔴 Rupture" if row[8] == 0 else ("🟡 Alerte" if row[8] <= row[9] else "🟢 OK")
            tag = "alerte" if row[8] <= row[9] else ("even" if i%2==0 else "odd")
            self.tree.insert("", "end", iid=row[0],
                             values=(row[1], row[2], row[3], row[4], row[5],
                                     f"{row[6]:,.0f}", f"{row[7]:,.0f}", row[8], row[9], etat),
                             tags=(tag,))
        conn.close()

    def _selected_id(self):
        sel = self.tree.selection()
        if not sel:
            messagebox.showwarning("Sélection", "Sélectionnez un produit.")
            return None
        return int(sel[0])

    def _new(self):
        ProduitDialog(self, None, self._refresh)

    def _edit(self):
        pid = self._selected_id()
        if pid:
            ProduitDialog(self, pid, self._refresh)

    def _delete(self):
        pid = self._selected_id()
        if pid:
            if messagebox.askyesno("Confirmer", "Supprimer ce produit ?", icon="warning"):
                conn = get_conn()
                conn.execute("DELETE FROM produits WHERE id=?", (pid,))
                conn.commit()
                conn.close()
                self._refresh()

    # ── FIX 2: Impression Code Barre ──
    def _print_barcode(self):
        pid = self._selected_id()
        if not pid:
            return
        conn = get_conn()
        row = conn.execute(
            "SELECT nom, code_barre, reference FROM produits WHERE id=?", (pid,)
        ).fetchone()
        conn.close()
        if row:
            BarcodeDialog(self, row[0], row[1], row[2])


class ProduitDialog(tk.Toplevel):
    def __init__(self, parent, prod_id, callback):
        super().__init__(parent)
        self.prod_id = prod_id
        self.callback = callback
        self.title("Nouveau Produit" if not prod_id else "Modifier Produit")
        self.geometry("500x580")
        self.resizable(False, False)
        self.configure(bg="white")
        self.grab_set()
        self._load_refs()
        self._build()
        if prod_id:
            self._load()

    def _load_refs(self):
        conn = get_conn()
        self.cat_ids = {}
        self.marque_ids = {}
        for r in conn.execute("SELECT id, nom FROM categories ORDER BY nom"):
            self.cat_ids[r[1]] = r[0]
        for r in conn.execute("SELECT id, nom FROM marques ORDER BY nom"):
            self.marque_ids[r[1]] = r[0]
        conn.close()

    def _build(self):
        tk.Label(self, text="Informations du Produit", font=("Segoe UI", 13, "bold"),
                 bg="white", fg=COLORS["primary"]).pack(pady=(16, 4))
        tk.Frame(self, bg=COLORS["secondary"], height=2).pack(fill="x", padx=20)

        form = tk.Frame(self, bg="white")
        form.pack(fill="both", expand=True, padx=24, pady=12)
        form.grid_columnconfigure(1, weight=1)

        self.ref_var, _ = label_entry(form, "Référence *", 0, 0, "white", 22)

        tk.Label(form, text="Code Barre", font=("Segoe UI", 10, "bold"),
                 bg="white", fg=COLORS["primary"]).grid(row=1, column=0, sticky="w", pady=4, padx=4)
        cb_frame = tk.Frame(form, bg="white")
        cb_frame.grid(row=1, column=1, sticky="ew", pady=4, padx=4)
        self.cb_var = tk.StringVar()
        ttk.Entry(cb_frame, textvariable=self.cb_var, width=18).pack(side="left", fill="x", expand=True)
        tk.Button(cb_frame, text="⚙️ Générer", font=("Segoe UI", 8, "bold"),
                  bg=COLORS["warning"], fg="white", relief="flat", padx=6, cursor="hand2",
                  command=lambda: self.cb_var.set(gen_barcode())).pack(side="left", padx=(4, 0))

        self.nom_var, _ = label_entry(form, "Nom *", 2, 0, "white", 22)

        tk.Label(form, text="Catégorie", font=("Segoe UI", 10, "bold"),
                 bg="white", fg=COLORS["primary"]).grid(row=3, column=0, sticky="w", pady=4, padx=4)
        self.cat_var = tk.StringVar()
        self.cat_cb = ttk.Combobox(form, textvariable=self.cat_var, values=list(self.cat_ids.keys()), state="readonly", width=20)
        self.cat_cb.grid(row=3, column=1, sticky="ew", pady=4, padx=4)

        tk.Label(form, text="Marque", font=("Segoe UI", 10, "bold"),
                 bg="white", fg=COLORS["primary"]).grid(row=4, column=0, sticky="w", pady=4, padx=4)
        self.marque_var = tk.StringVar()
        self.marque_cb = ttk.Combobox(form, textvariable=self.marque_var, values=list(self.marque_ids.keys()), state="readonly", width=20)
        self.marque_cb.grid(row=4, column=1, sticky="ew", pady=4, padx=4)

        self.pa_var, _  = label_entry(form, f"Prix Achat ({DEVISE})", 5, 0, "white", 22)
        self.pv_var, _  = label_entry(form, f"Prix Vente ({DEVISE})", 6, 0, "white", 22)
        self.qty_var, _ = label_entry(form, "Quantité en stock",  7, 0, "white", 22)
        self.seuil_var, _ = label_entry(form, "Seuil d'alerte",  8, 0, "white", 22)

        tk.Label(form, text="Description", font=("Segoe UI", 10, "bold"),
                 bg="white", fg=COLORS["primary"]).grid(row=9, column=0, sticky="nw", pady=4, padx=4)
        self.desc_txt = tk.Text(form, width=26, height=3, font=("Segoe UI", 10), relief="solid", bd=1)
        self.desc_txt.grid(row=9, column=1, sticky="ew", pady=4, padx=4)

        btn_frame = tk.Frame(self, bg="white")
        btn_frame.pack(fill="x", padx=24, pady=10)
        tk.Button(btn_frame, text="💾 Enregistrer", font=("Segoe UI", 10, "bold"),
                  bg=COLORS["success"], fg="white", relief="flat", padx=16, pady=8, cursor="hand2",
                  command=self._save).pack(side="left", padx=(0, 8))
        tk.Button(btn_frame, text="Annuler", font=("Segoe UI", 10),
                  bg="#94A3B8", fg="white", relief="flat", padx=16, pady=8, cursor="hand2",
                  command=self.destroy).pack(side="left")

    def _load(self):
        conn = get_conn()
        row = conn.execute("""
            SELECT p.reference, p.code_barre, p.nom, cat.nom, m.nom,
                   p.prix_achat, p.prix_vente, p.quantite, p.seuil_alerte, p.description
            FROM produits p
            LEFT JOIN categories cat ON p.categorie_id=cat.id
            LEFT JOIN marques m ON p.marque_id=m.id
            WHERE p.id=?
        """, (self.prod_id,)).fetchone()
        conn.close()
        if row:
            self.ref_var.set(row[0])
            self.cb_var.set(row[1] or "")
            self.nom_var.set(row[2])
            self.cat_var.set(row[3] or "")
            self.marque_var.set(row[4] or "")
            self.pa_var.set(str(row[5]))
            self.pv_var.set(str(row[6]))
            self.qty_var.set(str(row[7]))
            self.seuil_var.set(str(row[8]))
            self.desc_txt.insert("1.0", row[9] or "")

    def _save(self):
        ref = self.ref_var.get().strip()
        nom = self.nom_var.get().strip()
        if not ref or not nom:
            messagebox.showwarning("Champs requis", "Référence et Nom sont obligatoires.", parent=self)
            return
        try:
            pa = float(self.pa_var.get() or 0)
            pv = float(self.pv_var.get() or 0)
            qty = int(self.qty_var.get() or 0)
            seuil = int(self.seuil_var.get() or 5)
        except ValueError:
            messagebox.showerror("Erreur", "Valeurs numériques invalides.", parent=self)
            return
        cb = self.cb_var.get().strip()
        if not cb:
            cb = gen_barcode()
        cat_id = self.cat_ids.get(self.cat_var.get())
        marque_id = self.marque_ids.get(self.marque_var.get())
        desc = self.desc_txt.get("1.0", "end-1c").strip()
        conn = get_conn()
        try:
            if self.prod_id:
                conn.execute("""
                    UPDATE produits SET reference=?,code_barre=?,nom=?,categorie_id=?,marque_id=?,
                    prix_achat=?,prix_vente=?,quantite=?,seuil_alerte=?,description=? WHERE id=?
                """, (ref, cb, nom, cat_id, marque_id, pa, pv, qty, seuil, desc, self.prod_id))
            else:
                conn.execute("""
                    INSERT INTO produits (reference,code_barre,nom,categorie_id,marque_id,prix_achat,prix_vente,quantite,seuil_alerte,description)
                    VALUES (?,?,?,?,?,?,?,?,?,?)
                """, (ref, cb, nom, cat_id, marque_id, pa, pv, qty, seuil, desc))
            conn.commit()
            conn.close()
            self.callback()
            self.destroy()
        except sqlite3.IntegrityError as e:
            conn.close()
            messagebox.showerror("Erreur", f"Référence ou code barre déjà existant.\n{e}", parent=self)

# ─────────────────────────────────────────────────────────────────────────────
#  DIALOG IMPRESSION CODE BARRE  (FIX 2)
# ─────────────────────────────────────────────────────────────────────────────

class BarcodeDialog(tk.Toplevel):
    """Affiche et imprime le code barre d'un produit."""
    def __init__(self, parent, nom, code_barre, reference):
        super().__init__(parent)
        self.title(f"Code Barre — {nom}")
        self.geometry("480x320")
        self.resizable(False, False)
        self.configure(bg="white")
        self.grab_set()
        self.nom = nom
        self.code = str(code_barre or reference or "")
        self.reference = reference or ""
        self._build()

    def _build(self):
        tk.Label(self, text=self.nom, font=("Segoe UI", 13, "bold"),
                 bg="white", fg=COLORS["primary"]).pack(pady=(14, 2))
        tk.Label(self, text=f"Réf: {self.reference}", font=("Segoe UI", 9),
                 bg="white", fg="#64748B").pack()

        # Canvas pour dessiner le barcode
        self.canvas = tk.Canvas(self, width=420, height=120, bg="white", highlightthickness=1,
                                highlightbackground="#E2E8F0")
        self.canvas.pack(pady=8, padx=20)

        # Essai avec python-barcode, sinon dessin manuel
        self._img_tk = None
        try:
            import barcode as bc
            from barcode.writer import ImageWriter
            import io
            from PIL import Image, ImageTk

            writer = ImageWriter()
            # On utilise Code128 qui accepte n'importe quelle chaîne
            barcode_class = bc.get_barcode_class('code128')
            barcode_obj = barcode_class(self.code, writer=writer)
            buffer = io.BytesIO()
            barcode_obj.write(buffer, options={"write_text": False, "quiet_zone": 2, "module_height": 15})
            buffer.seek(0)
            img = Image.open(buffer).convert("RGB")
            img = img.resize((420, 110), Image.LANCZOS)
            self._img_tk = ImageTk.PhotoImage(img)
            self.canvas.create_image(210, 55, image=self._img_tk)
        except Exception:
            self._draw_manual_barcode(self.canvas, self.code)

        tk.Label(self, text=self.code, font=("Courier New", 14, "bold"),
                 bg="white", fg=COLORS["primary"]).pack()

        btn_f = tk.Frame(self, bg="white")
        btn_f.pack(fill="x", padx=20, pady=12)
        tk.Button(btn_f, text="🖨️ Imprimer", font=("Segoe UI", 10, "bold"),
                  bg=COLORS["secondary"], fg="white", relief="flat", padx=16, pady=8, cursor="hand2",
                  command=self._print).pack(side="left", padx=(0, 8))
        tk.Button(btn_f, text="💾 Enregistrer PNG", font=("Segoe UI", 10, "bold"),
                  bg=COLORS["success"], fg="white", relief="flat", padx=16, pady=8, cursor="hand2",
                  command=self._save_png).pack(side="left", padx=(0, 8))
        tk.Button(btn_f, text="Fermer", bg="#94A3B8", fg="white", relief="flat",
                  padx=16, pady=8, cursor="hand2", command=self.destroy).pack(side="left")

    def _draw_manual_barcode(self, canvas, code):
        """Dessin simplifié de barres représentant le code."""
        x = 10
        y1, y2 = 10, 90
        # Chaque chiffre → pattern de barres (Code Interleaved simplifié)
        patterns = {
            '0': [3,1,1,1,3], '1': [1,1,3,1,3], '2': [3,1,3,1,1],
            '3': [1,1,1,3,3], '4': [3,1,1,3,1], '5': [1,1,3,3,1],
            '6': [1,3,1,1,3], '7': [1,3,1,3,1], '8': [1,3,3,1,1],
            '9': [3,1,1,1,1],
        }
        # Barre de début
        for w in [1, 1, 1]:
            canvas.create_rectangle(x, y1, x+w*2, y2, fill="black" if (w==1) else "white", outline="")
            x += w*2 + 1
        for ch in str(code):
            bars = patterns.get(ch, [1,1,1,1,1])
            is_black = True
            for b in bars:
                color = "black" if is_black else "white"
                canvas.create_rectangle(x, y1, x+b*2, y2, fill=color, outline="")
                x += b*2 + 1
                is_black = not is_black
            if x > 400:
                break
        # Barre de fin
        canvas.create_rectangle(x, y1, x+2, y2, fill="black", outline="")

    def _print(self):
        """Impression via PostScript."""
        try:
            ps_path = os.path.join(tempfile.gettempdir(), "barcode_bkdstock.ps")
            # On crée une fenêtre de print avec canvas
            pw = tk.Toplevel(self)
            pw.withdraw()
            c = tk.Canvas(pw, width=420, height=180, bg="white")
            c.pack()
            c.create_text(210, 20, text=self.nom, font=("Helvetica", 14, "bold"), fill="black")
            c.create_text(210, 40, text=f"Réf: {self.reference}", font=("Helvetica", 10), fill="gray")
            self._draw_manual_barcode(c, self.code)
            c.create_text(210, 115, text=self.code, font=("Courier", 13, "bold"), fill="black")
            c.postscript(file=ps_path, colormode="mono")
            pw.destroy()
            if sys.platform == "win32":
                os.startfile(ps_path, "print")
            else:
                subprocess.run(["lp", ps_path])
            messagebox.showinfo("Impression", "Envoyé à l'imprimante.", parent=self)
        except Exception as ex:
            messagebox.showerror("Erreur impression", str(ex), parent=self)

    def _save_png(self):
        """Enregistrer le barcode comme PNG."""
        try:
            from PIL import Image, ImageDraw, ImageFont
            path = filedialog.asksaveasfilename(
                defaultextension=".png",
                filetypes=[("PNG", "*.png")],
                initialfile=f"barcode_{self.reference}.png",
                parent=self
            )
            if not path:
                return
            img = Image.new("RGB", (420, 160), "white")
            draw = ImageDraw.Draw(img)
            draw.text((10, 5), self.nom, fill="black")
            draw.text((10, 25), f"Réf: {self.reference}", fill="gray")
            # Barres simplifiées
            x = 10
            patterns = {
                '0': [3,1,1,1,3], '1': [1,1,3,1,3], '2': [3,1,3,1,1],
                '3': [1,1,1,3,3], '4': [3,1,1,3,1], '5': [1,1,3,3,1],
                '6': [1,3,1,1,3], '7': [1,3,1,3,1], '8': [1,3,3,1,1],
                '9': [3,1,1,1,1],
            }
            for ch in str(self.code):
                bars = patterns.get(ch, [1,1,1,1,1])
                is_black = True
                for b in bars:
                    color = "black" if is_black else "white"
                    draw.rectangle([x, 45, x+b*2, 120], fill=color)
                    x += b*2 + 1
                    is_black = not is_black
                if x > 400:
                    break
            draw.text((10, 125), self.code, fill="black")
            img.save(path)
            messagebox.showinfo("Enregistré", f"Image sauvegardée:\n{path}", parent=self)
        except ImportError:
            messagebox.showerror("Erreur", "Pillow (PIL) requis: pip install pillow", parent=self)
        except Exception as ex:
            messagebox.showerror("Erreur", str(ex), parent=self)

# ─────────────────────────────────────────────────────────────────────────────
#  PAGE CATÉGORIES
# ─────────────────────────────────────────────────────────────────────────────

class CategoriesPage(tk.Frame):
    def __init__(self, parent, app):
        super().__init__(parent, bg=COLORS["light"])
        page_header(self, "🏷️ Catégories", "Gérer les familles de produits")
        self._build()

    def _build(self):
        main = tk.Frame(self, bg=COLORS["light"])
        main.pack(fill="both", expand=True, padx=18, pady=10)
        main.grid_columnconfigure(0, weight=1)
        main.grid_columnconfigure(1, weight=2)

        form = tk.Frame(main, bg="white", padx=16, pady=16)
        form.grid(row=0, column=0, sticky="nsew", padx=(0, 8))
        tk.Label(form, text="Ajouter une Catégorie", font=("Segoe UI", 12, "bold"),
                 bg="white", fg=COLORS["primary"]).pack(anchor="w", pady=(0, 8))
        tk.Frame(form, bg=COLORS["secondary"], height=2).pack(fill="x", pady=(0, 12))
        tk.Label(form, text="Nom *", font=("Segoe UI", 10, "bold"), bg="white").pack(anchor="w")
        self.nom_var = tk.StringVar()
        ttk.Entry(form, textvariable=self.nom_var, width=24).pack(fill="x", pady=4)
        tk.Button(form, text="+ Ajouter", font=("Segoe UI", 10, "bold"),
                  bg=COLORS["success"], fg="white", relief="flat", padx=14, pady=8, cursor="hand2",
                  command=self._add).pack(fill="x", pady=(8, 4))
        tk.Button(form, text="🗑️ Supprimer", font=("Segoe UI", 10, "bold"),
                  bg=COLORS["accent"], fg="white", relief="flat", padx=14, pady=8, cursor="hand2",
                  command=self._delete).pack(fill="x")

        lst = tk.Frame(main, bg="white")
        lst.grid(row=0, column=1, sticky="nsew")
        tk.Label(lst, text="Liste des Catégories", font=("Segoe UI", 12, "bold"),
                 bg="white", fg=COLORS["primary"]).pack(anchor="w", padx=12, pady=(12, 4))
        tk.Frame(lst, bg=COLORS["secondary"], height=2).pack(fill="x", padx=12)
        cols = ("ID", "Nom", "Nb Produits")
        frame, self.tree = make_tree(lst, cols, [60, 220, 120])
        frame.pack(fill="both", expand=True, padx=8, pady=8)
        self._refresh()

    def _refresh(self):
        for r in self.tree.get_children(): self.tree.delete(r)
        conn = get_conn()
        for i, row in enumerate(conn.execute("""
            SELECT c.id, c.nom, COUNT(p.id) FROM categories c LEFT JOIN produits p ON p.categorie_id=c.id
            GROUP BY c.id ORDER BY c.nom
        """)):
            self.tree.insert("", "end", iid=row[0], values=row, tags=("even" if i%2==0 else "odd",))
        conn.close()

    def _add(self):
        nom = self.nom_var.get().strip()
        if not nom: return messagebox.showwarning("Requis", "Entrez un nom.")
        conn = get_conn()
        try:
            conn.execute("INSERT INTO categories (nom) VALUES (?)", (nom,))
            conn.commit()
        except sqlite3.IntegrityError:
            messagebox.showerror("Erreur", "Catégorie déjà existante.")
        conn.close()
        self.nom_var.set("")
        self._refresh()

    def _delete(self):
        sel = self.tree.selection()
        if not sel: return messagebox.showwarning("Sélection", "Sélectionnez une catégorie.")
        cid = int(sel[0])
        conn = get_conn()
        count = conn.execute("SELECT COUNT(*) FROM produits WHERE categorie_id=?", (cid,)).fetchone()[0]
        conn.close()
        if count > 0:
            return messagebox.showerror("Impossible", f"Cette catégorie contient {count} produit(s).")
        if messagebox.askyesno("Confirmer", "Supprimer cette catégorie ?"):
            conn = get_conn()
            conn.execute("DELETE FROM categories WHERE id=?", (cid,))
            conn.commit()
            conn.close()
            self._refresh()

# ─────────────────────────────────────────────────────────────────────────────
#  PAGE MARQUES
# ─────────────────────────────────────────────────────────────────────────────

class MarquesPage(tk.Frame):
    def __init__(self, parent, app):
        super().__init__(parent, bg=COLORS["light"])
        page_header(self, "⭐ Marques", "Gérer les marques de produits")
        self._build()

    def _build(self):
        main = tk.Frame(self, bg=COLORS["light"])
        main.pack(fill="both", expand=True, padx=18, pady=10)
        main.grid_columnconfigure(0, weight=1)
        main.grid_columnconfigure(1, weight=2)

        form = tk.Frame(main, bg="white", padx=16, pady=16)
        form.grid(row=0, column=0, sticky="nsew", padx=(0, 8))
        tk.Label(form, text="Ajouter une Marque", font=("Segoe UI", 12, "bold"),
                 bg="white", fg=COLORS["primary"]).pack(anchor="w", pady=(0, 8))
        tk.Frame(form, bg=COLORS["secondary"], height=2).pack(fill="x", pady=(0, 12))
        tk.Label(form, text="Nom *", font=("Segoe UI", 10, "bold"), bg="white").pack(anchor="w")
        self.nom_var = tk.StringVar()
        ttk.Entry(form, textvariable=self.nom_var, width=24).pack(fill="x", pady=4)
        tk.Button(form, text="+ Ajouter", font=("Segoe UI", 10, "bold"),
                  bg=COLORS["success"], fg="white", relief="flat", padx=14, pady=8, cursor="hand2",
                  command=self._add).pack(fill="x", pady=(8, 4))
        tk.Button(form, text="🗑️ Supprimer", font=("Segoe UI", 10, "bold"),
                  bg=COLORS["accent"], fg="white", relief="flat", padx=14, pady=8, cursor="hand2",
                  command=self._delete).pack(fill="x")

        lst = tk.Frame(main, bg="white")
        lst.grid(row=0, column=1, sticky="nsew")
        tk.Label(lst, text="Liste des Marques", font=("Segoe UI", 12, "bold"),
                 bg="white", fg=COLORS["primary"]).pack(anchor="w", padx=12, pady=(12, 4))
        tk.Frame(lst, bg=COLORS["secondary"], height=2).pack(fill="x", padx=12)
        cols = ("ID", "Marque", "Nb Produits")
        frame, self.tree = make_tree(lst, cols, [60, 220, 120])
        frame.pack(fill="both", expand=True, padx=8, pady=8)
        self._refresh()

    def _refresh(self):
        for r in self.tree.get_children(): self.tree.delete(r)
        conn = get_conn()
        for i, row in enumerate(conn.execute("""
            SELECT m.id, m.nom, COUNT(p.id) FROM marques m LEFT JOIN produits p ON p.marque_id=m.id
            GROUP BY m.id ORDER BY m.nom
        """)):
            self.tree.insert("", "end", iid=row[0], values=row, tags=("even" if i%2==0 else "odd",))
        conn.close()

    def _add(self):
        nom = self.nom_var.get().strip()
        if not nom: return messagebox.showwarning("Requis", "Entrez un nom de marque.")
        conn = get_conn()
        try:
            conn.execute("INSERT INTO marques (nom) VALUES (?)", (nom,))
            conn.commit()
        except sqlite3.IntegrityError:
            messagebox.showerror("Erreur", "Marque déjà existante.")
        conn.close()
        self.nom_var.set("")
        self._refresh()

    def _delete(self):
        sel = self.tree.selection()
        if not sel: return messagebox.showwarning("Sélection", "Sélectionnez une marque.")
        mid = int(sel[0])
        conn = get_conn()
        count = conn.execute("SELECT COUNT(*) FROM produits WHERE marque_id=?", (mid,)).fetchone()[0]
        conn.close()
        if count > 0:
            return messagebox.showerror("Impossible", f"Cette marque est utilisée par {count} produit(s).")
        if messagebox.askyesno("Confirmer", "Supprimer cette marque ?"):
            conn = get_conn()
            conn.execute("DELETE FROM marques WHERE id=?", (mid,))
            conn.commit()
            conn.close()
            self._refresh()

# ─────────────────────────────────────────────────────────────────────────────
#  PAGE FOURNISSEURS
# ─────────────────────────────────────────────────────────────────────────────

class FournisseursPage(tk.Frame):
    def __init__(self, parent, app):
        super().__init__(parent, bg=COLORS["light"])
        page_header(self, "🏭 Fournisseurs", "Gérer vos fournisseurs")
        self._build()

    def _build(self):
        bar = tk.Frame(self, bg=COLORS["light"])
        bar.pack(fill="x", padx=18, pady=8)
        tk.Button(bar, text="+ Nouveau Fournisseur", font=("Segoe UI", 10, "bold"),
                  bg=COLORS["success"], fg="white", relief="flat", padx=14, pady=7, cursor="hand2",
                  command=self._new).pack(side="left", padx=(0, 6))
        tk.Button(bar, text="✏️ Modifier", font=("Segoe UI", 10, "bold"),
                  bg=COLORS["secondary"], fg="white", relief="flat", padx=14, pady=7, cursor="hand2",
                  command=self._edit).pack(side="left", padx=(0, 6))
        tk.Button(bar, text="🗑️ Supprimer", font=("Segoe UI", 10, "bold"),
                  bg=COLORS["accent"], fg="white", relief="flat", padx=14, pady=7, cursor="hand2",
                  command=self._delete).pack(side="left", padx=(0, 6))
        # ── FIX 3: Bouton paiement fournisseur ──
        tk.Button(bar, text="💳 Paiement", font=("Segoe UI", 10, "bold"),
                  bg=COLORS["warning"], fg="white", relief="flat", padx=14, pady=7, cursor="hand2",
                  command=self._paiement).pack(side="left", padx=(0, 6))
        tk.Label(bar, text="Recherche:", font=("Segoe UI", 10), bg=COLORS["light"]).pack(side="left", padx=(20, 4))
        self.search_var = tk.StringVar()
        self.search_var.trace("w", lambda *a: self._refresh())
        ttk.Entry(bar, textvariable=self.search_var, width=22).pack(side="left")

        cols = ("ID", "Nom", "Téléphone", "Email", "Contact", f"Dette ({DEVISE})", "Inscription")
        frame, self.tree = make_tree(self, cols, [50, 180, 120, 180, 130, 120, 110])
        frame.pack(fill="both", expand=True, padx=18, pady=(0, 12))
        self._refresh()

    def _refresh(self):
        for r in self.tree.get_children(): self.tree.delete(r)
        q = self.search_var.get().strip()
        conn = get_conn()
        for i, row in enumerate(conn.execute(
            "SELECT id,nom,COALESCE(telephone,''),COALESCE(email,''),COALESCE(contact,''),solde,date_creation FROM fournisseurs WHERE nom LIKE ? ORDER BY nom",
            (f"%{q}%",)
        )):
            tag = "alerte" if row[5] > 0 else ("even" if i%2==0 else "odd")
            self.tree.insert("", "end", iid=row[0],
                             values=(row[0], row[1], row[2], row[3], row[4], f"{row[5]:,.0f}", row[6]),
                             tags=(tag,))
        conn.close()

    def _selected_id(self):
        sel = self.tree.selection()
        if not sel:
            messagebox.showwarning("Sélection", "Sélectionnez un fournisseur.")
            return None
        return int(sel[0])

    def _new(self):
        FournisseurDialog(self, None, self._refresh)

    def _edit(self):
        fid = self._selected_id()
        if fid:
            FournisseurDialog(self, fid, self._refresh)

    def _paiement(self):
        fid = self._selected_id()
        if fid:
            PaiementFournisseurDialog(self, fid, self._refresh)

    def _delete(self):
        fid = self._selected_id()
        if fid:
            if messagebox.askyesno("Confirmer", "Supprimer ce fournisseur ?", icon="warning"):
                conn = get_conn()
                conn.execute("DELETE FROM fournisseurs WHERE id=?", (fid,))
                conn.commit()
                conn.close()
                self._refresh()


class FournisseurDialog(tk.Toplevel):
    def __init__(self, parent, fid, callback):
        super().__init__(parent)
        self.fid = fid
        self.callback = callback
        self.title("Nouveau Fournisseur" if not fid else "Modifier Fournisseur")
        self.geometry("420x380")
        self.resizable(False, False)
        self.configure(bg="white")
        self.grab_set()
        self._build()
        if fid:
            self._load()

    def _build(self):
        tk.Label(self, text="Fiche Fournisseur", font=("Segoe UI", 13, "bold"),
                 bg="white", fg=COLORS["primary"]).pack(pady=(16, 4))
        tk.Frame(self, bg=COLORS["secondary"], height=2).pack(fill="x", padx=20)
        form = tk.Frame(self, bg="white")
        form.pack(fill="both", expand=True, padx=24, pady=12)
        form.grid_columnconfigure(1, weight=1)
        self.nom_var,     _ = label_entry(form, "Nom *",      0, 0, "white", 22)
        self.tel_var,     _ = label_entry(form, "Téléphone",  1, 0, "white", 22)
        self.email_var,   _ = label_entry(form, "Email",      2, 0, "white", 22)
        self.adr_var,     _ = label_entry(form, "Adresse",    3, 0, "white", 22)
        self.contact_var, _ = label_entry(form, "Contact",    4, 0, "white", 22)
        btn = tk.Frame(self, bg="white")
        btn.pack(fill="x", padx=24, pady=12)
        tk.Button(btn, text="💾 Enregistrer", font=("Segoe UI", 10, "bold"),
                  bg=COLORS["success"], fg="white", relief="flat", padx=16, pady=8, cursor="hand2",
                  command=self._save).pack(side="left", padx=(0, 8))
        tk.Button(btn, text="Annuler", bg="#94A3B8", fg="white", relief="flat", padx=16, pady=8,
                  cursor="hand2", command=self.destroy).pack(side="left")

    def _load(self):
        conn = get_conn()
        row = conn.execute("SELECT nom,telephone,email,adresse,contact FROM fournisseurs WHERE id=?", (self.fid,)).fetchone()
        conn.close()
        if row:
            self.nom_var.set(row[0]); self.tel_var.set(row[1] or "")
            self.email_var.set(row[2] or ""); self.adr_var.set(row[3] or "")
            self.contact_var.set(row[4] or "")

    def _save(self):
        nom = self.nom_var.get().strip()
        if not nom:
            return messagebox.showwarning("Requis", "Le nom est obligatoire.", parent=self)
        conn = get_conn()
        if self.fid:
            conn.execute("UPDATE fournisseurs SET nom=?,telephone=?,email=?,adresse=?,contact=? WHERE id=?",
                         (nom, self.tel_var.get(), self.email_var.get(), self.adr_var.get(), self.contact_var.get(), self.fid))
        else:
            conn.execute("INSERT INTO fournisseurs (nom,telephone,email,adresse,contact) VALUES (?,?,?,?,?)",
                         (nom, self.tel_var.get(), self.email_var.get(), self.adr_var.get(), self.contact_var.get()))
        conn.commit()
        conn.close()
        self.callback()
        self.destroy()


class PaiementFournisseurDialog(tk.Toplevel):
    """FIX 3: Dialog paiement dette fournisseur."""
    def __init__(self, parent, fid, callback):
        super().__init__(parent)
        self.fid = fid
        self.callback = callback
        self.title("Paiement Fournisseur")
        self.geometry("500x520")
        self.resizable(False, False)
        self.configure(bg="white")
        self.grab_set()
        self._build()

    def _build(self):
        conn = get_conn()
        f = conn.execute("SELECT nom, solde FROM fournisseurs WHERE id=?", (self.fid,)).fetchone()
        conn.close()
        nom_f = f[0]
        dette = f[1]

        hdr = tk.Frame(self, bg=COLORS["primary"])
        hdr.pack(fill="x")
        tk.Label(hdr, text=f"🏭 Fournisseur: {nom_f}", font=("Segoe UI", 12, "bold"),
                 bg=COLORS["primary"], fg="white").pack(padx=14, pady=8, anchor="w")
        tk.Label(hdr, text=f"Dette actuelle: {dette:,.0f} {DEVISE}", font=("Segoe UI", 11),
                 bg=COLORS["primary"], fg="#FCA5A5" if dette > 0 else "#86EFAC").pack(padx=14, pady=(0, 8), anchor="w")

        form = tk.Frame(self, bg="white", padx=20, pady=16)
        form.pack(fill="x")

        tk.Label(form, text=f"Montant payé ({DEVISE}):", font=("Segoe UI", 10, "bold"), bg="white").pack(anchor="w")
        self.montant_var = tk.StringVar()
        ttk.Entry(form, textvariable=self.montant_var, width=20, font=("Segoe UI", 11)).pack(fill="x", pady=4)

        tk.Label(form, text="Motif:", font=("Segoe UI", 10, "bold"), bg="white").pack(anchor="w", pady=(8, 0))
        self.motif_var = tk.StringVar()
        ttk.Entry(form, textvariable=self.motif_var, width=30).pack(fill="x", pady=4)

        tk.Button(form, text="✅ Enregistrer Paiement", font=("Segoe UI", 11, "bold"),
                  bg=COLORS["success"], fg="white", relief="flat", pady=8, cursor="hand2",
                  command=self._save).pack(fill="x", pady=(12, 0))

        tk.Label(self, text="Historique des Paiements", font=("Segoe UI", 11, "bold"),
                 bg="white", fg=COLORS["primary"]).pack(padx=16, pady=(10, 4), anchor="w")
        tk.Frame(self, bg=COLORS["secondary"], height=2).pack(fill="x", padx=16)
        cols = ("Type", "Montant", "Motif", "Date")
        tf, self.hist_tree = make_tree(self, cols, [120, 110, 150, 130])
        tf.pack(fill="both", expand=True, padx=16, pady=8)
        self._load_history()

    def _load_history(self):
        for r in self.hist_tree.get_children(): self.hist_tree.delete(r)
        conn = get_conn()
        for i, row in enumerate(conn.execute(
            "SELECT type, montant, COALESCE(motif,''), strftime('%d/%m/%Y %H:%M',date_paiement) FROM fournisseur_paiements WHERE fournisseur_id=? ORDER BY date_paiement DESC",
            (self.fid,)
        )):
            tag = "alerte" if row[0] == "Dette" else "success"
            self.hist_tree.insert("", "end", values=(row[0], f"{row[1]:,.0f} {DEVISE}", row[2], row[3]), tags=(tag,))
        conn.close()

    def _save(self):
        try:
            montant = float(self.montant_var.get())
            if montant <= 0:
                raise ValueError
        except ValueError:
            return messagebox.showerror("Erreur", "Montant invalide.", parent=self)
        motif = self.motif_var.get().strip()
        conn = get_conn()
        conn.execute("INSERT INTO fournisseur_paiements (fournisseur_id,type,montant,motif) VALUES (?,?,?,?)",
                     (self.fid, "Paiement", montant, motif))
        conn.execute("UPDATE fournisseurs SET solde=solde-? WHERE id=?", (montant, self.fid))
        conn.commit()
        conn.close()
        messagebox.showinfo("Succès", f"Paiement de {montant:,.0f} {DEVISE} enregistré.", parent=self)
        self.montant_var.set("")
        self.motif_var.set("")
        self._load_history()
        self.callback()

# ─────────────────────────────────────────────────────────────────────────────
#  PAGE ACHATS
# ─────────────────────────────────────────────────────────────────────────────

class AchatsPage(tk.Frame):
    def __init__(self, parent, app):
        super().__init__(parent, bg=COLORS["light"])
        self.app = app
        self.items = []
        page_header(self, "🛍️ Gestion des Achats", "Créer et consulter vos bons d'achat fournisseurs")
        self._build()

    def _build(self):
        main = tk.Frame(self, bg=COLORS["light"])
        main.pack(fill="both", expand=True, padx=18, pady=8)
        main.grid_columnconfigure(0, weight=2)
        main.grid_columnconfigure(1, weight=1)
        main.grid_rowconfigure(1, weight=1)

        hdr = tk.Frame(main, bg="white", padx=14, pady=10)
        hdr.grid(row=0, column=0, columnspan=2, sticky="ew", pady=(0, 8))
        hdr.grid_columnconfigure(1, weight=1)
        hdr.grid_columnconfigure(3, weight=1)
        tk.Label(hdr, text="N° Achat:", font=("Segoe UI", 10, "bold"), bg="white").grid(row=0, column=0, sticky="w", padx=(0, 6))
        self.num_var = tk.StringVar(value=self._gen_num())
        ttk.Entry(hdr, textvariable=self.num_var, width=22).grid(row=0, column=1, sticky="ew", padx=(0, 16))
        tk.Label(hdr, text="Fournisseur:", font=("Segoe UI", 10, "bold"), bg="white").grid(row=0, column=2, sticky="w", padx=(0, 6))
        self.four_var = tk.StringVar()
        self.four_cb = ttk.Combobox(hdr, textvariable=self.four_var, state="readonly", width=22)
        self.four_cb.grid(row=0, column=3, sticky="ew")
        tk.Label(hdr, text="Statut:", font=("Segoe UI", 10, "bold"), bg="white").grid(row=1, column=0, sticky="w", padx=(0, 6), pady=(6, 0))
        self.statut_var = tk.StringVar(value="Payé")
        # ── FIX 3: Ajout de 'À crédit' ──
        ttk.Combobox(hdr, textvariable=self.statut_var, values=["Payé", "À crédit", "Partiel"],
                     state="readonly", width=16).grid(row=1, column=1, sticky="w", pady=(6, 0))

        pf = tk.Frame(main, bg="white", padx=14, pady=10)
        pf.grid(row=1, column=0, sticky="nsew", padx=(0, 8))

        pf2 = tk.Frame(pf, bg="white")
        pf2.pack(fill="x")
        tk.Label(pf2, text="Produit:", font=("Segoe UI", 10, "bold"), bg="white").grid(row=0, column=0, sticky="w", padx=(0, 6))
        self.prod_var = tk.StringVar()
        self.prod_cb = ttk.Combobox(pf2, textvariable=self.prod_var, state="readonly", width=30)
        self.prod_cb.grid(row=0, column=1, sticky="ew", padx=4)
        tk.Label(pf2, text="Quantité:", font=("Segoe UI", 10, "bold"), bg="white").grid(row=1, column=0, sticky="w", padx=(0, 6), pady=4)
        self.qty_var = tk.StringVar(value="1")
        ttk.Entry(pf2, textvariable=self.qty_var, width=10).grid(row=1, column=1, sticky="w", padx=4)
        tk.Label(pf2, text=f"Prix unitaire ({DEVISE}):", font=("Segoe UI", 10, "bold"), bg="white").grid(row=2, column=0, sticky="w", padx=(0, 6), pady=4)
        self.prix_var = tk.StringVar(value="0")
        ttk.Entry(pf2, textvariable=self.prix_var, width=14).grid(row=2, column=1, sticky="w", padx=4)
        pf2.grid_columnconfigure(1, weight=1)

        tk.Button(pf, text="➕ Ajouter à la liste", font=("Segoe UI", 10, "bold"),
                  bg=COLORS["secondary"], fg="white", relief="flat", padx=10, pady=6, cursor="hand2",
                  command=self._add_item).pack(fill="x", pady=(8, 4))

        cols = ("Produit", "Qté", f"Prix ({DEVISE})", f"S-Total ({DEVISE})")
        tf, self.tree = make_tree(pf, cols, [220, 70, 100, 110])
        tf.pack(fill="both", expand=True, pady=6)

        recap = tk.Frame(main, bg="white", padx=14, pady=12)
        recap.grid(row=1, column=1, sticky="nsew")
        tk.Label(recap, text="Récapitulatif", font=("Segoe UI", 11, "bold"), bg="white", fg=COLORS["primary"]).pack(anchor="w")
        tk.Frame(recap, bg=COLORS["secondary"], height=2).pack(fill="x", pady=(4, 12))
        tk.Label(recap, text=f"TOTAL ({DEVISE}):", font=("Segoe UI", 10, "bold"), bg="white").pack(anchor="w")
        self.total_lbl = tk.Label(recap, text="0", font=("Segoe UI", 22, "bold"), bg="white", fg=COLORS["success"])
        self.total_lbl.pack(anchor="w", pady=6)
        tk.Button(recap, text="❌ Retirer Article", font=("Segoe UI", 10, "bold"),
                  bg=COLORS["accent"], fg="white", relief="flat", padx=10, pady=5, cursor="hand2",
                  command=self._remove_item).pack(fill="x", pady=(0, 6))
        tk.Button(recap, text="✅ Valider l'Achat", font=("Segoe UI", 11, "bold"),
                  bg=COLORS["success"], fg="white", relief="flat", padx=14, pady=10, cursor="hand2",
                  command=self._valider).pack(fill="x", pady=(0, 6))
        tk.Button(recap, text="📋 Historique Achats", font=("Segoe UI", 10, "bold"),
                  bg=COLORS["primary"], fg="white", relief="flat", padx=10, pady=6, cursor="hand2",
                  command=self._voir_historique).pack(fill="x")

        self._load_fournisseurs()
        self._load_produits()

    def _gen_num(self):
        return f"ACH-{datetime.now().strftime('%Y%m%d%H%M%S')}"

    def _load_fournisseurs(self):
        conn = get_conn()
        rows = conn.execute("SELECT id, nom FROM fournisseurs ORDER BY nom").fetchall()
        conn.close()
        self._four_map = {"— Direct —": None}
        vals = ["— Direct —"]
        for fid, nom in rows:
            self._four_map[nom] = fid
            vals.append(nom)
        self.four_cb["values"] = vals
        self.four_cb.set("— Direct —")

    def _load_produits(self):
        conn = get_conn()
        rows = conn.execute("SELECT id, reference, nom, prix_achat FROM produits ORDER BY nom").fetchall()
        conn.close()
        self._prod_map = {}
        vals = []
        for pid, ref, nom, pa in rows:
            label = f"{ref} - {nom}"
            self._prod_map[label] = {"id": pid, "prix": pa, "nom": nom}
            vals.append(label)
        self.prod_cb["values"] = vals

    def _add_item(self):
        p = self._prod_map.get(self.prod_var.get())
        if not p:
            return messagebox.showwarning("Produit", "Sélectionnez un produit.")
        try:
            qty = int(self.qty_var.get())
            if qty <= 0:
                raise ValueError
            prix = float(self.prix_var.get())
            if prix < 0:
                raise ValueError
        except (ValueError, Exception):
            return messagebox.showerror("Erreur", "Quantité et prix invalides.")
        sous_total = qty * prix
        self.items.append({"prod_id": p["id"], "nom": p["nom"], "qty": qty, "prix": prix, "sous_total": sous_total})
        self._refresh_tree()

    def _refresh_tree(self):
        for r in self.tree.get_children(): self.tree.delete(r)
        total = 0
        for i, item in enumerate(self.items):
            tag = "even" if i%2==0 else "odd"
            self.tree.insert("", "end", values=(item["nom"], item["qty"], f"{item['prix']:,.0f}", f"{item['sous_total']:,.0f}"), tags=(tag,))
            total += item["sous_total"]
        self.total_lbl.config(text=f"{total:,.0f}")

    def _remove_item(self):
        sel = self.tree.selection()
        if not sel: return
        idx = self.tree.index(sel[0])
        self.items.pop(idx)
        self._refresh_tree()

    def _valider(self):
        if not self.items:
            return messagebox.showwarning("Vide", "Ajoutez au moins un article.")
        num = self.num_var.get().strip()
        four_label = self.four_var.get()
        four_id = self._four_map.get(four_label)
        statut = self.statut_var.get()
        total = sum(i["sous_total"] for i in self.items)
        conn = get_conn()
        try:
            c = conn.cursor()
            c.execute("INSERT INTO achats (numero,fournisseur_id,statut,total) VALUES (?,?,?,?)",
                      (num, four_id, statut, total))
            achat_id = c.lastrowid
            for item in self.items:
                c.execute("INSERT INTO achat_details (achat_id,produit_id,quantite,prix_unitaire,sous_total) VALUES (?,?,?,?,?)",
                          (achat_id, item["prod_id"], item["qty"], item["prix"], item["sous_total"]))
                c.execute("UPDATE produits SET quantite=quantite+?, prix_achat=? WHERE id=?",
                          (item["qty"], item["prix"], item["prod_id"]))
                c.execute("INSERT INTO mouvements_stock (produit_id,type,quantite,motif) VALUES (?,?,?,?)",
                          (item["prod_id"], "Entrée", item["qty"], f"Achat {num}"))

            # ── FIX 3: Mise à jour dette fournisseur si achat à crédit ──
            if statut in ("À crédit", "Partiel") and four_id:
                c.execute("UPDATE fournisseurs SET solde=solde+? WHERE id=?", (total, four_id))
                c.execute("INSERT INTO fournisseur_paiements (fournisseur_id,type,montant,motif) VALUES (?,?,?,?)",
                          (four_id, "Dette", total, f"Achat {num}"))

            conn.commit()
            conn.close()
            messagebox.showinfo("Succès", f"Achat {num} enregistré!\nTotal: {total:,.0f} {DEVISE}")
            self.items = []
            self._refresh_tree()
            self.num_var.set(self._gen_num())
        except Exception as ex:
            conn.close()
            messagebox.showerror("Erreur", str(ex))

    def _voir_historique(self):
        HistoriqueAchatsDialog(self)


class HistoriqueAchatsDialog(tk.Toplevel):
    def __init__(self, parent):
        super().__init__(parent)
        self.title("Historique des Achats")
        self.geometry("700x500")
        self.configure(bg="white")
        self.grab_set()
        tk.Label(self, text="📋 Historique des Achats", font=("Segoe UI", 13, "bold"),
                 bg="white", fg=COLORS["primary"]).pack(pady=(14, 4), padx=16, anchor="w")
        tk.Frame(self, bg=COLORS["secondary"], height=2).pack(fill="x", padx=16)
        cols = ("N°", "Fournisseur", "Date", f"Total ({DEVISE})", "Statut")
        tf, tree = make_tree(self, cols, [130, 200, 150, 120, 100])
        tf.pack(fill="both", expand=True, padx=16, pady=10)
        conn = get_conn()
        for i, row in enumerate(conn.execute("""
            SELECT a.numero, COALESCE(f.nom,'Direct'), strftime('%d/%m/%Y %H:%M',a.date_achat), a.total, a.statut
            FROM achats a LEFT JOIN fournisseurs f ON a.fournisseur_id=f.id ORDER BY a.date_achat DESC
        """)):
            tag = "alerte" if row[4] in ("À crédit","Partiel") else ("even" if i%2==0 else "odd")
            tree.insert("", "end", values=(row[0], row[1], row[2], f"{row[3]:,.0f}", row[4]),
                        tags=(tag,))
        conn.close()
        tk.Button(self, text="Fermer", bg=COLORS["primary"], fg="white", relief="flat",
                  padx=14, pady=6, command=self.destroy).pack(pady=8)

# ─────────────────────────────────────────────────────────────────────────────
#  PAGE CLIENTS
# ─────────────────────────────────────────────────────────────────────────────

class ClientsPage(tk.Frame):
    def __init__(self, parent, app):
        super().__init__(parent, bg=COLORS["light"])
        page_header(self, "👥 Gestion des Clients", "Gérer votre base clients et versements")
        self._build()

    def _build(self):
        bar = tk.Frame(self, bg=COLORS["light"])
        bar.pack(fill="x", padx=18, pady=8)
        tk.Button(bar, text="+ Nouveau Client", font=("Segoe UI", 10, "bold"),
                  bg=COLORS["success"], fg="white", relief="flat", padx=14, pady=7, cursor="hand2",
                  command=self._new).pack(side="left", padx=(0, 6))
        tk.Button(bar, text="✏️ Modifier", font=("Segoe UI", 10, "bold"),
                  bg=COLORS["secondary"], fg="white", relief="flat", padx=14, pady=7, cursor="hand2",
                  command=self._edit).pack(side="left", padx=(0, 6))
        tk.Button(bar, text="💳 Versement", font=("Segoe UI", 10, "bold"),
                  bg=COLORS["warning"], fg="white", relief="flat", padx=14, pady=7, cursor="hand2",
                  command=self._versement).pack(side="left", padx=(0, 6))
        tk.Button(bar, text="🗑️ Supprimer", font=("Segoe UI", 10, "bold"),
                  bg=COLORS["accent"], fg="white", relief="flat", padx=14, pady=7, cursor="hand2",
                  command=self._delete).pack(side="left")
        tk.Label(bar, text="Recherche:", font=("Segoe UI", 10), bg=COLORS["light"]).pack(side="left", padx=(20, 4))
        self.search_var = tk.StringVar()
        self.search_var.trace("w", lambda *a: self._refresh())
        ttk.Entry(bar, textvariable=self.search_var, width=22).pack(side="left")

        cols = ("ID", "Nom", "Prénom", "Téléphone", "Email", f"Dette ({DEVISE})", "Inscription")
        frame, self.tree = make_tree(self, cols, [50, 140, 120, 120, 180, 120, 110])
        frame.pack(fill="both", expand=True, padx=18, pady=(0, 12))
        self._refresh()

    def _refresh(self):
        for r in self.tree.get_children(): self.tree.delete(r)
        q = self.search_var.get().strip()
        conn = get_conn()
        for i, row in enumerate(conn.execute(
            "SELECT id,nom,COALESCE(prenom,''),COALESCE(telephone,''),COALESCE(email,''),solde,date_inscription FROM clients WHERE nom LIKE ? OR prenom LIKE ? ORDER BY nom",
            (f"%{q}%", f"%{q}%")
        )):
            tag = "alerte" if row[5] > 0 else ("even" if i%2==0 else "odd")
            self.tree.insert("", "end", iid=row[0],
                             values=(row[0], row[1], row[2], row[3], row[4], f"{row[5]:,.0f}", row[6]),
                             tags=(tag,))
        conn.close()

    def _selected_id(self):
        sel = self.tree.selection()
        if not sel:
            messagebox.showwarning("Sélection", "Sélectionnez un client.")
            return None
        return int(sel[0])

    def _new(self):
        ClientDialog(self, None, self._refresh)

    def _edit(self):
        cid = self._selected_id()
        if cid:
            ClientDialog(self, cid, self._refresh)

    def _versement(self):
        cid = self._selected_id()
        if cid:
            VersementDialog(self, cid, self._refresh)

    def _delete(self):
        cid = self._selected_id()
        if cid:
            if messagebox.askyesno("Confirmer", "Supprimer ce client ?", icon="warning"):
                conn = get_conn()
                conn.execute("DELETE FROM clients WHERE id=?", (cid,))
                conn.commit()
                conn.close()
                self._refresh()


class ClientDialog(tk.Toplevel):
    def __init__(self, parent, cid, callback):
        super().__init__(parent)
        self.cid = cid
        self.callback = callback
        self.title("Nouveau Client" if not cid else "Modifier Client")
        self.geometry("420x360")
        self.resizable(False, False)
        self.configure(bg="white")
        self.grab_set()
        self._build()
        if cid:
            self._load()

    def _build(self):
        tk.Label(self, text="Fiche Client", font=("Segoe UI", 13, "bold"),
                 bg="white", fg=COLORS["primary"]).pack(pady=(16, 4))
        tk.Frame(self, bg=COLORS["secondary"], height=2).pack(fill="x", padx=20)
        form = tk.Frame(self, bg="white")
        form.pack(fill="both", expand=True, padx=24, pady=12)
        form.grid_columnconfigure(1, weight=1)
        self.nom_var,    _ = label_entry(form, "Nom *",     0, 0, "white", 22)
        self.prenom_var, _ = label_entry(form, "Prénom",    1, 0, "white", 22)
        self.tel_var,    _ = label_entry(form, "Téléphone", 2, 0, "white", 22)
        self.email_var,  _ = label_entry(form, "Email",     3, 0, "white", 22)
        self.adr_var,    _ = label_entry(form, "Adresse",   4, 0, "white", 22)
        btn = tk.Frame(self, bg="white")
        btn.pack(fill="x", padx=24, pady=10)
        tk.Button(btn, text="💾 Enregistrer", font=("Segoe UI", 10, "bold"),
                  bg=COLORS["success"], fg="white", relief="flat", padx=16, pady=8, cursor="hand2",
                  command=self._save).pack(side="left", padx=(0, 8))
        tk.Button(btn, text="Annuler", bg="#94A3B8", fg="white", relief="flat", padx=16, pady=8,
                  cursor="hand2", command=self.destroy).pack(side="left")

    def _load(self):
        conn = get_conn()
        row = conn.execute("SELECT nom,prenom,telephone,email,adresse FROM clients WHERE id=?", (self.cid,)).fetchone()
        conn.close()
        if row:
            self.nom_var.set(row[0]); self.prenom_var.set(row[1] or "")
            self.tel_var.set(row[2] or ""); self.email_var.set(row[3] or ""); self.adr_var.set(row[4] or "")

    def _save(self):
        nom = self.nom_var.get().strip()
        if not nom:
            return messagebox.showwarning("Requis", "Le nom est obligatoire.", parent=self)
        conn = get_conn()
        if self.cid:
            conn.execute("UPDATE clients SET nom=?,prenom=?,telephone=?,email=?,adresse=? WHERE id=?",
                         (nom, self.prenom_var.get(), self.tel_var.get(), self.email_var.get(), self.adr_var.get(), self.cid))
        else:
            conn.execute("INSERT INTO clients (nom,prenom,telephone,email,adresse) VALUES (?,?,?,?,?)",
                         (nom, self.prenom_var.get(), self.tel_var.get(), self.email_var.get(), self.adr_var.get()))
        conn.commit()
        conn.close()
        self.callback()
        self.destroy()


class VersementDialog(tk.Toplevel):
    def __init__(self, parent, cid, callback):
        super().__init__(parent)
        self.cid = cid
        self.callback = callback
        self.title("Versement / Remboursement Client")
        self.geometry("500x560")
        self.resizable(False, False)
        self.configure(bg="white")
        self.grab_set()
        self._build()

    def _build(self):
        conn = get_conn()
        client = conn.execute("SELECT nom, prenom, solde FROM clients WHERE id=?", (self.cid,)).fetchone()
        conn.close()
        nom_client = f"{client[0]} {client[1] or ''}".strip()
        dette = client[2]

        hdr = tk.Frame(self, bg=COLORS["primary"])
        hdr.pack(fill="x")
        tk.Label(hdr, text=f"💳 Client: {nom_client}", font=("Segoe UI", 12, "bold"),
                 bg=COLORS["primary"], fg="white").pack(padx=14, pady=8, anchor="w")
        tk.Label(hdr, text=f"Dette actuelle: {dette:,.0f} {DEVISE}", font=("Segoe UI", 11),
                 bg=COLORS["primary"], fg="#FCA5A5" if dette > 0 else "#86EFAC").pack(padx=14, pady=(0, 8), anchor="w")

        form = tk.Frame(self, bg="white", padx=20, pady=16)
        form.pack(fill="x")

        tk.Label(form, text="Type d'opération:", font=("Segoe UI", 10, "bold"), bg="white").pack(anchor="w")
        self.type_var = tk.StringVar(value="Versement")
        type_f = tk.Frame(form, bg="white")
        type_f.pack(fill="x", pady=4)
        for t in ["Versement", "Remboursement"]:
            tk.Radiobutton(type_f, text=t, variable=self.type_var, value=t,
                           bg="white", font=("Segoe UI", 10), activebackground="white").pack(side="left", padx=8)

        tk.Label(form, text=f"Montant ({DEVISE}):", font=("Segoe UI", 10, "bold"), bg="white").pack(anchor="w", pady=(8, 0))
        self.montant_var = tk.StringVar()
        ttk.Entry(form, textvariable=self.montant_var, width=20, font=("Segoe UI", 11)).pack(fill="x", pady=4)

        tk.Label(form, text="Motif:", font=("Segoe UI", 10, "bold"), bg="white").pack(anchor="w", pady=(8, 0))
        self.motif_var = tk.StringVar()
        ttk.Entry(form, textvariable=self.motif_var, width=30).pack(fill="x", pady=4)

        tk.Button(form, text="✅ Enregistrer", font=("Segoe UI", 11, "bold"),
                  bg=COLORS["success"], fg="white", relief="flat", pady=8, cursor="hand2",
                  command=self._save).pack(fill="x", pady=(12, 0))

        tk.Label(self, text="Historique des Opérations", font=("Segoe UI", 11, "bold"),
                 bg="white", fg=COLORS["primary"]).pack(padx=16, pady=(10, 4), anchor="w")
        tk.Frame(self, bg=COLORS["secondary"], height=2).pack(fill="x", padx=16)
        cols = ("Type", "Montant", "Motif", "Date")
        tf, self.hist_tree = make_tree(self, cols, [120, 110, 150, 130])
        tf.pack(fill="both", expand=True, padx=16, pady=8)
        self._load_history()

    def _load_history(self):
        for r in self.hist_tree.get_children(): self.hist_tree.delete(r)
        conn = get_conn()
        for i, row in enumerate(conn.execute(
            "SELECT type, montant, COALESCE(motif,''), strftime('%d/%m/%Y %H:%M',date_versement) FROM client_versements WHERE client_id=? ORDER BY date_versement DESC",
            (self.cid,)
        )):
            tag = "success" if row[0] == "Versement" else "alerte"
            self.hist_tree.insert("", "end", values=(row[0], f"{row[1]:,.0f} {DEVISE}", row[2], row[3]), tags=(tag,))
        conn.close()

    def _save(self):
        try:
            montant = float(self.montant_var.get())
            if montant <= 0:
                raise ValueError
        except ValueError:
            return messagebox.showerror("Erreur", "Montant invalide.", parent=self)
        typ = self.type_var.get()
        motif = self.motif_var.get().strip()
        conn = get_conn()
        conn.execute("INSERT INTO client_versements (client_id,type,montant,motif) VALUES (?,?,?,?)",
                     (self.cid, typ, montant, motif))
        # Versement = client paie sa dette → solde diminue
        delta = -montant if typ == "Versement" else montant
        conn.execute("UPDATE clients SET solde=solde+? WHERE id=?", (delta, self.cid))
        conn.commit()
        conn.close()
        messagebox.showinfo("Succès", f"{typ} de {montant:,.0f} {DEVISE} enregistré.")
        self.montant_var.set("")
        self.motif_var.set("")
        self._load_history()
        self.callback()

# ─────────────────────────────────────────────────────────────────────────────
#  PAGE NOUVELLE VENTE — avec plusieurs bons simultanés (onglets)
# ─────────────────────────────────────────────────────────────────────────────

class NouvelleVentePage(tk.Frame):
    def __init__(self, parent, app):
        super().__init__(parent, bg=COLORS["light"])
        self.app = app
        page_header(self, "🛒 Nouvelle Vente", "Créer plusieurs bons de vente simultanément")
        self._build()

    def _build(self):
        bar = tk.Frame(self, bg=COLORS["light"])
        bar.pack(fill="x", padx=18, pady=(6, 0))
        tk.Button(bar, text="➕ Nouveau Bon", font=("Segoe UI", 10, "bold"),
                  bg=COLORS["success"], fg="white", relief="flat", padx=14, pady=6, cursor="hand2",
                  command=self._new_tab).pack(side="left", padx=(0, 6))
        tk.Button(bar, text="❌ Fermer Bon", font=("Segoe UI", 10, "bold"),
                  bg=COLORS["accent"], fg="white", relief="flat", padx=14, pady=6, cursor="hand2",
                  command=self._close_tab).pack(side="left")

        self.notebook = ttk.Notebook(self)
        self.notebook.pack(fill="both", expand=True, padx=18, pady=8)
        self.tab_counter = 0
        self._new_tab()

    def _new_tab(self):
        self.tab_counter += 1
        tab = BonVenteTab(self.notebook, self.app, f"Bon #{self.tab_counter}")
        self.notebook.add(tab, text=f"  🛒 Bon #{self.tab_counter}  ")
        self.notebook.select(tab)

    def _close_tab(self):
        if self.notebook.index("end") <= 1:
            return messagebox.showwarning("Info", "Gardez au moins un bon de vente ouvert.")
        current = self.notebook.select()
        if current:
            self.notebook.forget(current)


class BonVenteTab(tk.Frame):
    def __init__(self, parent, app, titre):
        super().__init__(parent, bg=COLORS["light"])
        self.app = app
        self.titre = titre
        self.items = []
        self._build()

    def _build(self):
        main = tk.Frame(self, bg=COLORS["light"])
        main.pack(fill="both", expand=True, padx=10, pady=6)
        main.grid_columnconfigure(0, weight=2)
        main.grid_columnconfigure(1, weight=1)
        main.grid_rowconfigure(1, weight=1)

        hdr = tk.Frame(main, bg="white", padx=14, pady=10)
        hdr.grid(row=0, column=0, columnspan=2, sticky="ew", pady=(0, 8))
        hdr.grid_columnconfigure(1, weight=1)
        hdr.grid_columnconfigure(3, weight=1)
        tk.Label(hdr, text="N° Bon:", font=("Segoe UI", 10, "bold"), bg="white").grid(row=0, column=0, sticky="w", padx=(0, 6))
        self.num_var = tk.StringVar(value=self._gen_num())
        ttk.Entry(hdr, textvariable=self.num_var, width=20).grid(row=0, column=1, sticky="ew", padx=(0, 16))
        tk.Label(hdr, text="Client:", font=("Segoe UI", 10, "bold"), bg="white").grid(row=0, column=2, sticky="w", padx=(0, 6))
        self.client_var = tk.StringVar()
        self.client_cb = ttk.Combobox(hdr, textvariable=self.client_var, state="readonly", width=22)
        self.client_cb.grid(row=0, column=3, sticky="ew")
        tk.Label(hdr, text="Statut:", font=("Segoe UI", 10, "bold"), bg="white").grid(row=1, column=0, sticky="w", padx=(0, 6), pady=(6, 0))
        self.statut_var = tk.StringVar(value="Payée")
        ttk.Combobox(hdr, textvariable=self.statut_var, values=["Payée", "En attente", "Annulée"], state="readonly", width=16).grid(row=1, column=1, sticky="w", pady=(6, 0))
        tk.Label(hdr, text="Remise (%):", font=("Segoe UI", 10, "bold"), bg="white").grid(row=1, column=2, sticky="w", padx=(0, 6), pady=(6, 0))
        self.remise_var = tk.StringVar(value="0")
        ttk.Entry(hdr, textvariable=self.remise_var, width=8).grid(row=1, column=3, sticky="w", pady=(6, 0))

        pf = tk.Frame(main, bg="white", padx=14, pady=10)
        pf.grid(row=1, column=0, sticky="nsew", padx=(0, 8))

        sf = tk.Frame(pf, bg="white")
        sf.pack(fill="x")
        tk.Label(sf, text="🔍 Recherche produit:", font=("Segoe UI", 10, "bold"), bg="white").pack(side="left", padx=(0, 4))
        self.prod_search_var = tk.StringVar()
        self.prod_search_var.trace("w", lambda *a: self._search_produit())
        ttk.Entry(sf, textvariable=self.prod_search_var, width=20).pack(side="left", padx=(0, 4))
        tk.Label(sf, text="par:", font=("Segoe UI", 9), bg="white").pack(side="left")
        self.search_by = tk.StringVar(value="Tout")
        ttk.Combobox(sf, textvariable=self.search_by, values=["Tout", "Nom", "Code Barre", "Marque", "Famille"],
                     state="readonly", width=12).pack(side="left", padx=4)
        self.search_by.trace("w", lambda *a: self._search_produit())

        tk.Label(pf, text="Produit:", font=("Segoe UI", 10, "bold"), bg="white").pack(anchor="w", pady=(8, 0))
        self.prod_var = tk.StringVar()
        self.prod_cb = ttk.Combobox(pf, textvariable=self.prod_var, state="readonly", width=36)
        self.prod_cb.pack(fill="x", pady=4)
        self.prod_cb.bind("<<ComboboxSelected>>", self._on_prod_select)

        row_qty = tk.Frame(pf, bg="white")
        row_qty.pack(fill="x")
        tk.Label(row_qty, text="Quantité:", font=("Segoe UI", 10, "bold"), bg="white").pack(side="left", padx=(0, 6))
        # ── FIX 1: StringVar au lieu de IntVar pour éviter TclError ──
        self.qty_var = tk.StringVar(value="1")
        ttk.Spinbox(row_qty, from_=1, to=99999, textvariable=self.qty_var, width=10).pack(side="left", padx=(0, 14))
        tk.Label(row_qty, text=f"Prix ({DEVISE}):", font=("Segoe UI", 10, "bold"), bg="white").pack(side="left", padx=(0, 6))
        self.prix_var = tk.StringVar(value="0")
        ttk.Entry(row_qty, textvariable=self.prix_var, width=12).pack(side="left")

        tk.Button(pf, text="➕ Ajouter à la vente", font=("Segoe UI", 10, "bold"),
                  bg=COLORS["secondary"], fg="white", relief="flat", padx=10, pady=6, cursor="hand2",
                  command=self._add_item).pack(fill="x", pady=(8, 4))

        cols = ("Produit", "Qté", f"Prix ({DEVISE})", f"S-Total ({DEVISE})")
        tf, self.tree = make_tree(pf, cols, [240, 70, 110, 120])
        tf.pack(fill="both", expand=True, pady=4)

        recap = tk.Frame(main, bg="white", padx=14, pady=12)
        recap.grid(row=1, column=1, sticky="nsew")
        tk.Label(recap, text="Récapitulatif", font=("Segoe UI", 11, "bold"), bg="white", fg=COLORS["primary"]).pack(anchor="w")
        tk.Frame(recap, bg=COLORS["secondary"], height=2).pack(fill="x", pady=(4, 10))
        tk.Label(recap, text=f"TOTAL ({DEVISE}):", font=("Segoe UI", 10, "bold"), bg="white").pack(anchor="w")
        self.total_lbl = tk.Label(recap, text="0", font=("Segoe UI", 22, "bold"), bg="white", fg=COLORS["success"])
        self.total_lbl.pack(anchor="w", pady=4)
        tk.Label(recap, text=f"Après remise ({DEVISE}):", font=("Segoe UI", 10, "bold"), bg="white").pack(anchor="w", pady=(6, 0))
        self.total_remise_lbl = tk.Label(recap, text="0", font=("Segoe UI", 16, "bold"), bg="white", fg=COLORS["warning"])
        self.total_remise_lbl.pack(anchor="w", pady=2)
        tk.Button(recap, text="❌ Retirer Article", font=("Segoe UI", 10, "bold"),
                  bg=COLORS["accent"], fg="white", relief="flat", padx=10, pady=5, cursor="hand2",
                  command=self._remove_item).pack(fill="x", pady=(10, 4))
        tk.Button(recap, text="🗑️ Vider le Bon", font=("Segoe UI", 10),
                  bg="#94A3B8", fg="white", relief="flat", padx=10, pady=5, cursor="hand2",
                  command=self._vider).pack(fill="x", pady=(0, 6))
        tk.Button(recap, text="✅ Valider la Vente", font=("Segoe UI", 11, "bold"),
                  bg=COLORS["success"], fg="white", relief="flat", padx=14, pady=10, cursor="hand2",
                  command=self._valider).pack(fill="x")

        self._load_clients()
        self._load_produits()

    def _gen_num(self):
        return f"VTE-{datetime.now().strftime('%Y%m%d%H%M%S')}-{random.randint(10,99)}"

    def _load_clients(self):
        conn = get_conn()
        rows = conn.execute("SELECT id, nom, COALESCE(prenom,'') FROM clients ORDER BY nom").fetchall()
        conn.close()
        self._client_map = {"— Comptant —": None}
        vals = ["— Comptant —"]
        for cid, nom, prenom in rows:
            label = f"{nom} {prenom}".strip()
            self._client_map[label] = cid
            vals.append(label)
        self.client_cb["values"] = vals
        self.client_cb.set("— Comptant —")

    def _load_produits(self, filtre="", by="Tout"):
        conn = get_conn()
        if by == "Code Barre":
            rows = conn.execute("SELECT id,reference,nom,prix_vente,quantite,COALESCE(code_barre,'') FROM produits WHERE COALESCE(code_barre,'') LIKE ? AND quantite>0 ORDER BY nom", (f"%{filtre}%",)).fetchall()
        elif by == "Marque":
            rows = conn.execute("SELECT p.id,p.reference,p.nom,p.prix_vente,p.quantite,COALESCE(p.code_barre,'') FROM produits p LEFT JOIN marques m ON p.marque_id=m.id WHERE COALESCE(m.nom,'') LIKE ? AND p.quantite>0 ORDER BY p.nom", (f"%{filtre}%",)).fetchall()
        elif by == "Famille":
            rows = conn.execute("SELECT p.id,p.reference,p.nom,p.prix_vente,p.quantite,COALESCE(p.code_barre,'') FROM produits p LEFT JOIN categories c ON p.categorie_id=c.id WHERE COALESCE(c.nom,'') LIKE ? AND p.quantite>0 ORDER BY p.nom", (f"%{filtre}%",)).fetchall()
        elif by == "Nom":
            rows = conn.execute("SELECT id,reference,nom,prix_vente,quantite,COALESCE(code_barre,'') FROM produits WHERE nom LIKE ? AND quantite>0 ORDER BY nom", (f"%{filtre}%",)).fetchall()
        else:
            rows = conn.execute("SELECT p.id,p.reference,p.nom,p.prix_vente,p.quantite,COALESCE(p.code_barre,'') FROM produits p LEFT JOIN marques m ON p.marque_id=m.id LEFT JOIN categories c ON p.categorie_id=c.id WHERE (p.nom LIKE ? OR COALESCE(p.code_barre,'') LIKE ? OR COALESCE(m.nom,'') LIKE ? OR COALESCE(c.nom,'') LIKE ?) AND p.quantite>0 ORDER BY p.nom", (f"%{filtre}%",)*4).fetchall()
        conn.close()
        self._prod_map = {}
        vals = []
        for pid, ref, nom, pv, qty, cb in rows:
            label = f"{cb} | {ref} - {nom}" if cb else f"{ref} - {nom}"
            self._prod_map[label] = {"id": pid, "prix": pv, "stock": qty, "nom": nom}
            vals.append(label)
        self.prod_cb["values"] = vals

    def _search_produit(self):
        self._load_produits(self.prod_search_var.get(), self.search_by.get())

    def _on_prod_select(self, e=None):
        p = self._prod_map.get(self.prod_var.get())
        if p:
            self.prix_var.set(str(p["prix"]))

    # ── FIX 1: Correction de l'ajout de produit ──
    def _add_item(self):
        p = self._prod_map.get(self.prod_var.get())
        if not p:
            return messagebox.showwarning("Produit", "Sélectionnez un produit dans la liste.")
        try:
            qty_str = str(self.qty_var.get()).strip()
            if not qty_str:
                qty_str = "1"
            qty = int(qty_str)
            if qty <= 0:
                raise ValueError("Quantité doit être > 0")
            prix_str = str(self.prix_var.get()).strip()
            if not prix_str:
                prix_str = "0"
            prix = float(prix_str)
            if prix < 0:
                raise ValueError("Prix invalide")
        except (ValueError, Exception) as e:
            return messagebox.showerror("Erreur", f"Quantité ou prix invalide.\n{e}")
        if qty > p["stock"]:
            return messagebox.showwarning("Stock insuffisant", f"Stock disponible: {p['stock']}")
        # Vérifier si le produit est déjà dans la liste → mettre à jour la quantité
        for item in self.items:
            if item["prod_id"] == p["id"]:
                if item["qty"] + qty > p["stock"]:
                    return messagebox.showwarning("Stock insuffisant",
                                                  f"Vous avez déjà {item['qty']} en bon. Stock: {p['stock']}")
                item["qty"] += qty
                item["sous_total"] = item["qty"] * item["prix"]
                self._refresh_tree()
                return
        sous_total = qty * prix
        self.items.append({"prod_id": p["id"], "nom": p["nom"], "qty": qty, "prix": prix, "sous_total": sous_total})
        self._refresh_tree()

    def _refresh_tree(self):
        for r in self.tree.get_children(): self.tree.delete(r)
        total = 0
        for i, item in enumerate(self.items):
            tag = "even" if i%2==0 else "odd"
            self.tree.insert("", "end", values=(item["nom"], item["qty"], f"{item['prix']:,.0f}", f"{item['sous_total']:,.0f}"), tags=(tag,))
            total += item["sous_total"]
        try:
            remise = float(str(self.remise_var.get()) or "0")
        except (ValueError, Exception):
            remise = 0
        total_remise = total * (1 - remise/100)
        self.total_lbl.config(text=f"{total:,.0f}")
        self.total_remise_lbl.config(text=f"{total_remise:,.0f}")

    def _remove_item(self):
        sel = self.tree.selection()
        if not sel: return
        idx = self.tree.index(sel[0])
        self.items.pop(idx)
        self._refresh_tree()

    def _vider(self):
        if self.items and messagebox.askyesno("Confirmer", "Vider ce bon de vente ?"):
            self.items = []
            self._refresh_tree()

    def _valider(self):
        if not self.items:
            return messagebox.showwarning("Vide", "Ajoutez au moins un article.")
        num = self.num_var.get().strip()
        client_label = self.client_var.get()
        client_id = self._client_map.get(client_label)
        statut = self.statut_var.get()
        try:
            remise = float(str(self.remise_var.get()) or "0")
        except (ValueError, Exception):
            remise = 0
        total = sum(i["sous_total"] for i in self.items)
        total_apres_remise = total * (1 - remise/100)
        employe_id = self.app.current_user["id"]
        conn = get_conn()
        try:
            c = conn.cursor()
            c.execute("INSERT INTO ventes (numero,client_id,employe_id,statut,total,remise) VALUES (?,?,?,?,?,?)",
                      (num, client_id, employe_id, statut, total_apres_remise, remise))
            vente_id = c.lastrowid
            for item in self.items:
                c.execute("INSERT INTO vente_details (vente_id,produit_id,quantite,prix_unitaire,sous_total) VALUES (?,?,?,?,?)",
                          (vente_id, item["prod_id"], item["qty"], item["prix"], item["sous_total"]))
                c.execute("UPDATE produits SET quantite=quantite-? WHERE id=?", (item["qty"], item["prod_id"]))
                c.execute("INSERT INTO mouvements_stock (produit_id,type,quantite,motif) VALUES (?,?,?,?)",
                          (item["prod_id"], "Sortie", item["qty"], f"Vente {num}"))

            # Enregistrer en caisse si payée
            if statut == "Payée":
                c.execute("INSERT INTO caisse (type,montant,motif,reference) VALUES (?,?,?,?)",
                          ("Entrée", total_apres_remise, f"Vente {num}", num))

            # ── FIX 3: Mise à jour dette client si vente en attente ──
            if statut == "En attente" and client_id:
                c.execute("UPDATE clients SET solde=solde+? WHERE id=?", (total_apres_remise, client_id))
                c.execute("INSERT INTO client_versements (client_id,type,montant,motif) VALUES (?,?,?,?)",
                          (client_id, "Crédit (vente)", total_apres_remise, f"Vente {num}"))

            conn.commit()
            conn.close()
            messagebox.showinfo("Succès", f"Vente {num} enregistrée!\nTotal: {total_apres_remise:,.0f} {DEVISE}")
            self.items = []
            self._refresh_tree()
            self.num_var.set(self._gen_num())
            self._load_produits()
        except Exception as ex:
            conn.close()
            messagebox.showerror("Erreur", str(ex))

# ─────────────────────────────────────────────────────────────────────────────
#  PAGE HISTORIQUE
# ─────────────────────────────────────────────────────────────────────────────

class HistoriquePage(tk.Frame):
    def __init__(self, parent, app):
        super().__init__(parent, bg=COLORS["light"])
        page_header(self, "📋 Historique des Ventes", "Consulter toutes vos transactions")
        self._build()

    def _build(self):
        bar = tk.Frame(self, bg=COLORS["light"])
        bar.pack(fill="x", padx=18, pady=8)
        tk.Button(bar, text="🔍 Détails", font=("Segoe UI", 10, "bold"),
                  bg=COLORS["secondary"], fg="white", relief="flat", padx=14, pady=7, cursor="hand2",
                  command=self._details).pack(side="left", padx=(0, 6))
        # ── FIX 2: Bouton impression facture ──
        tk.Button(bar, text="🖨️ Imprimer Facture", font=("Segoe UI", 10, "bold"),
                  bg=COLORS["warning"], fg="white", relief="flat", padx=14, pady=7, cursor="hand2",
                  command=self._print_facture).pack(side="left", padx=(0, 6))
        tk.Button(bar, text="🔄 Actualiser", font=("Segoe UI", 10, "bold"),
                  bg=COLORS["primary"], fg="white", relief="flat", padx=14, pady=7, cursor="hand2",
                  command=self._refresh).pack(side="left", padx=(0, 12))
        tk.Label(bar, text="Recherche:", font=("Segoe UI", 10), bg=COLORS["light"]).pack(side="left", padx=(0, 4))
        self.search_var = tk.StringVar()
        self.search_var.trace("w", lambda *a: self._refresh())
        ttk.Entry(bar, textvariable=self.search_var, width=22).pack(side="left", padx=(0, 10))
        tk.Label(bar, text="Période:", font=("Segoe UI", 10), bg=COLORS["light"]).pack(side="left", padx=(0, 4))
        self.periode_var = tk.StringVar(value="Tout")
        ttk.Combobox(bar, textvariable=self.periode_var, values=["Tout", "Aujourd'hui", "Ce mois", "Cette année"],
                     state="readonly", width=14).pack(side="left")
        self.periode_var.trace("w", lambda *a: self._refresh())

        cols = ("N°", "Client", "Employé", "Date", "Nb Art.", f"Total ({DEVISE})", "Remise%", "Statut")
        frame, self.tree = make_tree(self, cols, [120, 150, 110, 140, 70, 110, 60, 80])
        frame.pack(fill="both", expand=True, padx=18, pady=(0, 12))
        self._refresh()

    def _refresh(self):
        for r in self.tree.get_children(): self.tree.delete(r)
        q = self.search_var.get().strip()
        periode = self.periode_var.get()
        conn = get_conn()
        base = """
            SELECT v.id, v.numero, COALESCE(c.nom||' '||COALESCE(c.prenom,''),'Comptant'),
                   COALESCE(e.nom,'—'), strftime('%d/%m/%Y %H:%M',v.date_vente),
                   COUNT(vd.id), v.total, v.remise, v.statut
            FROM ventes v
            LEFT JOIN clients c ON v.client_id=c.id
            LEFT JOIN employes e ON v.employe_id=e.id
            LEFT JOIN vente_details vd ON vd.vente_id=v.id
        """
        conds = ["(v.numero LIKE ? OR COALESCE(c.nom,'') LIKE ?)"]
        params = [f"%{q}%", f"%{q}%"]
        if periode == "Aujourd'hui":
            conds.append("date(v.date_vente)=date('now')")
        elif periode == "Ce mois":
            conds.append("strftime('%Y-%m',v.date_vente)=strftime('%Y-%m','now')")
        elif periode == "Cette année":
            conds.append("strftime('%Y',v.date_vente)=strftime('%Y','now')")
        query = base + " WHERE " + " AND ".join(conds) + " GROUP BY v.id ORDER BY v.date_vente DESC"
        rows = conn.execute(query, params).fetchall()
        conn.close()
        for i, row in enumerate(rows):
            tag = "alerte" if row[8] == "En attente" else ("even" if i%2==0 else "odd")
            self.tree.insert("", "end", iid=row[0],
                             values=(row[1], row[2].strip(), row[3], row[4], row[5],
                                     f"{row[6]:,.0f}", f"{row[7]:.0f}%", row[8]),
                             tags=(tag,))

    def _details(self):
        sel = self.tree.selection()
        if not sel:
            return messagebox.showwarning("Sélection", "Sélectionnez une vente.")
        VenteDetailsDialog(self, int(sel[0]))

    def _print_facture(self):
        sel = self.tree.selection()
        if not sel:
            return messagebox.showwarning("Sélection", "Sélectionnez une vente.")
        PrintFactureDialog(self, int(sel[0]))


class VenteDetailsDialog(tk.Toplevel):
    def __init__(self, parent, vente_id):
        super().__init__(parent)
        self.title("Détails de la Vente")
        self.geometry("620x520")
        self.configure(bg="white")
        self.grab_set()
        self.vente_id = vente_id
        conn = get_conn()
        self.v = conn.execute("""
            SELECT v.numero, COALESCE(c.nom||' '||COALESCE(c.prenom,''),'Comptant'),
                   v.date_vente, v.total, v.remise, v.statut, v.notes
            FROM ventes v LEFT JOIN clients c ON v.client_id=c.id WHERE v.id=?
        """, (vente_id,)).fetchone()
        self.details = conn.execute("""
            SELECT p.reference, p.nom, vd.quantite, vd.prix_unitaire, vd.sous_total
            FROM vente_details vd JOIN produits p ON vd.produit_id=p.id WHERE vd.vente_id=?
        """, (vente_id,)).fetchall()
        conn.close()

        hdr = tk.Frame(self, bg=COLORS["primary"])
        hdr.pack(fill="x")
        tk.Label(hdr, text=f"🧾 Facture N° {self.v[0]}", font=("Segoe UI", 14, "bold"),
                 bg=COLORS["primary"], fg="white").pack(padx=14, pady=10, anchor="w")

        info = tk.Frame(self, bg="white")
        info.pack(fill="x", padx=16, pady=8)
        tk.Label(info, text=f"Client: {self.v[1].strip()}  |  Date: {self.v[2]}  |  Statut: {self.v[5]}  |  Remise: {self.v[4]:.0f}%",
                 font=("Segoe UI", 10), bg="white", fg="#555").pack(anchor="w")

        tk.Frame(self, bg=COLORS["secondary"], height=2).pack(fill="x", padx=16)
        cols = ("Réf.", "Produit", "Qté", f"P.U ({DEVISE})", f"S-Total ({DEVISE})")
        tf, tree = make_tree(self, cols, [80, 220, 60, 110, 110])
        tf.pack(fill="both", expand=True, padx=16, pady=8)
        for i, row in enumerate(self.details):
            tree.insert("", "end", values=(row[0], row[1], row[2], f"{row[3]:,.0f}", f"{row[4]:,.0f}"),
                        tags=("even" if i%2==0 else "odd",))

        bot = tk.Frame(self, bg="white")
        bot.pack(fill="x", padx=16, pady=8)
        tk.Label(bot, text="TOTAL:", font=("Segoe UI", 12, "bold"), bg="white").pack(side="left")
        tk.Label(bot, text=f"{self.v[3]:,.0f} {DEVISE}", font=("Segoe UI", 14, "bold"),
                 bg="white", fg=COLORS["success"]).pack(side="left", padx=8)
        # ── FIX 2: Bouton imprimer dans le dialog détails ──
        tk.Button(bot, text="🖨️ Imprimer", font=("Segoe UI", 10, "bold"),
                  bg=COLORS["warning"], fg="white", relief="flat", padx=12, pady=6, cursor="hand2",
                  command=lambda: PrintFactureDialog(self, self.vente_id)).pack(side="right")

# ─────────────────────────────────────────────────────────────────────────────
#  DIALOG IMPRESSION FACTURE  (FIX 2)
# ─────────────────────────────────────────────────────────────────────────────

class PrintFactureDialog(tk.Toplevel):
    """Aperçu et impression de facture."""
    def __init__(self, parent, vente_id):
        super().__init__(parent)
        self.title("🖨️ Impression Facture")
        self.geometry("600x700")
        self.configure(bg="white")
        self.grab_set()
        self.vente_id = vente_id

        conn = get_conn()
        self.v = conn.execute("""
            SELECT v.numero, COALESCE(c.nom||' '||COALESCE(c.prenom,''),'Comptant'),
                   COALESCE(c.telephone,''), COALESCE(c.adresse,''),
                   v.date_vente, v.total, v.remise, v.statut,
                   COALESCE(e.nom,'')
            FROM ventes v
            LEFT JOIN clients c ON v.client_id=c.id
            LEFT JOIN employes e ON v.employe_id=e.id
            WHERE v.id=?
        """, (vente_id,)).fetchone()
        self.details = conn.execute("""
            SELECT p.reference, p.nom, vd.quantite, vd.prix_unitaire, vd.sous_total
            FROM vente_details vd JOIN produits p ON vd.produit_id=p.id WHERE vd.vente_id=?
        """, (vente_id,)).fetchall()
        conn.close()
        self._build()

    def _build(self):
        # En-tête
        tk.Label(self, text="APERÇU FACTURE", font=("Segoe UI", 12, "bold"),
                 bg=COLORS["primary"], fg="white").pack(fill="x", pady=0)

        # Zone de texte (aperçu imprimable)
        frame = tk.Frame(self, bg="white", padx=10, pady=10)
        frame.pack(fill="both", expand=True, padx=10, pady=8)

        self.txt = tk.Text(frame, font=("Courier New", 10), bg="white", relief="solid", bd=1,
                           wrap="none", state="disabled")
        vsb = ttk.Scrollbar(frame, orient="vertical", command=self.txt.yview)
        self.txt.configure(yscrollcommand=vsb.set)
        self.txt.pack(side="left", fill="both", expand=True)
        vsb.pack(side="right", fill="y")

        self._render_facture()

        btn_f = tk.Frame(self, bg="white")
        btn_f.pack(fill="x", padx=16, pady=10)
        tk.Button(btn_f, text="🖨️ Imprimer", font=("Segoe UI", 10, "bold"),
                  bg=COLORS["secondary"], fg="white", relief="flat", padx=16, pady=8, cursor="hand2",
                  command=self._print).pack(side="left", padx=(0, 8))
        tk.Button(btn_f, text="💾 Enregistrer TXT", font=("Segoe UI", 10, "bold"),
                  bg=COLORS["success"], fg="white", relief="flat", padx=16, pady=8, cursor="hand2",
                  command=self._save_txt).pack(side="left", padx=(0, 8))
        tk.Button(btn_f, text="Fermer", bg="#94A3B8", fg="white", relief="flat",
                  padx=16, pady=8, cursor="hand2", command=self.destroy).pack(side="left")

    def _get_text(self):
        v = self.v
        sep = "=" * 50
        sep2 = "-" * 50
        lines = [
            sep,
            f"        {APP_NAME} — FACTURE",
            sep,
            f"N° Facture : {v[0]}",
            f"Date       : {v[4]}",
            f"Vendeur    : {v[8]}",
            sep2,
            f"Client     : {v[1].strip()}",
            f"Téléphone  : {v[2]}",
            f"Adresse    : {v[3]}",
            sep2,
            f"{'Produit':<28} {'Qté':>5} {'P.U':>10} {'Total':>10}",
            sep2,
        ]
        for row in self.details:
            nom = row[1][:27]
            lines.append(f"{nom:<28} {row[2]:>5} {row[3]:>10,.0f} {row[4]:>10,.0f}")
        lines += [
            sep2,
            f"{'Sous-total':<28} {'':<5} {'':<10} {sum(r[4] for r in self.details):>10,.0f}",
        ]
        if v[6] > 0:
            lines.append(f"{'Remise (' + str(int(v[6])) + '%)':<28} {'':<5} {'':<10} {'-':>10}")
        lines += [
            f"{'TOTAL À PAYER':<28} {'':<5} {'':<10} {v[5]:>10,.0f} {DEVISE}",
            sep2,
            f"Statut     : {v[7]}",
            sep,
            "    Merci de votre confiance !",
            sep,
        ]
        return "\n".join(lines)

    def _render_facture(self):
        text = self._get_text()
        self.txt.config(state="normal")
        self.txt.delete("1.0", "end")
        self.txt.insert("1.0", text)
        self.txt.config(state="disabled")

    def _print(self):
        try:
            txt_path = os.path.join(tempfile.gettempdir(), f"facture_{self.v[0]}.txt")
            with open(txt_path, "w", encoding="utf-8") as f:
                f.write(self._get_text())
            if sys.platform == "win32":
                os.startfile(txt_path, "print")
            elif sys.platform == "darwin":
                subprocess.run(["lpr", txt_path])
            else:
                subprocess.run(["lp", txt_path])
            messagebox.showinfo("Impression", "Facture envoyée à l'imprimante.", parent=self)
        except Exception as ex:
            messagebox.showerror("Erreur impression", str(ex), parent=self)

    def _save_txt(self):
        path = filedialog.asksaveasfilename(
            defaultextension=".txt",
            filetypes=[("Texte", "*.txt")],
            initialfile=f"facture_{self.v[0]}.txt",
            parent=self
        )
        if path:
            with open(path, "w", encoding="utf-8") as f:
                f.write(self._get_text())
            messagebox.showinfo("Enregistré", f"Facture sauvegardée:\n{path}", parent=self)

# ─────────────────────────────────────────────────────────────────────────────
#  PAGE STOCK
# ─────────────────────────────────────────────────────────────────────────────

class StockPage(tk.Frame):
    def __init__(self, parent, app):
        super().__init__(parent, bg=COLORS["light"])
        page_header(self, "📊 Gestion du Stock", "Mouvements d'entrée et de sortie")
        self._build()

    def _build(self):
        main = tk.Frame(self, bg=COLORS["light"])
        main.pack(fill="both", expand=True, padx=18, pady=8)
        main.grid_columnconfigure(0, weight=1)
        main.grid_columnconfigure(1, weight=2)

        form = tk.Frame(main, bg="white", padx=16, pady=14)
        form.grid(row=0, column=0, sticky="nsew", padx=(0, 8))
        tk.Label(form, text="Mouvement de Stock", font=("Segoe UI", 12, "bold"),
                 bg="white", fg=COLORS["primary"]).pack(anchor="w", pady=(0, 6))
        tk.Frame(form, bg=COLORS["secondary"], height=2).pack(fill="x", pady=(0, 10))

        tk.Label(form, text="Produit *", font=("Segoe UI", 10, "bold"), bg="white").pack(anchor="w")
        self.prod_var = tk.StringVar()
        self.prod_cb = ttk.Combobox(form, textvariable=self.prod_var, state="readonly", width=26)
        self.prod_cb.pack(fill="x", pady=4)

        tk.Label(form, text="Type *", font=("Segoe UI", 10, "bold"), bg="white").pack(anchor="w", pady=(4, 0))
        self.type_var = tk.StringVar(value="Entrée")
        type_frame = tk.Frame(form, bg="white")
        type_frame.pack(fill="x")
        for t in ["Entrée", "Sortie"]:
            tk.Radiobutton(type_frame, text=t, variable=self.type_var, value=t,
                           bg="white", font=("Segoe UI", 10), activebackground="white").pack(side="left", padx=8)

        tk.Label(form, text="Quantité *", font=("Segoe UI", 10, "bold"), bg="white").pack(anchor="w", pady=(4, 0))
        # ── FIX 1: StringVar pour éviter TclError ──
        self.qty_var = tk.StringVar(value="1")
        ttk.Spinbox(form, from_=1, to=9999, textvariable=self.qty_var).pack(fill="x", pady=4)

        tk.Label(form, text="Motif", font=("Segoe UI", 10, "bold"), bg="white").pack(anchor="w", pady=(4, 0))
        self.motif_var = tk.StringVar()
        ttk.Entry(form, textvariable=self.motif_var).pack(fill="x", pady=4)

        tk.Button(form, text="✅ Enregistrer", font=("Segoe UI", 10, "bold"),
                  bg=COLORS["success"], fg="white", relief="flat", pady=8, cursor="hand2",
                  command=self._save).pack(fill="x", pady=(12, 0))

        right = tk.Frame(main, bg="white")
        right.grid(row=0, column=1, sticky="nsew")
        tk.Label(right, text="État du Stock", font=("Segoe UI", 12, "bold"),
                 bg="white", fg=COLORS["primary"]).pack(anchor="w", padx=12, pady=(12, 4))
        tk.Frame(right, bg=COLORS["secondary"], height=2).pack(fill="x", padx=12)

        cols = ("Réf.", "Produit", "Marque", "Stock", "Seuil", f"Valeur ({DEVISE})", "État")
        tf, self.tree = make_tree(right, cols, [70, 160, 90, 60, 55, 110, 80])
        tf.pack(fill="both", expand=True, padx=8, pady=8)

        self._load_produits()
        self._refresh()

    def _load_produits(self):
        conn = get_conn()
        rows = conn.execute("SELECT id, reference, nom FROM produits ORDER BY nom").fetchall()
        conn.close()
        self._prod_map = {}
        vals = []
        for pid, ref, nom in rows:
            label = f"{ref} - {nom}"
            self._prod_map[label] = pid
            vals.append(label)
        self.prod_cb["values"] = vals

    def _refresh(self):
        for r in self.tree.get_children(): self.tree.delete(r)
        conn = get_conn()
        for i, row in enumerate(conn.execute("""
            SELECT p.reference, p.nom, COALESCE(m.nom,'—'), p.quantite, p.seuil_alerte, p.quantite*p.prix_achat
            FROM produits p LEFT JOIN marques m ON p.marque_id=m.id ORDER BY p.nom
        """)):
            etat = "🔴 Rupture" if row[3] == 0 else ("🟡 Alerte" if row[3] <= row[4] else "🟢 OK")
            tag = "alerte" if row[3] <= row[4] else ("even" if i%2==0 else "odd")
            self.tree.insert("", "end", values=(row[0], row[1], row[2], row[3], row[4], f"{row[5]:,.0f}", etat), tags=(tag,))
        conn.close()

    def _save(self):
        pid = self._prod_map.get(self.prod_var.get())
        if not pid:
            return messagebox.showwarning("Produit", "Sélectionnez un produit.")
        try:
            qty = int(str(self.qty_var.get()).strip() or "1")
            if qty <= 0:
                raise ValueError
        except (ValueError, Exception):
            return messagebox.showerror("Erreur", "Quantité invalide.")
        typ = self.type_var.get()
        motif = self.motif_var.get().strip()
        conn = get_conn()
        if typ == "Sortie":
            stock = conn.execute("SELECT quantite FROM produits WHERE id=?", (pid,)).fetchone()[0]
            if qty > stock:
                conn.close()
                return messagebox.showerror("Stock insuffisant", f"Stock disponible: {stock}")
            conn.execute("UPDATE produits SET quantite=quantite-? WHERE id=?", (qty, pid))
        else:
            conn.execute("UPDATE produits SET quantite=quantite+? WHERE id=?", (qty, pid))
        conn.execute("INSERT INTO mouvements_stock (produit_id,type,quantite,motif) VALUES (?,?,?,?)",
                     (pid, typ, qty, motif))
        conn.commit()
        conn.close()
        messagebox.showinfo("Succès", f"Mouvement de {typ} enregistré.")
        self._refresh()

# ─────────────────────────────────────────────────────────────────────────────
#  PAGE CAISSE
# ─────────────────────────────────────────────────────────────────────────────

class CaissePage(tk.Frame):
    def __init__(self, parent, app):
        super().__init__(parent, bg=COLORS["light"])
        page_header(self, "💰 Caisse", "Gérer les entrées et sorties de caisse")
        self._build()

    def _build(self):
        main = tk.Frame(self, bg=COLORS["light"])
        main.pack(fill="both", expand=True, padx=18, pady=8)
        main.grid_columnconfigure(0, weight=1)
        main.grid_columnconfigure(1, weight=2)

        form = tk.Frame(main, bg="white", padx=16, pady=14)
        form.grid(row=0, column=0, sticky="nsew", padx=(0, 8))
        tk.Label(form, text="Opération de Caisse", font=("Segoe UI", 12, "bold"),
                 bg="white", fg=COLORS["primary"]).pack(anchor="w", pady=(0, 6))
        tk.Frame(form, bg=COLORS["secondary"], height=2).pack(fill="x", pady=(0, 10))

        tk.Label(form, text="Type:", font=("Segoe UI", 10, "bold"), bg="white").pack(anchor="w")
        self.type_var = tk.StringVar(value="Entrée")
        type_f = tk.Frame(form, bg="white")
        type_f.pack(fill="x", pady=4)
        for t in ["Entrée", "Sortie"]:
            tk.Radiobutton(type_f, text=t, variable=self.type_var, value=t,
                           bg="white", font=("Segoe UI", 10), activebackground="white").pack(side="left", padx=8)

        tk.Label(form, text=f"Montant ({DEVISE}):", font=("Segoe UI", 10, "bold"), bg="white").pack(anchor="w", pady=(8, 0))
        self.montant_var = tk.StringVar()
        ttk.Entry(form, textvariable=self.montant_var, width=20).pack(fill="x", pady=4)

        tk.Label(form, text="Motif:", font=("Segoe UI", 10, "bold"), bg="white").pack(anchor="w", pady=(4, 0))
        self.motif_var = tk.StringVar()
        ttk.Entry(form, textvariable=self.motif_var).pack(fill="x", pady=4)

        tk.Button(form, text="✅ Enregistrer", font=("Segoe UI", 10, "bold"),
                  bg=COLORS["success"], fg="white", relief="flat", pady=8, cursor="hand2",
                  command=self._save).pack(fill="x", pady=(12, 0))

        conn = get_conn()
        solde = conn.execute("SELECT COALESCE(SUM(CASE WHEN type='Entrée' THEN montant ELSE -montant END),0) FROM caisse").fetchone()[0]
        conn.close()
        self.solde_lbl = tk.Label(form, text=f"Solde: {solde:,.0f} {DEVISE}",
                                  font=("Segoe UI", 14, "bold"), bg="white",
                                  fg=COLORS["success"] if solde >= 0 else COLORS["accent"])
        self.solde_lbl.pack(anchor="w", pady=(12, 0))

        right = tk.Frame(main, bg="white")
        right.grid(row=0, column=1, sticky="nsew")
        tk.Label(right, text="Mouvements de Caisse", font=("Segoe UI", 12, "bold"),
                 bg="white", fg=COLORS["primary"]).pack(anchor="w", padx=12, pady=(12, 4))
        tk.Frame(right, bg=COLORS["secondary"], height=2).pack(fill="x", padx=12)
        cols = ("Type", f"Montant ({DEVISE})", "Motif", "Référence", "Date")
        tf, self.tree = make_tree(right, cols, [80, 120, 160, 120, 150])
        tf.pack(fill="both", expand=True, padx=8, pady=8)
        self._refresh()

    def _refresh(self):
        for r in self.tree.get_children(): self.tree.delete(r)
        conn = get_conn()
        solde = conn.execute("SELECT COALESCE(SUM(CASE WHEN type='Entrée' THEN montant ELSE -montant END),0) FROM caisse").fetchone()[0]
        self.solde_lbl.config(text=f"Solde: {solde:,.0f} {DEVISE}",
                              fg=COLORS["success"] if solde >= 0 else COLORS["accent"])
        for i, row in enumerate(conn.execute(
            "SELECT type,montant,COALESCE(motif,''),COALESCE(reference,''),strftime('%d/%m/%Y %H:%M',date_operation) FROM caisse ORDER BY date_operation DESC"
        )):
            tag = "success" if row[0] == "Entrée" else "alerte"
            self.tree.insert("", "end", values=(row[0], f"{row[1]:,.0f}", row[2], row[3], row[4]), tags=(tag,))
        conn.close()

    def _save(self):
        try:
            montant = float(self.montant_var.get())
            if montant <= 0:
                raise ValueError
        except (ValueError, Exception):
            return messagebox.showerror("Erreur", "Montant invalide.")
        conn = get_conn()
        conn.execute("INSERT INTO caisse (type,montant,motif) VALUES (?,?,?)",
                     (self.type_var.get(), montant, self.motif_var.get()))
        conn.commit()
        conn.close()
        self.montant_var.set("")
        self.motif_var.set("")
        self._refresh()

# ─────────────────────────────────────────────────────────────────────────────
#  PAGE EMPLOYÉS — avec gestion des permissions  (FIX 4)
# ─────────────────────────────────────────────────────────────────────────────

class EmployesPage(tk.Frame):
    def __init__(self, parent, app):
        super().__init__(parent, bg=COLORS["light"])
        self.app = app
        page_header(self, "👨‍💼 Gestion des Employés", "Gérer les comptes et les permissions")
        self._build()

    def _build(self):
        bar = tk.Frame(self, bg=COLORS["light"])
        bar.pack(fill="x", padx=18, pady=8)
        tk.Button(bar, text="+ Nouvel Employé", font=("Segoe UI", 10, "bold"),
                  bg=COLORS["success"], fg="white", relief="flat", padx=14, pady=7, cursor="hand2",
                  command=self._new).pack(side="left", padx=(0, 6))
        tk.Button(bar, text="✏️ Modifier", font=("Segoe UI", 10, "bold"),
                  bg=COLORS["secondary"], fg="white", relief="flat", padx=14, pady=7, cursor="hand2",
                  command=self._edit).pack(side="left", padx=(0, 6))
        tk.Button(bar, text="🔑 Activer/Désactiver", font=("Segoe UI", 10, "bold"),
                  bg=COLORS["warning"], fg="white", relief="flat", padx=14, pady=7, cursor="hand2",
                  command=self._toggle).pack(side="left", padx=(0, 6))
        # ── FIX 4: Bouton gestion permissions ──
        tk.Button(bar, text="🛡️ Permissions", font=("Segoe UI", 10, "bold"),
                  bg=COLORS["card4"], fg="white", relief="flat", padx=14, pady=7, cursor="hand2",
                  command=self._permissions).pack(side="left", padx=(0, 6))

        # Légende des rôles
        rf = tk.Frame(self, bg=COLORS["light"])
        rf.pack(fill="x", padx=18, pady=(0, 4))
        tk.Label(rf, text="Rôles:", font=("Segoe UI", 9, "bold"), bg=COLORS["light"]).pack(side="left", padx=(0, 6))
        for role, desc in [("Admin","accès total"), ("Vendeur","ventes+clients"), ("Caissier","caisse"), ("Magasinier","stock")]:
            tk.Label(rf, text=f"[{role}]", font=("Segoe UI", 9, "bold"), bg=COLORS["light"], fg=COLORS["secondary"]).pack(side="left", padx=(0, 2))
            tk.Label(rf, text=f"  {desc}", font=("Segoe UI", 9), bg=COLORS["light"], fg="#374151").pack(side="left")

        cols = ("ID", "Nom", "Prénom", "Utilisateur", "Rôle", "Actif", "Créé le")
        frame, self.tree = make_tree(self, cols, [50, 140, 120, 120, 100, 60, 110])
        frame.pack(fill="both", expand=True, padx=18, pady=(0, 12))
        self._refresh()

    def _refresh(self):
        for r in self.tree.get_children(): self.tree.delete(r)
        conn = get_conn()
        for i, row in enumerate(conn.execute("SELECT id,nom,COALESCE(prenom,''),username,role,actif,date_creation FROM employes ORDER BY nom")):
            tag = "even" if i%2==0 else "alerte" if not row[5] else "odd"
            self.tree.insert("", "end", iid=row[0],
                             values=(row[0], row[1], row[2], row[3], row[4], "✅" if row[5] else "❌", row[6]),
                             tags=(tag,))
        conn.close()

    def _selected_id(self):
        sel = self.tree.selection()
        if not sel:
            messagebox.showwarning("Sélection", "Sélectionnez un employé.")
            return None
        return int(sel[0])

    def _new(self):
        EmployeDialog(self, None, self._refresh)

    def _edit(self):
        eid = self._selected_id()
        if eid:
            EmployeDialog(self, eid, self._refresh)

    def _toggle(self):
        eid = self._selected_id()
        if not eid: return
        if eid == self.app.current_user["id"]:
            return messagebox.showwarning("Impossible", "Vous ne pouvez pas désactiver votre propre compte.")
        conn = get_conn()
        actif = conn.execute("SELECT actif FROM employes WHERE id=?", (eid,)).fetchone()[0]
        conn.execute("UPDATE employes SET actif=? WHERE id=?", (0 if actif else 1, eid))
        conn.commit()
        conn.close()
        self._refresh()

    # ── FIX 4: Gestion des permissions par rôle ──
    def _permissions(self):
        PermissionsDialog(self, self.app)


class PermissionsDialog(tk.Toplevel):
    """FIX 4: Admin peut gérer les permissions par rôle."""
    def __init__(self, parent, app):
        super().__init__(parent)
        self.app = app
        self.title("🛡️ Gestion des Permissions par Rôle")
        self.geometry("700x550")
        self.configure(bg="white")
        self.grab_set()
        self._build()

    def _build(self):
        tk.Label(self, text="🛡️ Permissions par Rôle", font=("Segoe UI", 14, "bold"),
                 bg="white", fg=COLORS["primary"]).pack(pady=(14, 4))
        tk.Label(self, text="Cochez les pages accessibles pour chaque rôle.",
                 font=("Segoe UI", 10), bg="white", fg="#64748B").pack()
        tk.Frame(self, bg=COLORS["secondary"], height=2).pack(fill="x", padx=16, pady=8)

        # Récupérer les permissions actuelles
        conn = get_conn()
        rows = conn.execute("SELECT role, page FROM permissions").fetchall()
        conn.close()
        current_perms = {}
        for role, page in rows:
            current_perms.setdefault(role, set()).add(page)

        roles = ["Admin", "Vendeur", "Caissier", "Magasinier"]

        scroll_frame = tk.Frame(self, bg="white")
        scroll_frame.pack(fill="both", expand=True, padx=16, pady=4)

        # En-tête
        header = tk.Frame(scroll_frame, bg=COLORS["primary"])
        header.pack(fill="x")
        tk.Label(header, text="Page", font=("Segoe UI", 10, "bold"), bg=COLORS["primary"],
                 fg="white", width=22, anchor="w").pack(side="left", padx=8, pady=6)
        for role in roles:
            tk.Label(header, text=role, font=("Segoe UI", 10, "bold"), bg=COLORS["primary"],
                     fg="white", width=10, anchor="center").pack(side="left")

        # Grille de permissions
        self.check_vars = {}  # {(role, page): BooleanVar}
        content = tk.Frame(scroll_frame, bg="white")
        content.pack(fill="both", expand=True)

        vsb = ttk.Scrollbar(content, orient="vertical")
        vsb.pack(side="right", fill="y")
        canvas = tk.Canvas(content, bg="white", yscrollcommand=vsb.set, highlightthickness=0)
        canvas.pack(side="left", fill="both", expand=True)
        vsb.config(command=canvas.yview)
        inner = tk.Frame(canvas, bg="white")
        canvas.create_window((0, 0), window=inner, anchor="nw")
        inner.bind("<Configure>", lambda e: canvas.configure(scrollregion=canvas.bbox("all")))

        for i, (page_id, page_label) in enumerate(ALL_PAGES):
            row_bg = "#F8FAFC" if i % 2 == 0 else "white"
            row_f = tk.Frame(inner, bg=row_bg)
            row_f.pack(fill="x")
            tk.Label(row_f, text=page_label, font=("Segoe UI", 10), bg=row_bg,
                     fg=COLORS["primary"], width=22, anchor="w").pack(side="left", padx=8, pady=4)
            for role in roles:
                var = tk.BooleanVar(value=page_id in current_perms.get(role, set()))
                self.check_vars[(role, page_id)] = var
                # Admin: dashboard toujours coché et non modifiable
                state = "disabled" if role == "Admin" else "normal"
                cb = tk.Checkbutton(row_f, variable=var, bg=row_bg,
                                    activebackground=row_bg, state=state)
                cb.pack(side="left", padx=22)

        btn_f = tk.Frame(self, bg="white")
        btn_f.pack(fill="x", padx=16, pady=10)
        tk.Button(btn_f, text="💾 Enregistrer", font=("Segoe UI", 10, "bold"),
                  bg=COLORS["success"], fg="white", relief="flat", padx=16, pady=8, cursor="hand2",
                  command=self._save).pack(side="left", padx=(0, 8))
        tk.Button(btn_f, text="🔄 Réinitialiser", font=("Segoe UI", 10),
                  bg=COLORS["warning"], fg="white", relief="flat", padx=16, pady=8, cursor="hand2",
                  command=self._reset).pack(side="left", padx=(0, 8))
        tk.Button(btn_f, text="Fermer", bg="#94A3B8", fg="white", relief="flat",
                  padx=16, pady=8, cursor="hand2", command=self.destroy).pack(side="left")

    def _save(self):
        conn = get_conn()
        conn.execute("DELETE FROM permissions")
        for (role, page_id), var in self.check_vars.items():
            if var.get() or role == "Admin":  # Admin garde toujours dashboard
                conn.execute("INSERT OR IGNORE INTO permissions (role, page) VALUES (?,?)", (role, page_id))
        # S'assurer que dashboard est toujours accessible à tous
        for role in ["Admin", "Vendeur", "Caissier", "Magasinier"]:
            conn.execute("INSERT OR IGNORE INTO permissions (role, page) VALUES (?,?)", (role, "dashboard"))
        conn.commit()
        conn.close()
        messagebox.showinfo("Succès", "Permissions enregistrées.\nLes changements prennent effet à la prochaine connexion.", parent=self)
        self.destroy()

    def _reset(self):
        if messagebox.askyesno("Confirmer", "Remettre les permissions par défaut ?", parent=self):
            conn = get_conn()
            conn.execute("DELETE FROM permissions")
            for role, pages in DEFAULT_PERMISSIONS.items():
                for page in pages:
                    conn.execute("INSERT OR IGNORE INTO permissions (role, page) VALUES (?,?)", (role, page))
            conn.commit()
            conn.close()
            messagebox.showinfo("Réinitialisé", "Permissions remises à leur valeur par défaut.", parent=self)
            self.destroy()


class EmployeDialog(tk.Toplevel):
    def __init__(self, parent, eid, callback):
        super().__init__(parent)
        self.eid = eid
        self.callback = callback
        self.title("Nouvel Employé" if not eid else "Modifier Employé")
        self.geometry("420x420")
        self.resizable(False, False)
        self.configure(bg="white")
        self.grab_set()
        self._build()
        if eid:
            self._load()

    def _build(self):
        tk.Label(self, text="Fiche Employé", font=("Segoe UI", 13, "bold"),
                 bg="white", fg=COLORS["primary"]).pack(pady=(16, 4))
        tk.Frame(self, bg=COLORS["secondary"], height=2).pack(fill="x", padx=20)
        form = tk.Frame(self, bg="white")
        form.pack(fill="both", expand=True, padx=24, pady=12)
        form.grid_columnconfigure(1, weight=1)
        self.nom_var,      _ = label_entry(form, "Nom *",           0, 0, "white", 22)
        self.prenom_var,   _ = label_entry(form, "Prénom",          1, 0, "white", 22)
        self.tel_var,      _ = label_entry(form, "Téléphone",       2, 0, "white", 22)
        self.user_var,     _ = label_entry(form, "Nom d'util. *",   3, 0, "white", 22)
        self.pwd_var,      _ = label_entry(form, "Mot de passe",    4, 0, "white", 22)
        tk.Label(form, text="Laisser vide pour ne pas changer", font=("Segoe UI", 8),
                 bg="white", fg="#94A3B8").grid(row=5, column=1, sticky="w", padx=4)
        tk.Label(form, text="Rôle *", font=("Segoe UI", 10, "bold"),
                 bg="white", fg=COLORS["primary"]).grid(row=6, column=0, sticky="w", pady=4, padx=4)
        self.role_var = tk.StringVar(value="Vendeur")
        ttk.Combobox(form, textvariable=self.role_var, values=["Admin", "Vendeur", "Caissier", "Magasinier"],
                     state="readonly", width=20).grid(row=6, column=1, sticky="ew", pady=4, padx=4)

        btn = tk.Frame(self, bg="white")
        btn.pack(fill="x", padx=24, pady=10)
        tk.Button(btn, text="💾 Enregistrer", font=("Segoe UI", 10, "bold"),
                  bg=COLORS["success"], fg="white", relief="flat", padx=16, pady=8, cursor="hand2",
                  command=self._save).pack(side="left", padx=(0, 8))
        tk.Button(btn, text="Annuler", bg="#94A3B8", fg="white", relief="flat", padx=16, pady=8,
                  cursor="hand2", command=self.destroy).pack(side="left")

    def _load(self):
        conn = get_conn()
        row = conn.execute("SELECT nom,prenom,telephone,username,role FROM employes WHERE id=?", (self.eid,)).fetchone()
        conn.close()
        if row:
            self.nom_var.set(row[0]); self.prenom_var.set(row[1] or "")
            self.tel_var.set(row[2] or ""); self.user_var.set(row[3]); self.role_var.set(row[4])

    def _save(self):
        nom = self.nom_var.get().strip()
        username = self.user_var.get().strip()
        role = self.role_var.get()
        if not nom or not username:
            return messagebox.showwarning("Requis", "Nom et nom d'utilisateur sont obligatoires.", parent=self)
        conn = get_conn()
        try:
            if self.eid:
                pwd = self.pwd_var.get().strip()
                if pwd:
                    conn.execute("UPDATE employes SET nom=?,prenom=?,telephone=?,username=?,password_hash=?,role=? WHERE id=?",
                                 (nom, self.prenom_var.get(), self.tel_var.get(), username, hash_password(pwd), role, self.eid))
                else:
                    conn.execute("UPDATE employes SET nom=?,prenom=?,telephone=?,username=?,role=? WHERE id=?",
                                 (nom, self.prenom_var.get(), self.tel_var.get(), username, role, self.eid))
            else:
                pwd = self.pwd_var.get().strip()
                if not pwd:
                    conn.close()
                    return messagebox.showwarning("Requis", "Le mot de passe est obligatoire.", parent=self)
                conn.execute("INSERT INTO employes (nom,prenom,telephone,username,password_hash,role) VALUES (?,?,?,?,?,?)",
                             (nom, self.prenom_var.get(), self.tel_var.get(), username, hash_password(pwd), role))
            conn.commit()
            conn.close()
            self.callback()
            self.destroy()
        except sqlite3.IntegrityError:
            conn.close()
            messagebox.showerror("Erreur", "Nom d'utilisateur déjà existant.", parent=self)

# ─────────────────────────────────────────────────────────────────────────────
#  PAGE RAPPORTS
# ─────────────────────────────────────────────────────────────────────────────

class RapportsPage(tk.Frame):
    def __init__(self, parent, app):
        super().__init__(parent, bg=COLORS["light"])
        page_header(self, "📈 Rapports & Statistiques", f"Analyses financières — {DEVISE}")
        self._build()

    def _build(self):
        nb = ttk.Notebook(self)
        nb.pack(fill="both", expand=True, padx=18, pady=8)

        t1 = tk.Frame(nb, bg=COLORS["light"])
        nb.add(t1, text="  📅 Ventes par Période  ")
        self._build_ventes_tab(t1)

        t2 = tk.Frame(nb, bg=COLORS["light"])
        nb.add(t2, text="  💹 Bénéfices  ")
        self._build_benefices_tab(t2)

        t3 = tk.Frame(nb, bg=COLORS["light"])
        nb.add(t3, text="  🏆 Top Produits & Clients  ")
        self._build_top_tab(t3)

        t4 = tk.Frame(nb, bg=COLORS["light"])
        nb.add(t4, text="  💰 Résumé Financier  ")
        self._build_resume_tab(t4)

    def _build_ventes_tab(self, parent):
        conn = get_conn()
        main = tk.Frame(parent, bg=COLORS["light"])
        main.pack(fill="both", expand=True, padx=10, pady=8)
        main.grid_columnconfigure(0, weight=1)
        main.grid_columnconfigure(1, weight=1)

        f1 = tk.Frame(main, bg="white")
        f1.grid(row=0, column=0, sticky="nsew", padx=(0, 6), pady=(0, 6))
        tk.Label(f1, text="📅 Ventes par Jour (30 derniers)", font=("Segoe UI", 11, "bold"),
                 bg="white", fg=COLORS["primary"]).pack(anchor="w", padx=12, pady=(10, 4))
        tk.Frame(f1, bg=COLORS["secondary"], height=2).pack(fill="x", padx=12)
        cols = ("Date", "Nb Ventes", f"CA ({DEVISE})")
        tf, tv = make_tree(f1, cols, [110, 90, 130])
        tf.pack(fill="both", expand=True, padx=8, pady=8)
        for i, row in enumerate(conn.execute("""
            SELECT date(date_vente), COUNT(*), SUM(total) FROM ventes
            WHERE statut='Payée' AND date(date_vente)>=date('now','-30 days')
            GROUP BY date(date_vente) ORDER BY date(date_vente) DESC
        """)):
            tv.insert("", "end", values=(row[0], row[1], f"{row[2]:,.0f}"), tags=("even" if i%2==0 else "odd",))

        f2 = tk.Frame(main, bg="white")
        f2.grid(row=0, column=1, sticky="nsew", pady=(0, 6))
        tk.Label(f2, text="📆 Ventes par Mois (12 derniers)", font=("Segoe UI", 11, "bold"),
                 bg="white", fg=COLORS["primary"]).pack(anchor="w", padx=12, pady=(10, 4))
        tk.Frame(f2, bg=COLORS["secondary"], height=2).pack(fill="x", padx=12)
        cols2 = ("Mois", "Nb Ventes", f"CA ({DEVISE})")
        tf2, tv2 = make_tree(f2, cols2, [110, 90, 130])
        tf2.pack(fill="both", expand=True, padx=8, pady=8)
        for i, row in enumerate(conn.execute("""
            SELECT strftime('%m/%Y',date_vente), COUNT(*), SUM(total) FROM ventes
            WHERE statut='Payée' GROUP BY strftime('%Y-%m',date_vente)
            ORDER BY strftime('%Y-%m',date_vente) DESC LIMIT 12
        """)):
            tv2.insert("", "end", values=(row[0], row[1], f"{row[2]:,.0f}"), tags=("even" if i%2==0 else "odd",))

        f3 = tk.Frame(main, bg="white")
        f3.grid(row=1, column=0, columnspan=2, sticky="nsew")
        tk.Label(f3, text="🗓️ Ventes par Année", font=("Segoe UI", 11, "bold"),
                 bg="white", fg=COLORS["primary"]).pack(anchor="w", padx=12, pady=(10, 4))
        tk.Frame(f3, bg=COLORS["secondary"], height=2).pack(fill="x", padx=12)
        cols3 = ("Année", "Nb Ventes", f"CA Total ({DEVISE})")
        tf3, tv3 = make_tree(f3, cols3, [110, 110, 180])
        tf3.pack(fill="both", expand=True, padx=8, pady=8)
        for i, row in enumerate(conn.execute("""
            SELECT strftime('%Y',date_vente), COUNT(*), SUM(total) FROM ventes
            WHERE statut='Payée' GROUP BY strftime('%Y',date_vente) ORDER BY 1 DESC
        """)):
            tv3.insert("", "end", values=(row[0], row[1], f"{row[2]:,.0f}"), tags=("even" if i%2==0 else "odd",))
        conn.close()

    def _build_benefices_tab(self, parent):
        conn = get_conn()
        main = tk.Frame(parent, bg=COLORS["light"])
        main.pack(fill="both", expand=True, padx=10, pady=8)
        main.grid_columnconfigure(0, weight=1)
        main.grid_columnconfigure(1, weight=1)

        def benef_query(periode):
            if periode == "jour":
                group = "date(v.date_vente)"
                filtre = "AND date(v.date_vente)>=date('now','-30 days')"
                label_col = "Date"
            elif periode == "mois":
                group = "strftime('%Y-%m',v.date_vente)"
                filtre = ""
                label_col = "Mois"
            else:
                group = "strftime('%Y',v.date_vente)"
                filtre = ""
                label_col = "Année"
            return f"""
                SELECT {group},
                    SUM(v.total) as ca,
                    SUM(vd.quantite * p.prix_achat) as cout,
                    SUM(v.total) - SUM(vd.quantite * p.prix_achat) as benefice_brut
                FROM ventes v
                JOIN vente_details vd ON vd.vente_id=v.id
                JOIN produits p ON vd.produit_id=p.id
                WHERE v.statut='Payée' {filtre}
                GROUP BY {group} ORDER BY {group} DESC
                {"LIMIT 30" if periode=="jour" else "LIMIT 12" if periode=="mois" else ""}
            """, label_col

        for i, (periode, col, row_pos) in enumerate([("jour", 0, 0), ("mois", 1, 0), ("annee", 0, 1)]):
            query, label_col = benef_query(periode)
            periode_label = {"jour":"Jour (30 derniers)", "mois":"Mois (12 derniers)", "annee":"Année"}[periode]
            f = tk.Frame(main, bg="white")
            colspan = 2 if periode == "annee" else 1
            f.grid(row=row_pos, column=col, columnspan=colspan, sticky="nsew",
                   padx=(0, 6) if col==0 and colspan==1 else (0, 0), pady=(0, 6) if row_pos==0 else 0)
            tk.Label(f, text=f"💹 Bénéfice par {periode_label}", font=("Segoe UI", 11, "bold"),
                     bg="white", fg=COLORS["primary"]).pack(anchor="w", padx=12, pady=(10, 4))
            tk.Frame(f, bg=COLORS["secondary"], height=2).pack(fill="x", padx=12)
            cols_h = (label_col, f"CA ({DEVISE})", f"Coût ({DEVISE})", f"Bénéf. Brut ({DEVISE})")
            tf, tv = make_tree(f, cols_h, [110, 120, 120, 130])
            tf.pack(fill="both", expand=True, padx=8, pady=8)
            for j, r in enumerate(conn.execute(query)):
                tag = "success" if r[3] and r[3] > 0 else "alerte"
                tv.insert("", "end", values=(r[0], f"{r[1]:,.0f}", f"{r[2]:,.0f}", f"{r[3]:,.0f}"), tags=(tag,))
        conn.close()

    def _build_top_tab(self, parent):
        conn = get_conn()
        main = tk.Frame(parent, bg=COLORS["light"])
        main.pack(fill="both", expand=True, padx=10, pady=8)
        main.grid_columnconfigure(0, weight=1)
        main.grid_columnconfigure(1, weight=1)

        f1 = tk.Frame(main, bg="white")
        f1.grid(row=0, column=0, sticky="nsew", padx=(0, 6))
        tk.Label(f1, text="🏆 Top 10 Produits Vendus", font=("Segoe UI", 11, "bold"),
                 bg="white", fg=COLORS["primary"]).pack(anchor="w", padx=12, pady=(10, 4))
        tk.Frame(f1, bg=COLORS["success"], height=2).pack(fill="x", padx=12)
        cols = ("Produit", "Qté Vendue", f"CA ({DEVISE})")
        tf, tv = make_tree(f1, cols, [200, 100, 120])
        tf.pack(fill="both", expand=True, padx=8, pady=8)
        for i, row in enumerate(conn.execute("""
            SELECT p.nom, SUM(vd.quantite), SUM(vd.sous_total) FROM vente_details vd
            JOIN produits p ON vd.produit_id=p.id JOIN ventes v ON vd.vente_id=v.id
            WHERE v.statut!='Annulée' GROUP BY p.id ORDER BY SUM(vd.quantite) DESC LIMIT 10
        """)):
            tv.insert("", "end", values=(row[0], row[1], f"{row[2]:,.0f}"), tags=("even" if i%2==0 else "odd",))

        f2 = tk.Frame(main, bg="white")
        f2.grid(row=0, column=1, sticky="nsew")
        tk.Label(f2, text="⭐ Top 10 Clients", font=("Segoe UI", 11, "bold"),
                 bg="white", fg=COLORS["primary"]).pack(anchor="w", padx=12, pady=(10, 4))
        tk.Frame(f2, bg=COLORS["warning"], height=2).pack(fill="x", padx=12)
        cols2 = ("Client", "Nb Commandes", f"Total ({DEVISE})")
        tf2, tv2 = make_tree(f2, cols2, [180, 110, 120])
        tf2.pack(fill="both", expand=True, padx=8, pady=8)
        for i, row in enumerate(conn.execute("""
            SELECT COALESCE(c.nom||' '||COALESCE(c.prenom,''), 'Comptant'), COUNT(v.id), SUM(v.total)
            FROM ventes v LEFT JOIN clients c ON v.client_id=c.id
            WHERE v.statut!='Annulée' GROUP BY v.client_id ORDER BY SUM(v.total) DESC LIMIT 10
        """)):
            tv2.insert("", "end", values=(row[0].strip(), row[1], f"{row[2]:,.0f}"), tags=("even" if i%2==0 else "odd",))
        conn.close()

    def _build_resume_tab(self, parent):
        conn = get_conn()
        ca_all   = conn.execute("SELECT COALESCE(SUM(total),0) FROM ventes WHERE statut='Payée'").fetchone()[0]
        ca_mois  = conn.execute("SELECT COALESCE(SUM(total),0) FROM ventes WHERE statut='Payée' AND strftime('%Y-%m',date_vente)=strftime('%Y-%m','now')").fetchone()[0]
        ca_annee = conn.execute("SELECT COALESCE(SUM(total),0) FROM ventes WHERE statut='Payée' AND strftime('%Y',date_vente)=strftime('%Y','now')").fetchone()[0]
        nb_ventes = conn.execute("SELECT COUNT(*) FROM ventes WHERE statut='Payée'").fetchone()[0]
        val_stock = conn.execute("SELECT COALESCE(SUM(quantite*prix_achat),0) FROM produits").fetchone()[0]
        cout_all  = conn.execute("""
            SELECT COALESCE(SUM(vd.quantite*p.prix_achat),0) FROM vente_details vd
            JOIN produits p ON vd.produit_id=p.id JOIN ventes v ON vd.vente_id=v.id WHERE v.statut='Payée'
        """).fetchone()[0]
        benef_brut = ca_all - cout_all
        solde_caisse = conn.execute("SELECT COALESCE(SUM(CASE WHEN type='Entrée' THEN montant ELSE -montant END),0) FROM caisse").fetchone()[0]
        # Dettes clients et fournisseurs
        total_dettes_clients = conn.execute("SELECT COALESCE(SUM(solde),0) FROM clients WHERE solde>0").fetchone()[0]
        total_dettes_fournis = conn.execute("SELECT COALESCE(SUM(solde),0) FROM fournisseurs WHERE solde>0").fetchone()[0]
        conn.close()

        f = tk.Frame(parent, bg="white", padx=24, pady=20)
        f.pack(fill="both", expand=True, padx=18, pady=10)
        tk.Label(f, text="💰 Résumé Financier Global", font=("Segoe UI", 14, "bold"),
                 bg="white", fg=COLORS["primary"]).pack(anchor="w")
        tk.Frame(f, bg=COLORS["secondary"], height=3).pack(fill="x", pady=(6, 16))

        data = [
            (f"CA Total Toutes Ventes ({DEVISE})",       f"{ca_all:,.0f}",    COLORS["success"]),
            (f"CA Ce Mois ({DEVISE})",                    f"{ca_mois:,.0f}",   COLORS["secondary"]),
            (f"CA Cette Année ({DEVISE})",                f"{ca_annee:,.0f}",  COLORS["card4"]),
            ("Nombre Total de Ventes",                    str(nb_ventes),      COLORS["card1"]),
            (f"Coût d'Achat des Ventes ({DEVISE})",       f"{cout_all:,.0f}",  COLORS["warning"]),
            (f"Bénéfice Brut Total ({DEVISE})",           f"{benef_brut:,.0f}", COLORS["success"] if benef_brut >= 0 else COLORS["accent"]),
            (f"Valeur du Stock ({DEVISE})",               f"{val_stock:,.0f}", "#374151"),
            (f"Solde de Caisse ({DEVISE})",               f"{solde_caisse:,.0f}", COLORS["success"] if solde_caisse >= 0 else COLORS["accent"]),
            (f"Total Dettes Clients ({DEVISE})",          f"{total_dettes_clients:,.0f}", COLORS["accent"] if total_dettes_clients > 0 else COLORS["success"]),
            (f"Total Dettes Fournisseurs ({DEVISE})",     f"{total_dettes_fournis:,.0f}", COLORS["accent"] if total_dettes_fournis > 0 else COLORS["success"]),
        ]
        for label, val, color in data:
            row_f = tk.Frame(f, bg="white")
            row_f.pack(fill="x", pady=5)
            tk.Label(row_f, text=label, font=("Segoe UI", 11), bg="white", fg="#374151", width=44, anchor="w").pack(side="left")
            tk.Label(row_f, text=val, font=("Segoe UI", 14, "bold"), bg="white", fg=color).pack(side="right")
            tk.Frame(f, bg="#E2E8F0", height=1).pack(fill="x")

# ─────────────────────────────────────────────────────────────────────────────
#  LANCEMENT
# ─────────────────────────────────────────────────────────────────────────────



def fmt_money(value):
    try:
        return f"{float(value or 0):,.0f}".replace(",", " ")
    except Exception:
        return "0"

def parse_amount(value):
    return float(str(value or "0").replace(" ", "").replace(",", "."))

def is_admin_user(app_or_user):
    user = getattr(app_or_user, "current_user", app_or_user)
    return user.get("role") == "Admin"

_old_init_db = init_db

def init_db():
    _old_init_db()
    conn = get_conn()
    c = conn.cursor()
    c.execute("""CREATE TABLE IF NOT EXISTS historique_actions (id INTEGER PRIMARY KEY AUTOINCREMENT, table_name TEXT NOT NULL, action TEXT NOT NULL, record_id INTEGER, details TEXT, utilisateur TEXT DEFAULT 'Système', date_action TEXT DEFAULT CURRENT_TIMESTAMP)""")
    c.execute("""CREATE TABLE IF NOT EXISTS charges (id INTEGER PRIMARY KEY AUTOINCREMENT, libelle TEXT NOT NULL, categorie TEXT, montant REAL NOT NULL, date_charge TEXT DEFAULT CURRENT_TIMESTAMP, notes TEXT)""")
    c.execute("""CREATE TABLE IF NOT EXISTS inventaires (id INTEGER PRIMARY KEY AUTOINCREMENT, produit_id INTEGER NOT NULL, quantite_theorique INTEGER NOT NULL, quantite_reelle INTEGER NOT NULL, ecart INTEGER NOT NULL, notes TEXT, date_inventaire TEXT DEFAULT CURRENT_TIMESTAMP, FOREIGN KEY (produit_id) REFERENCES produits(id))""")
    c.execute("""CREATE TABLE IF NOT EXISTS parametres (cle TEXT PRIMARY KEY, valeur TEXT)""")
    for sql in ["ALTER TABLE ventes ADD COLUMN tva_taux REAL DEFAULT 0", "ALTER TABLE ventes ADD COLUMN tva_montant REAL DEFAULT 0"]:
        try:
            c.execute(sql)
        except sqlite3.OperationalError:
            pass
    for k, v in {"magasin_nom": APP_NAME, "magasin_telephone": "", "magasin_email": "", "magasin_adresse": "", "tva_active": "0", "tva_taux": "19"}.items():
        c.execute("INSERT OR IGNORE INTO parametres (cle,valeur) VALUES (?,?)", (k, v))
    for table_name, label_col in [("produits", "nom"), ("employes", "username"), ("fournisseurs", "nom"), ("clients", "nom")]:
        c.execute(f"""CREATE TRIGGER IF NOT EXISTS hist_{table_name}_insert AFTER INSERT ON {table_name} BEGIN INSERT INTO historique_actions(table_name, action, record_id, details) VALUES('{table_name}', 'Création', NEW.id, COALESCE(NEW.{label_col}, '')); END""")
        c.execute(f"""CREATE TRIGGER IF NOT EXISTS hist_{table_name}_update AFTER UPDATE ON {table_name} BEGIN INSERT INTO historique_actions(table_name, action, record_id, details) VALUES('{table_name}', 'Modification', NEW.id, COALESCE(NEW.{label_col}, '')); END""")
        c.execute(f"""CREATE TRIGGER IF NOT EXISTS hist_{table_name}_delete BEFORE DELETE ON {table_name} BEGIN INSERT INTO historique_actions(table_name, action, record_id, details) VALUES('{table_name}', 'Suppression', OLD.id, COALESCE(OLD.{label_col}, '')); END""")
    for page in [("charges", "Charges"), ("inventaire", "Inventaire"), ("parametres", "Paramètres")]:
        if page[0] not in [p[0] for p in ALL_PAGES]:
            ALL_PAGES.append(page)
    c.execute("DELETE FROM permissions WHERE page='dashboard' AND role!='Admin'")
    for page in ["charges", "inventaire", "parametres"]:
        c.execute("INSERT OR IGNORE INTO permissions (role,page) VALUES ('Admin',?)", (page,))
    c.execute("INSERT OR IGNORE INTO permissions (role,page) VALUES ('Magasinier','inventaire')")
    conn.commit()
    conn.close()

def get_setting(key, default=""):
    conn = get_conn()
    row = conn.execute("SELECT valeur FROM parametres WHERE cle=?", (key,)).fetchone()
    conn.close()
    return row[0] if row else default

def set_setting(key, value):
    conn = get_conn()
    conn.execute("INSERT INTO parametres (cle,valeur) VALUES (?,?) ON CONFLICT(cle) DO UPDATE SET valeur=excluded.valeur", (key, str(value)))
    conn.commit()
    conn.close()

def is_tva_enabled():
    return get_setting("tva_active", "0") == "1"

def get_tva_rate():
    try:
        return float(get_setting("tva_taux", "19") or 0)
    except ValueError:
        return 0

class App(App):
    def __init__(self, user):
        tk.Tk.__init__(self)
        self.current_user = user
        self.title(f"{APP_NAME} — {user['nom']} ({user['role']})")
        self.geometry("1366x780")
        self.minsize(1100, 680)
        self.configure(bg=COLORS["primary"])
        self._setup_style()
        self._build_ui()
        allowed = get_allowed_pages(self.current_user["role"])
        self._show_page("dashboard" if "dashboard" in allowed else (allowed[0] if allowed else "nouvelle_vente"))

    def _build_sidebar(self):
        logo_frame = tk.Frame(self.sidebar, bg=COLORS["dark"], height=90)
        logo_frame.pack(fill="x")
        logo_frame.pack_propagate(False)
        tk.Label(logo_frame, text="📦", font=("Segoe UI", 26), bg=COLORS["dark"], fg="white").pack(pady=(10, 0))
        tk.Label(logo_frame, text=APP_NAME, font=("Segoe UI", 14, "bold"), bg=COLORS["dark"], fg="white").pack()
        tk.Label(logo_frame, text=self.current_user["role"], font=("Segoe UI", 8), bg=COLORS["dark"], fg=COLORS["text_light"]).pack()
        tk.Frame(self.sidebar, bg="#334155", height=1).pack(fill="x", pady=(0, 6))
        all_menus = [("🏠", "Tableau de Bord", "dashboard"), ("📦", "Produits", "produits"), ("🏷️", "Catégories", "categories"), ("⭐", "Marques", "marques"), ("🏭", "Fournisseurs", "fournisseurs"), ("👨‍💼", "Employés", "employes"), ("🛍️", "Achats", "achats"), ("👥", "Clients", "clients"), ("🛒", "Nouvelle Vente", "nouvelle_vente"), ("📋", "Historique", "historique"), ("📊", "Stock", "stock"), ("🧮", "Inventaire", "inventaire"), ("💰", "Caisse", "caisse"), ("💸", "Charges", "charges"), ("📈", "Rapports", "rapports"), ("⚙️", "Paramètres", "parametres")]
        nav_canvas = tk.Canvas(self.sidebar, bg=COLORS["sidebar"], highlightthickness=0, bd=0)
        nav_scroll = ttk.Scrollbar(self.sidebar, orient="vertical", command=nav_canvas.yview)
        self.nav_container = tk.Frame(nav_canvas, bg=COLORS["sidebar"])
        nav_canvas.create_window((0, 0), window=self.nav_container, anchor="nw", width=212)
        nav_canvas.configure(yscrollcommand=nav_scroll.set)
        self.nav_container.bind("<Configure>", lambda e: nav_canvas.configure(scrollregion=nav_canvas.bbox("all")))
        nav_canvas.pack(side="left", fill="both", expand=True)
        nav_scroll.pack(side="right", fill="y")
        nav_canvas.bind_all("<MouseWheel>", lambda e: nav_canvas.yview_scroll(int(-1 * (e.delta / 120)), "units"))
        allowed = get_allowed_pages(self.current_user["role"])
        self.nav_buttons = {}
        for icon, label, page_id in all_menus:
            if page_id in allowed:
                self.nav_buttons[page_id] = self._make_nav_btn(icon, label, page_id)
        bottom = tk.Frame(self.sidebar, bg=COLORS["dark"])
        bottom.pack(fill="x", side="bottom")
        tk.Label(bottom, text=f"👤 {self.current_user['nom']}", font=("Segoe UI", 9, "bold"), bg=COLORS["dark"], fg="white").pack(pady=(6, 0))
        tk.Button(bottom, text="Déconnexion", font=("Segoe UI", 9), bg=COLORS["accent"], fg="white", relief="flat", cursor="hand2", command=self._logout).pack(fill="x", padx=8, pady=6)

    def _make_nav_btn(self, icon, label, page_id):
        parent = getattr(self, "nav_container", self.sidebar)
        frame = tk.Frame(parent, bg=COLORS["sidebar"], cursor="hand2")
        frame.pack(fill="x", padx=4, pady=0)
        icon_l = tk.Label(frame, text=icon, font=("Segoe UI", 12), bg=COLORS["sidebar"], fg="white", width=3)
        icon_l.pack(side="left", padx=(6, 3), pady=6)
        text_l = tk.Label(frame, text=label, font=("Segoe UI", 9), bg=COLORS["sidebar"], fg=COLORS["text_light"], anchor="w")
        text_l.pack(side="left", fill="x", expand=True)
        def click(_=None):
            self._show_page(page_id)
        for w in (frame, icon_l, text_l):
            w.bind("<Button-1>", click)
            w.bind("<Enter>", lambda e, f=frame, i=icon_l, t=text_l: self._nav_hover(f, i, t, True))
            w.bind("<Leave>", lambda e, f=frame, i=icon_l, t=text_l: self._nav_hover(f, i, t, False))
        frame._icon_l = icon_l
        frame._text_l = text_l
        return frame

    def _show_page(self, page_id):
        allowed = get_allowed_pages(self.current_user["role"])
        if page_id not in allowed:
            messagebox.showwarning("Accès refusé", "Vous n'avez pas accès à cette page.")
            return
        self.current_page = page_id
        self._set_active_nav(page_id)
        for w in self.content.winfo_children():
            w.destroy()
        builders = {"dashboard": DashboardPage, "produits": ProduitsPage, "categories": CategoriesPage, "marques": MarquesPage, "fournisseurs": FournisseursPage, "achats": AchatsPage, "clients": ClientsPage, "nouvelle_vente": NouvelleVentePage, "historique": HistoriquePage, "stock": StockPage, "inventaire": InventairePage, "caisse": CaissePage, "charges": ChargesPage, "employes": EmployesPage, "rapports": RapportsPage, "parametres": ParametresPage}
        builders[page_id](self.content, self).grid(row=0, column=0, sticky="nsew")

class ProduitsPage(ProduitsPage):
    def __init__(self, parent, app):
        super().__init__(parent, app)
        if not is_admin_user(app):
            self.tree["displaycolumns"] = [c for c in self.tree["columns"] if not c.startswith("P.Achat")]

class StockPage(StockPage):
    def __init__(self, parent, app):
        super().__init__(parent, app)
        if not is_admin_user(app):
            self.tree["displaycolumns"] = [c for c in self.tree["columns"] if not c.startswith("Valeur")]

class BarcodeDialog(BarcodeDialog):
    def _write_barcode_png(self, path):
        from PIL import Image, ImageDraw
        img = Image.new("RGB", (560, 230), "white")
        draw = ImageDraw.Draw(img)
        draw.text((20, 12), self.nom, fill="black")
        draw.text((20, 35), f"Réf: {self.reference}", fill="black")
        try:
            import barcode as bc
            from barcode.writer import ImageWriter
            import io
            barcode_class = bc.get_barcode_class("code128")
            buffer = io.BytesIO()
            barcode_class(str(self.code), writer=ImageWriter()).write(buffer, options={"write_text": False, "quiet_zone": 3, "module_height": 20})
            buffer.seek(0)
            bimg = Image.open(buffer).convert("RGB").resize((520, 120))
            img.paste(bimg, (20, 60))
        except Exception:
            x = 20
            for ch in str(self.code):
                for bit in bin(ord(ch))[2:].zfill(8):
                    w = 2 if bit == "1" else 1
                    if bit == "1":
                        draw.rectangle([x, 65, x + w, 175], fill="black")
                    x += w + 2
                    if x > 535:
                        break
                if x > 535:
                    break
        draw.text((20, 185), str(self.code), fill="black")
        img.save(path)

    def _print(self):
        try:
            path = os.path.join(tempfile.gettempdir(), f"barcode_{self.reference or self.code}.png")
            self._write_barcode_png(path)
            if sys.platform == "win32":
                os.startfile(path, "print")
            elif sys.platform == "darwin":
                subprocess.run(["lpr", path], check=False)
            else:
                subprocess.run(["lp", path], check=False)
            messagebox.showinfo("Impression", "Code-barres envoyé à l'imprimante.", parent=self)
        except Exception as ex:
            messagebox.showerror("Erreur impression", str(ex), parent=self)

    def _save_png(self):
        path = filedialog.asksaveasfilename(defaultextension=".png", filetypes=[("PNG", "*.png")], initialfile=f"barcode_{self.reference}.png", parent=self)
        if not path:
            return
        try:
            self._write_barcode_png(path)
            messagebox.showinfo("Enregistré", f"Image sauvegardée:\n{path}", parent=self)
        except ImportError:
            messagebox.showerror("Erreur", "Pillow requis: pip install pillow", parent=self)
        except Exception as ex:
            messagebox.showerror("Erreur", str(ex), parent=self)

class BonVenteTab(BonVenteTab):
    def _build(self):
        self.private_hidden = False
        super()._build()
        info = tk.Frame(self, bg="#E0F2FE", padx=10, pady=6)
        info.pack(fill="x", padx=10, pady=(6, 0), before=self.winfo_children()[0])
        self.caisse_lbl = tk.Label(info, text=f"Somme actuelle en caisse : {fmt_money(self._get_caisse_solde())} {DEVISE}", font=("Segoe UI", 10, "bold"), bg="#E0F2FE", fg=COLORS["primary"])
        self.caisse_lbl.pack(side="left")
        tk.Button(info, text="Masquer les prix", bg=COLORS["primary"], fg="white", relief="flat", padx=10, pady=4, command=self._toggle_private).pack(side="right")
        self.remise_var.trace("w", lambda *a: self._refresh_tree())

    def _get_caisse_solde(self):
        conn = get_conn()
        solde = conn.execute("SELECT COALESCE(SUM(CASE WHEN type='Entrée' THEN montant ELSE -montant END),0) FROM caisse").fetchone()[0]
        conn.close()
        return solde

    def _toggle_private(self):
        self.private_hidden = not self.private_hidden
        self.tree["displaycolumns"] = ["Produit", "Qté"] if self.private_hidden else list(self.tree["columns"])
        self._refresh_tree()

    def _refresh_tree(self):
        super()._refresh_tree()
        if getattr(self, "private_hidden", False):
            self.total_lbl.config(text="Masqué")
            self.total_remise_lbl.config(text="Masqué")

    def _valider(self):
        if not self.items:
            return messagebox.showwarning("Vide", "Ajoutez au moins un article.")
        num = self.num_var.get().strip()
        client_id = self._client_map.get(self.client_var.get())
        statut = self.statut_var.get()
        try:
            remise = parse_amount(self.remise_var.get())
        except ValueError:
            remise = 0
        total_ht = sum(i["sous_total"] for i in self.items) * (1 - remise/100)
        tva_montant = total_ht * get_tva_rate() / 100 if is_tva_enabled() else 0
        total_ttc = total_ht + tva_montant
        conn = get_conn()
        try:
            c = conn.cursor()
            c.execute("INSERT INTO ventes (numero,client_id,employe_id,statut,total,remise,tva_taux,tva_montant) VALUES (?,?,?,?,?,?,?,?)", (num, client_id, self.app.current_user["id"], statut, total_ttc, remise, get_tva_rate() if is_tva_enabled() else 0, tva_montant))
            vente_id = c.lastrowid
            for item in self.items:
                c.execute("INSERT INTO vente_details (vente_id,produit_id,quantite,prix_unitaire,sous_total) VALUES (?,?,?,?,?)", (vente_id, item["prod_id"], item["qty"], item["prix"], item["sous_total"]))
                c.execute("UPDATE produits SET quantite=quantite-? WHERE id=?", (item["qty"], item["prod_id"]))
                c.execute("INSERT INTO mouvements_stock (produit_id,type,quantite,motif) VALUES (?,?,?,?)", (item["prod_id"], "Sortie", item["qty"], f"Vente {num}"))
            if statut == "Payée":
                c.execute("INSERT INTO caisse (type,montant,motif,reference) VALUES (?,?,?,?)", ("Entrée", total_ttc, f"Vente {num}", num))
            if statut == "En attente" and client_id:
                c.execute("UPDATE clients SET solde=solde+? WHERE id=?", (total_ttc, client_id))
                c.execute("INSERT INTO client_versements (client_id,type,montant,motif) VALUES (?,?,?,?)", (client_id, "Crédit (vente)", total_ttc, f"Vente {num}"))
            conn.commit()
            conn.close()
            messagebox.showinfo("Succès", f"Vente {num} enregistrée!\nTotal: {fmt_money(total_ttc)} {DEVISE}")
            if client_id is None and statut == "Payée" and messagebox.askyesno("Ticket", "Imprimer le ticket de caisse ?"):
                PrintFactureDialog(self, vente_id, ticket=True)
            self.items = []
            self._refresh_tree()
            self.num_var.set(self._gen_num())
            self._load_produits()
            self.caisse_lbl.config(text=f"Somme actuelle en caisse : {fmt_money(self._get_caisse_solde())} {DEVISE}")
        except Exception as ex:
            conn.close()
            messagebox.showerror("Erreur", str(ex))

class HistoriquePage(HistoriquePage):
    def __init__(self, parent, app):
        super().__init__(parent, app)
        bar = self.winfo_children()[1]
        tk.Button(bar, text="Historiques Fiches", font=("Segoe UI", 10, "bold"), bg=COLORS["card4"], fg="white", relief="flat", padx=14, pady=7, cursor="hand2", command=lambda: HistoriqueFichesDialog(self)).pack(side="left", padx=(0, 6))

class HistoriqueFichesDialog(tk.Toplevel):
    def __init__(self, parent):
        super().__init__(parent)
        self.title("Historiques articles, employés, fournisseurs et clients")
        self.geometry("860x560")
        self.configure(bg="white")
        self.grab_set()
        nb = ttk.Notebook(self)
        nb.pack(fill="both", expand=True, padx=12, pady=12)
        for table_name, label in [("produits", "Articles"), ("employes", "Employés"), ("fournisseurs", "Fournisseurs"), ("clients", "Clients")]:
            frame = tk.Frame(nb, bg="white")
            nb.add(frame, text=f"  {label}  ")
            tf, tree = make_tree(frame, ("Date", "Action", "ID", "Détails", "Utilisateur"), [150, 120, 70, 330, 120])
            tf.pack(fill="both", expand=True, padx=8, pady=8)
            conn = get_conn()
            rows = conn.execute("SELECT strftime('%d/%m/%Y %H:%M',date_action), action, record_id, COALESCE(details,''), COALESCE(utilisateur,'') FROM historique_actions WHERE table_name=? ORDER BY date_action DESC LIMIT 500", (table_name,)).fetchall()
            conn.close()
            for i, row in enumerate(rows):
                tree.insert("", "end", values=row, tags=("even" if i % 2 == 0 else "odd",))

class ChargesPage(tk.Frame):
    def __init__(self, parent, app):
        super().__init__(parent, bg=COLORS["light"])
        page_header(self, "Gestion des Charges", "Ajouter et suivre les dépenses")
        self._build()

    def _build(self):
        main = tk.Frame(self, bg=COLORS["light"])
        main.pack(fill="both", expand=True, padx=18, pady=8)
        main.grid_columnconfigure(0, weight=1); main.grid_columnconfigure(1, weight=2)
        form = tk.Frame(main, bg="white", padx=16, pady=14)
        form.grid(row=0, column=0, sticky="nsew", padx=(0, 8))
        self.libelle_var = tk.StringVar(); self.cat_var = tk.StringVar(); self.montant_var = tk.StringVar(); self.notes_var = tk.StringVar()
        for label, var in [("Libellé *", self.libelle_var), ("Catégorie", self.cat_var), (f"Montant ({DEVISE}) *", self.montant_var), ("Notes", self.notes_var)]:
            tk.Label(form, text=label, font=("Segoe UI", 10, "bold"), bg="white").pack(anchor="w", pady=(6, 0))
            ttk.Entry(form, textvariable=var).pack(fill="x", pady=3)
        tk.Button(form, text="Enregistrer", bg=COLORS["success"], fg="white", relief="flat", pady=8, command=self._save).pack(fill="x", pady=(12, 0))
        right = tk.Frame(main, bg="white"); right.grid(row=0, column=1, sticky="nsew")
        self.total_lbl = tk.Label(right, text="", font=("Segoe UI", 12, "bold"), bg="white", fg=COLORS["accent"]); self.total_lbl.pack(anchor="w", padx=12, pady=(12, 4))
        tf, self.tree = make_tree(right, ("Date", "Libellé", "Catégorie", f"Montant ({DEVISE})", "Notes"), [130, 180, 120, 120, 180])
        tf.pack(fill="both", expand=True, padx=8, pady=8)
        self._refresh()

    def _refresh(self):
        for r in self.tree.get_children(): self.tree.delete(r)
        conn = get_conn(); total = conn.execute("SELECT COALESCE(SUM(montant),0) FROM charges").fetchone()[0]
        self.total_lbl.config(text=f"Total charges : {fmt_money(total)} {DEVISE}")
        rows = conn.execute("SELECT strftime('%d/%m/%Y %H:%M',date_charge), libelle, COALESCE(categorie,''), montant, COALESCE(notes,'') FROM charges ORDER BY date_charge DESC").fetchall(); conn.close()
        for i, row in enumerate(rows): self.tree.insert("", "end", values=(row[0], row[1], row[2], fmt_money(row[3]), row[4]), tags=("even" if i % 2 == 0 else "odd",))

    def _save(self):
        if not self.libelle_var.get().strip(): return messagebox.showwarning("Requis", "Le libellé est obligatoire.")
        try:
            montant = parse_amount(self.montant_var.get())
            if montant <= 0: raise ValueError
        except ValueError:
            return messagebox.showerror("Erreur", "Montant invalide.")
        conn = get_conn(); libelle = self.libelle_var.get().strip()
        conn.execute("INSERT INTO charges (libelle,categorie,montant,notes) VALUES (?,?,?,?)", (libelle, self.cat_var.get(), montant, self.notes_var.get()))
        conn.execute("INSERT INTO caisse (type,montant,motif,reference) VALUES (?,?,?,?)", ("Sortie", montant, f"Charge: {libelle}", "CHARGE"))
        conn.commit(); conn.close(); self.libelle_var.set(""); self.cat_var.set(""); self.montant_var.set(""); self.notes_var.set(""); self._refresh()

class InventairePage(tk.Frame):
    def __init__(self, parent, app):
        super().__init__(parent, bg=COLORS["light"])
        page_header(self, "Inventaire", "Comparer le stock réel au stock informatique")
        self._build()

    def _build(self):
        top = tk.Frame(self, bg=COLORS["light"]); top.pack(fill="x", padx=18, pady=8)
        tk.Button(top, text="Ajuster stock sélectionné", bg=COLORS["success"], fg="white", relief="flat", padx=14, pady=7, command=self._adjust).pack(side="left")
        tk.Label(top, text="Quantité réelle:", bg=COLORS["light"], font=("Segoe UI", 10, "bold")).pack(side="left", padx=(18, 4))
        self.real_var = tk.StringVar(); ttk.Entry(top, textvariable=self.real_var, width=10).pack(side="left")
        tk.Label(top, text="Note:", bg=COLORS["light"]).pack(side="left", padx=(12, 4))
        self.note_var = tk.StringVar(); ttk.Entry(top, textvariable=self.note_var, width=28).pack(side="left")
        tf, self.tree = make_tree(self, ("ID", "Réf.", "Produit", "Stock", "Seuil", "Dernier inventaire"), [50, 90, 260, 80, 80, 160])
        tf.pack(fill="both", expand=True, padx=18, pady=(0, 12)); self._refresh()

    def _refresh(self):
        for r in self.tree.get_children(): self.tree.delete(r)
        conn = get_conn(); rows = conn.execute("""SELECT p.id, p.reference, p.nom, p.quantite, p.seuil_alerte, COALESCE((SELECT strftime('%d/%m/%Y %H:%M', date_inventaire) FROM inventaires i WHERE i.produit_id=p.id ORDER BY i.date_inventaire DESC LIMIT 1),'Jamais') FROM produits p ORDER BY p.nom""").fetchall(); conn.close()
        for i, row in enumerate(rows): self.tree.insert("", "end", iid=row[0], values=row, tags=("alerte" if row[3] <= row[4] else ("even" if i % 2 == 0 else "odd"),))

    def _adjust(self):
        sel = self.tree.selection()
        if not sel: return messagebox.showwarning("Sélection", "Sélectionnez un article.")
        try:
            real = int(self.real_var.get())
            if real < 0: raise ValueError
        except ValueError:
            return messagebox.showerror("Erreur", "Quantité réelle invalide.")
        pid = int(sel[0]); conn = get_conn(); current = conn.execute("SELECT quantite FROM produits WHERE id=?", (pid,)).fetchone()[0]; ecart = real - current
        conn.execute("INSERT INTO inventaires (produit_id,quantite_theorique,quantite_reelle,ecart,notes) VALUES (?,?,?,?,?)", (pid, current, real, ecart, self.note_var.get()))
        conn.execute("UPDATE produits SET quantite=? WHERE id=?", (real, pid))
        if ecart != 0: conn.execute("INSERT INTO mouvements_stock (produit_id,type,quantite,motif) VALUES (?,?,?,?)", (pid, "Entrée" if ecart > 0 else "Sortie", abs(ecart), "Ajustement inventaire"))
        conn.commit(); conn.close(); messagebox.showinfo("Inventaire", f"Stock ajusté. Écart: {ecart}"); self.real_var.set(""); self.note_var.set(""); self._refresh()

class ParametresPage(tk.Frame):
    def __init__(self, parent, app):
        super().__init__(parent, bg=COLORS["light"]); page_header(self, "Paramètres", "Coordonnées magasin et TVA"); self._build()
    def _build(self):
        form = tk.Frame(self, bg="white", padx=24, pady=20); form.pack(fill="both", expand=True, padx=18, pady=10); self.vars = {}
        for i, (key, label) in enumerate([("magasin_nom", "Nom du magasin"), ("magasin_telephone", "Téléphone"), ("magasin_email", "Email"), ("magasin_adresse", "Adresse"), ("tva_taux", "Taux TVA (%)")]):
            var = tk.StringVar(value=get_setting(key, "")); self.vars[key] = var; tk.Label(form, text=label, bg="white", font=("Segoe UI", 10, "bold")).grid(row=i, column=0, sticky="w", pady=6, padx=4); ttk.Entry(form, textvariable=var, width=46).grid(row=i, column=1, sticky="ew", pady=6, padx=4)
        self.tva_active = tk.BooleanVar(value=is_tva_enabled()); tk.Checkbutton(form, text="Activer la TVA", variable=self.tva_active, bg="white", font=("Segoe UI", 10, "bold")).grid(row=5, column=1, sticky="w", pady=8); tk.Button(form, text="Enregistrer", bg=COLORS["success"], fg="white", relief="flat", padx=16, pady=8, command=self._save).grid(row=6, column=1, sticky="w", pady=14); form.grid_columnconfigure(1, weight=1)
    def _save(self):
        for key, var in self.vars.items(): set_setting(key, var.get())
        set_setting("tva_active", "1" if self.tva_active.get() else "0"); messagebox.showinfo("Paramètres", "Paramètres enregistrés.")

class PrintFactureDialog(PrintFactureDialog):
    def __init__(self, parent, vente_id, ticket=False):
        self.ticket = ticket; super().__init__(parent, vente_id); self.title("Ticket de caisse" if ticket else "Impression Facture")
    def _get_text(self):
        v = self.v; conn = get_conn(); row = conn.execute("SELECT COALESCE(tva_taux,0), COALESCE(tva_montant,0) FROM ventes WHERE id=?", (self.vente_id,)).fetchone(); conn.close(); tva_taux, tva_montant = row if row else (0, 0)
        width = 40 if getattr(self, "ticket", False) else 58; sep = "=" * width; sep2 = "-" * width
        lines = [sep, get_setting("magasin_nom", APP_NAME).center(width), ("TICKET DE CAISSE" if getattr(self, "ticket", False) else "FACTURE").center(width), sep]
        for label, key in [("Adresse", "magasin_adresse"), ("Tél", "magasin_telephone"), ("Email", "magasin_email")]:
            val = get_setting(key, "")
            if val: lines.append(f"{label:<8}: {val}")
        lines += [sep2, f"N°       : {v[0]}", f"Date     : {v[4]}", f"Vendeur  : {v[8]}", sep2, f"Client   : {v[1].strip()}"]
        if v[2]: lines.append(f"Tél cl.  : {v[2]}")
        if v[3]: lines.append(f"Adresse  : {v[3]}")
        lines += [sep2, f"{'Produit':<24} {'Qté':>4} {'P.U':>10} {'Total':>10}", sep2]
        for row in self.details: lines.append(f"{row[1][:24]:<24} {row[2]:>4} {fmt_money(row[3]):>10} {fmt_money(row[4]):>10}")
        sous_total = sum(r[4] for r in self.details); total_ht = v[5] - (tva_montant or 0); lines += [sep2, f"{'Sous-total articles':<39} {fmt_money(sous_total):>10}"]
        if v[6] > 0: lines.append(f"{'Remise ' + str(int(v[6])) + '%':<39} {fmt_money(sous_total-total_ht):>10}")
        if tva_montant and tva_montant > 0: lines.append(f"{'TVA ' + fmt_money(tva_taux) + '%':<39} {fmt_money(tva_montant):>10}")
        lines += [f"{'TOTAL À PAYER':<39} {fmt_money(v[5]):>10} {DEVISE}", sep2, f"Statut   : {v[7]}", sep, "Merci de votre confiance !", sep]
        return "\n".join(lines)

class RapportsPage(RapportsPage):
    def _build_top_tab(self, parent):
        conn = get_conn(); main = tk.Frame(parent, bg=COLORS["light"]); main.pack(fill="both", expand=True, padx=10, pady=8); main.grid_columnconfigure(0, weight=1); main.grid_columnconfigure(1, weight=1)
        for col, title, query in [(0, "Top Produits par bénéfice", """SELECT p.nom, SUM(vd.quantite), SUM(vd.sous_total), SUM((vd.prix_unitaire-p.prix_achat)*vd.quantite) FROM vente_details vd JOIN produits p ON vd.produit_id=p.id JOIN ventes v ON vd.vente_id=v.id WHERE v.statut!='Annulée' GROUP BY p.id ORDER BY SUM((vd.prix_unitaire-p.prix_achat)*vd.quantite) DESC LIMIT 10"""), (1, "Top Clients par bénéfice", """SELECT COALESCE(c.nom||' '||COALESCE(c.prenom,''), 'Comptant'), COUNT(DISTINCT v.id), SUM(vd.sous_total), SUM((vd.prix_unitaire-p.prix_achat)*vd.quantite) FROM ventes v JOIN vente_details vd ON vd.vente_id=v.id JOIN produits p ON vd.produit_id=p.id LEFT JOIN clients c ON v.client_id=c.id WHERE v.statut!='Annulée' GROUP BY v.client_id ORDER BY SUM((vd.prix_unitaire-p.prix_achat)*vd.quantite) DESC LIMIT 10""")]:
            f = tk.Frame(main, bg="white"); f.grid(row=0, column=col, sticky="nsew", padx=(0, 6) if col == 0 else 0); tk.Label(f, text=title, font=("Segoe UI", 11, "bold"), bg="white", fg=COLORS["primary"]).pack(anchor="w", padx=12, pady=(10, 4)); tf, tv = make_tree(f, ("Nom", "Qté/Ventes", f"CA ({DEVISE})", f"Bénéfice ({DEVISE})"), [180, 90, 110, 130]); tf.pack(fill="both", expand=True, padx=8, pady=8)
            for i, row in enumerate(conn.execute(query)): tv.insert("", "end", values=(str(row[0]).strip(), row[1], fmt_money(row[2]), fmt_money(row[3])), tags=("even" if i % 2 == 0 else "odd",))
        conn.close()

if __name__ == "__main__":
    login = LoginWindow()
    login.mainloop()
    if login.logged_user:
        app = App(login.logged_user)
        app.mainloop()
