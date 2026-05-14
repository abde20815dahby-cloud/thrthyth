import copy
import json
import logging
import os
import threading
import traceback

import customtkinter as ctk
from PIL import Image
from tkinter import filedialog, messagebox, TclError

from tools.map_engine import MODULES_OK
from tools.parser import TBCParser, parse_observation_text
from tools.pdf_ancfcc import ANCFCC_PDF
from tools.pdf_fiche_signaletique import FICHE_SIGNALETIQUE_PDF
from tools.pdf_observation import OBSERVATION_PDF
from tools.parser_fermeture import TBCParserFermeture
from tools.pdf_fermeture import FERMETURE_PDF
from tools.utils import natural_sort_key, sanitize_filename

# ==========================================
# 5. الواجهة الرئيسية (Enterprise Edition)
# ==========================================
ctk.set_default_color_theme("blue")

# Premium UI tokens (Light, Dark) — tuples enable appearance-mode switching
CLR_APP_BG = ("#EEF2F6", "#0B1120")
CLR_CARD = ("#FFFFFF", "#111827")
CLR_NAVY = ("#0F2744", "#0F2744")
CLR_NAVY_HOVER = ("#1A3A5C", "#1A3A5C")
CLR_TEAL = ("#0D7377", "#14B8A6")
CLR_TEAL_HOVER = ("#0A5C5F", "#0D9488")
CLR_MUTED = ("#64748B", "#94A3B8")
CLR_BORDER = ("#D8DEE6", "#1F2937")
CLR_LINE_INACTIVE = ("#E2E8F0", "#1F2937")
CLR_DONE_SOFT = ("#CCFBF1", "#064E3B")
CLR_TEXT = ("#0F2744", "#F8FAFC")
CLR_INPUT_BG = ("#FAFBFC", "#1F2937")
CLR_WRAP_PANEL = ("#F4F7FA", "#1E293B")
CLR_GLOBAL_PANEL = ("#F0F9FF", "#0B1E2E")
CLR_GLOBAL_BORDER = ("#BAE6FD", "#1E3A5F")
CLR_IMG_ACCENT = ("#17a2b8", "#22D3EE")
CLR_HEADER_LOAD = ("#475569", "#64748B")
CLR_HEADER_LOAD_H = ("#334155", "#475569")
CLR_HEADER_SAVE = ("#334155", "#475569")
CLR_HEADER_SAVE_H = ("#1E293B", "#64748B")
CLR_PREV_HOVER = ("#E8EEF5", "#334155")
CLR_DROPDOWN_HOVER = ("#E0F2FE", "#1E3A5F")
CLR_SUCCESS_BTN = ("#047857", "#059669")
CLR_SUCCESS_BTN_H = ("#065F46", "#047857")
CLR_DANGER_BTN = ("#B91C1C", "#DC2626")
CLR_DANGER_BTN_H = ("#991B1B", "#B91C1C")
CLR_INFO_BTN = ("#1D4ED8", "#3B82F6")
CLR_INFO_BTN_H = ("#1E40AF", "#2563EB")

FONT_FAMILY = "Segoe UI"
FONT_TITLE = (FONT_FAMILY, 20, "bold")
FONT_HEADING = (FONT_FAMILY, 15, "bold")
FONT_BODY = (FONT_FAMILY, 13)
FONT_LABEL = (FONT_FAMILY, 13, "bold")
FONT_SMALL = (FONT_FAMILY, 11)
FONT_CAPTION = (FONT_FAMILY, 10)
FONT_MONO = ("Consolas", 12)

ENTRY_HEIGHT = 38
BTN_HEIGHT = 40
CORNER_CARD = 14
CORNER_CTRL = 10
CORNER_PILL = 18
PAD_PAGE_X = 24
PAD_PAGE_Y = 20

# Minimum window (standard laptop / user requirement)
MIN_WIN_W = 800
MIN_WIN_H = 600


class GpsTBCWizardApp(ctk.CTk):
    def __init__(self):
        super().__init__()
        self.title("GpsTBC - Système Professionnel ANCFCC")
        self.geometry("1000x700")
        self.minsize(MIN_WIN_W, MIN_WIN_H)
        self.configure(fg_color=CLR_APP_BG)

        self.config_file = "gpstbc_config.json"
        self.app_config = {"theme": "Light", "def_cadastre": "d'Oujda", "def_nature": "Lotissement"}
        self.load_config()

        self._layout_job = None
        self._preview_resize_job = None
        self._responsive_wrap_labels = []
        self._gallery_ctk_image = None

        self.data_store = {
            "sd": "",
            "prop": "",
            "nat": self.app_config["def_nature"],
            "req": "",
            "titre": "",
            "cadastre": self.app_config["def_cadastre"],
            "determinations": {},
            "unique_pts": [],
            "config": {},
            "observations": "",
        }
        self.html_vars = {
            "1ere Détermination": ctk.StringVar(),
            "2eme Détermination": ctk.StringVar(),
            "Coord. définitives": ctk.StringVar(),
            "Fermeture de boucle": ctk.StringVar(),
        }
        self.img_folder = ""
        self.image_files = []
        self.image_to_point = {}
        self.current_img_idx = 0

        self.current_step = 1
        self.setup_ui()
        self.show_step(1)
        self.bind("<Configure>", self._on_root_configure)

        if not MODULES_OK:
            messagebox.showwarning(
                "Avertissement",
                "Bibliothèques manquantes. Installez: pip install Pillow pyproj requests",
            )

    def load_config(self):
        if os.path.exists(self.config_file):
            try:
                with open(self.config_file, "r", encoding="utf-8") as f:
                    loaded = json.load(f)
                if isinstance(loaded, dict):
                    self.app_config.update(loaded)
            except (OSError, json.JSONDecodeError, TypeError):
                pass
        ctk.set_appearance_mode(self.app_config.get("theme", "Light"))

    def save_config(self):
        try:
            with open(self.config_file, "w", encoding="utf-8") as f:
                json.dump(self.app_config, f, indent=4, ensure_ascii=False)
        except OSError as e:
            logging.error("Erreur save config: %s", e)

    def toggle_theme(self):
        new_theme = "Dark" if self.app_config.get("theme") == "Light" else "Light"
        self.app_config["theme"] = new_theme
        ctk.set_appearance_mode(new_theme)
        self.save_config()
        if hasattr(self, "btn_theme"):
            self.btn_theme.configure(text="☀️" if new_theme == "Dark" else "🌙")

    def open_settings(self):
        win = ctk.CTkToplevel(self)
        win.title("Paramètres Globaux")
        win.geometry("450x250")
        win.transient(self)
        win.grab_set()
        win.configure(fg_color=CLR_APP_BG)

        ctk.CTkLabel(
            win, text="Service du Cadastre par défaut:", font=FONT_LABEL, text_color=CLR_TEXT
        ).pack(pady=(20, 5))
        ent_cad = ctk.CTkEntry(
            win,
            width=300,
            height=ENTRY_HEIGHT,
            corner_radius=CORNER_CTRL,
            font=FONT_BODY,
            fg_color=CLR_INPUT_BG,
            text_color=CLR_TEXT,
            border_color=CLR_BORDER,
        )
        ent_cad.insert(0, self.app_config.get("def_cadastre", "d'Oujda"))
        ent_cad.pack()

        ctk.CTkLabel(
            win, text="Nature de l'affaire par défaut:", font=FONT_LABEL, text_color=CLR_TEXT
        ).pack(pady=(15, 5))
        ent_nat = ctk.CTkEntry(
            win,
            width=300,
            height=ENTRY_HEIGHT,
            corner_radius=CORNER_CTRL,
            font=FONT_BODY,
            fg_color=CLR_INPUT_BG,
            text_color=CLR_TEXT,
            border_color=CLR_BORDER,
        )
        ent_nat.insert(0, self.app_config.get("def_nature", "Lotissement"))
        ent_nat.pack()

        def save_and_close():
            self.app_config["def_cadastre"] = ent_cad.get().strip() or "d'Oujda"
            self.app_config["def_nature"] = ent_nat.get().strip() or "Lotissement"
            self.save_config()
            win.destroy()
            messagebox.showinfo(
                "Succès",
                "Paramètres sauvegardés (s'appliqueront aux nouveaux dossiers et champs par défaut).",
            )

        ctk.CTkButton(
            win,
            text="Enregistrer",
            command=save_and_close,
            fg_color=CLR_SUCCESS_BTN,
            hover_color=CLR_SUCCESS_BTN_H,
            height=BTN_HEIGHT,
            text_color=("#FFFFFF", "#FFFFFF"),
        ).pack(pady=20)

    def _build_project_state_dict(self):
        """Same snapshot shape as manual save — used by save_project and auto-backup before PDF generation."""
        return {
            "step1": {
                "sd": self.inp_sd.get(),
                "prop": self.inp_prop.get(),
                "nat": self.inp_nat.get(),
                "req": self.inp_req.get(),
                "titre": self.inp_titre.get(),
                "cadastre": self.inp_cadastre.get(),
            },
            "step2": {k: v.get() for k, v in self.html_vars.items()},
            "step4": {"img_folder": self.img_folder, "image_to_point": dict(self.image_to_point)},
            "data_store": {
                "unique_pts": list(self.data_store.get("unique_pts", [])),
                "config": self.data_store.get("config", {}),
            },
            "step5": self.obs_textbox.get("1.0", "end-1c") if hasattr(self, "obs_textbox") else "",
        }

    def save_project(self):
        path = filedialog.asksaveasfilename(
            defaultextension=".gpstbc",
            filetypes=[("Projet GpsTBC", "*.gpstbc")],
        )
        if not path:
            return
        try:
            state = self._build_project_state_dict()
            with open(path, "w", encoding="utf-8") as f:
                json.dump(state, f, indent=2, ensure_ascii=False)
            messagebox.showinfo("Succès", "Projet sauvegardé avec succès.")
        except Exception as e:
            logging.error("save_project:\n%s", traceback.format_exc())
            messagebox.showerror("Erreur", f"Impossible de sauvegarder le projet:\n{e}")

    def load_project(self):
        path = filedialog.askopenfilename(filetypes=[("Projet GpsTBC", "*.gpstbc")])
        if not path:
            return
        try:
            with open(path, "r", encoding="utf-8") as f:
                state = json.load(f)

            s1 = state.get("step1", {})
            for attr in ("sd", "prop", "nat", "req", "titre", "cadastre"):
                ent = getattr(self, f"inp_{attr}", None)
                if ent:
                    ent.delete(0, "end")
                    ent.insert(0, s1.get(attr, "") or "")

            s2 = state.get("step2", {})
            for k, v in s2.items():
                if k in self.html_vars:
                    self.html_vars[k].set(v or "")

            ds = state.get("data_store", {})
            self.data_store["unique_pts"] = list(ds.get("unique_pts", []))
            self.data_store["config"] = dict(ds.get("config", {}))
            if self.data_store["unique_pts"]:
                self.build_step_3_dynamic()

            s4 = state.get("step4", {})
            self.img_folder = s4.get("img_folder", "") or ""
            self.image_to_point = dict(s4.get("image_to_point", {}))
            if self.img_folder and os.path.exists(self.img_folder):
                self.lbl_folder.configure(text=os.path.basename(self.img_folder))
                valid_exts = (".png", ".jpg", ".jpeg")
                self.image_files = sorted(
                    [f for f in os.listdir(self.img_folder) if f.lower().endswith(valid_exts)],
                    key=natural_sort_key,
                )
                self.current_img_idx = 0
                self.show_current_image()
            else:
                self.image_files = []
                self.current_img_idx = 0
                if hasattr(self, "lbl_folder"):
                    self.lbl_folder.configure(
                        text=os.path.basename(self.img_folder) if self.img_folder else "Aucun dossier sélectionné"
                    )
                if hasattr(self, "lbl_preview"):
                    self.lbl_preview.configure(image="", text="Veuillez sélectionner un dossier.")

            s5 = state.get("step5", "")
            if hasattr(self, "obs_textbox"):
                self.obs_textbox.delete("1.0", "end")
                self.obs_textbox.insert("1.0", s5 or "")

            self.data_store["sd"] = self.inp_sd.get()
            self.data_store["prop"] = self.inp_prop.get()
            self.data_store["nat"] = self.inp_nat.get()
            self.data_store["req"] = self.inp_req.get()
            self.data_store["titre"] = self.inp_titre.get()
            self.data_store["cadastre"] = self.inp_cadastre.get().strip()

            messagebox.showinfo("Succès", "Projet chargé avec succès.")
            self.show_step(1)
        except Exception as e:
            logging.error("load_project:\n%s", traceback.format_exc())
            messagebox.showerror("Erreur", f"Fichier de projet invalide ou corrompu:\n{e}")

    def _safe_save_pdf(self, pdf_obj, base_folder, base_filename):
        """Write PDF; if the file is open/locked, try basename_v1.pdf, _v2, …"""
        counter = 1
        final_path = os.path.join(base_folder, f"{base_filename}.pdf")
        while True:
            try:
                if os.path.exists(final_path):
                    with open(final_path, "a"):
                        pass
                pdf_obj.output(final_path)
                return final_path
            except (PermissionError, OSError):
                final_path = os.path.join(base_folder, f"{base_filename}_v{counter}.pdf")
                counter += 1
                if counter > 99:
                    raise

    def _register_wrap(self, widget, extra_margin=48):
        self._responsive_wrap_labels.append((widget, extra_margin))

    def _on_root_configure(self, event):
        if event.widget is not self:
            return
        if self._layout_job is not None:
            try:
                self.after_cancel(self._layout_job)
            except (TclError, ValueError):
                pass
        self._layout_job = self.after(100, self._apply_responsive_layout)

    def _apply_responsive_layout(self):
        self._layout_job = None
        try:
            self.update_idletasks()
        except TclError:
            return

        rw = max(MIN_WIN_W, self.winfo_width())
        for w, margin in self._responsive_wrap_labels:
            try:
                if w.winfo_exists():
                    w.configure(wraplength=max(180, rw - margin))
            except TclError:
                continue

        try:
            cw = max(220, self.step_scroll.winfo_width() - 64)
        except TclError:
            cw = 360

        for name in ("inp_sd", "inp_prop", "inp_nat", "inp_req", "inp_titre", "inp_cadastre"):
            w = getattr(self, name, None)
            if w is not None:
                try:
                    if w.winfo_exists():
                        w.configure(width=min(560, max(160, cw)))
                except TclError:
                    pass

        colw = max(120, min(280, cw // 2 - 24))
        for ent in getattr(self, "ref_entries", {}).values():
            try:
                if ent.winfo_exists():
                    ent.configure(width=colw)
            except TclError:
                pass
        for cmb in getattr(self, "silh_combos", {}).values():
            try:
                if cmb.winfo_exists():
                    cmb.configure(width=colw)
            except TclError:
                pass

        try:
            if hasattr(self, "global_ref_entry") and self.global_ref_entry.winfo_exists():
                self.global_ref_entry.configure(width=min(320, max(140, cw // 2)))
        except TclError:
            pass

        try:
            if hasattr(self, "cmb_point_assign") and self.cmb_point_assign.winfo_exists():
                self.cmb_point_assign.configure(
                    width=min(560, max(300, int(cw * 0.72)))
                )
        except TclError:
            pass

    def _on_preview_holder_configure(self, event):
        if not hasattr(self, "preview_holder") or event.widget is not self.preview_holder:
            return
        if not self.image_files:
            return
        if self._preview_resize_job is not None:
            try:
                self.after_cancel(self._preview_resize_job)
            except (TclError, ValueError):
                pass
        self._preview_resize_job = self.after(150, self._debounced_preview_refresh)

    def _debounced_preview_refresh(self):
        self._preview_resize_job = None
        if self.image_files:
            self.show_current_image()

    def _build_step_progress(self, parent):
        self._progress_card = ctk.CTkFrame(
            parent,
            fg_color=CLR_CARD,
            corner_radius=CORNER_CARD,
            border_width=1,
            border_color=CLR_BORDER,
        )
        self._progress_card.grid(row=0, column=0, sticky="ew", padx=0, pady=0)
        parent.grid_columnconfigure(0, weight=1)

        inner = ctk.CTkFrame(self._progress_card, fg_color="transparent")
        inner.pack(fill="x", padx=16, pady=12)

        self._prog_circles = []
        self._prog_subs = []
        self._prog_segs = []
        titles_short = ["Infos", "HTML", "Réf.", "Images", "Obs."]

        row = ctk.CTkFrame(inner, fg_color="transparent")
        row.pack(fill="x")

        for idx in range(5):
            if idx > 0:
                seg = ctk.CTkFrame(row, height=3, fg_color=CLR_LINE_INACTIVE, corner_radius=2)
                seg.pack(side="left", fill="x", expand=True, padx=4, pady=18)
                self._prog_segs.append(seg)

            cell = ctk.CTkFrame(row, fg_color="transparent")
            cell.pack(side="left")
            num = ctk.CTkLabel(
                cell,
                text=str(idx + 1),
                font=(FONT_FAMILY, 12, "bold"),
                width=32,
                height=32,
                corner_radius=CORNER_PILL,
                fg_color=CLR_LINE_INACTIVE,
                text_color=CLR_MUTED,
            )
            num.pack()
            sub = ctk.CTkLabel(
                cell,
                text=titles_short[idx],
                font=FONT_CAPTION,
                text_color=CLR_MUTED,
                wraplength=72,
            )
            sub.pack(pady=(6, 0))
            self._prog_circles.append(num)
            self._prog_subs.append(sub)

    def _update_step_progress(self, step):
        titles_short = ["Infos", "HTML", "Réf.", "Images", "Obs."]
        for k, seg in enumerate(self._prog_segs):
            if step >= k + 2:
                seg.configure(fg_color=CLR_TEAL)
            else:
                seg.configure(fg_color=CLR_LINE_INACTIVE)

        for i, c in enumerate(self._prog_circles):
            sn = i + 1
            if sn < step:
                c.configure(fg_color=CLR_DONE_SOFT, text_color=CLR_TEAL)
            elif sn == step:
                c.configure(fg_color=CLR_NAVY, text_color="#FFFFFF")
            else:
                c.configure(fg_color=CLR_LINE_INACTIVE, text_color=CLR_MUTED)

        for i, s in enumerate(self._prog_subs):
            sn = i + 1
            if sn == step:
                s.configure(text=titles_short[i], text_color=CLR_TEXT, font=(FONT_FAMILY, 10, "bold"))
            elif sn < step:
                s.configure(text=titles_short[i], text_color=CLR_TEAL, font=FONT_CAPTION)
            else:
                s.configure(text=titles_short[i], text_color=CLR_MUTED, font=FONT_CAPTION)

    def setup_ui(self):
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(2, weight=1)

        self.header_frame = ctk.CTkFrame(self, height=68, fg_color=CLR_NAVY, corner_radius=0)
        self.header_frame.grid(row=0, column=0, sticky="ew")
        self.header_frame.grid_propagate(False)

        head_inner = ctk.CTkFrame(self.header_frame, fg_color="transparent")
        head_inner.pack(fill="both", expand=True, padx=20, pady=12)

        self.lbl_header = ctk.CTkLabel(
            head_inner, text="", font=FONT_TITLE, text_color="#F8FAFC", anchor="w"
        )
        self.lbl_header.pack(side="left", fill="x", expand=True)

        self.btn_theme = ctk.CTkButton(
            head_inner,
            text="☀️" if self.app_config.get("theme") == "Dark" else "🌙",
            width=44,
            fg_color="transparent",
            hover_color=CLR_NAVY_HOVER,
            command=self.toggle_theme,
        )
        self.btn_theme.pack(side="right", padx=(4, 0))

        self.btn_settings = ctk.CTkButton(
            head_inner,
            text="⚙️ Paramètres",
            width=128,
            fg_color=CLR_TEAL,
            hover_color=CLR_TEAL_HOVER,
            command=self.open_settings,
        )
        self.btn_settings.pack(side="right", padx=4)

        self.btn_load = ctk.CTkButton(
            head_inner,
            text="📂 Charger",
            width=100,
            fg_color=CLR_HEADER_LOAD,
            hover_color=CLR_HEADER_LOAD_H,
            command=self.load_project,
        )
        self.btn_load.pack(side="right", padx=4)

        self.btn_save = ctk.CTkButton(
            head_inner,
            text="💾 Sauver",
            width=100,
            fg_color=CLR_HEADER_SAVE,
            hover_color=CLR_HEADER_SAVE_H,
            command=self.save_project,
        )
        self.btn_save.pack(side="right", padx=4)

        self.progress_strip = ctk.CTkFrame(self, fg_color=CLR_APP_BG)
        self.progress_strip.grid(row=1, column=0, sticky="ew", padx=16, pady=(10, 0))
        self.progress_strip.grid_columnconfigure(0, weight=1)
        self._build_step_progress(self.progress_strip)

        self.container = ctk.CTkFrame(self, fg_color=CLR_APP_BG)
        self.container.grid(row=2, column=0, sticky="nsew", padx=16, pady=8)
        self.container.grid_columnconfigure(0, weight=1)
        self.container.grid_rowconfigure(0, weight=1)

        self.step_scroll = ctk.CTkScrollableFrame(
            self.container,
            fg_color=CLR_APP_BG,
            corner_radius=0,
            border_width=0,
        )
        self.step_scroll.grid(row=0, column=0, sticky="nsew")
        self.step_scroll.grid_columnconfigure(0, weight=1)

        self.footer_frame = ctk.CTkFrame(self, fg_color=CLR_APP_BG)
        self.footer_frame.grid(row=3, column=0, sticky="ew", padx=16, pady=(0, 12))
        self.footer_frame.grid_columnconfigure(0, weight=1)

        foot_inner = ctk.CTkFrame(
            self.footer_frame,
            fg_color=CLR_CARD,
            corner_radius=CORNER_CARD,
            border_width=1,
            border_color=CLR_BORDER,
        )
        foot_inner.grid(row=0, column=0, sticky="ew", padx=0, pady=0)
        foot_inner.grid_columnconfigure(0, weight=1)

        btn_row = ctk.CTkFrame(foot_inner, fg_color="transparent")
        btn_row.grid(row=0, column=0, sticky="ew", padx=18, pady=12)
        btn_row.grid_columnconfigure(0, weight=1)

        self.btn_prev = ctk.CTkButton(
            btn_row,
            text="←  Précédent",
            command=self.prev_step,
            height=BTN_HEIGHT,
            corner_radius=CORNER_CTRL,
            font=FONT_BODY,
            fg_color=CLR_CARD,
            text_color=CLR_TEXT,
            border_width=1,
            border_color=CLR_BORDER,
            hover_color=CLR_PREV_HOVER,
        )
        self.btn_next = ctk.CTkButton(
            btn_row,
            text="Suivant  →",
            command=self.next_step,
            height=BTN_HEIGHT,
            corner_radius=CORNER_CTRL,
            font=(FONT_FAMILY, 13, "bold"),
            fg_color=CLR_NAVY,
            hover_color=CLR_NAVY_HOVER,
            text_color="#FFFFFF",
            border_width=0,
        )
        self.btn_finish = ctk.CTkButton(
            btn_row,
            text="Générer le dossier",
            command=self.finish_wizard,
            height=BTN_HEIGHT,
            corner_radius=CORNER_CTRL,
            font=(FONT_FAMILY, 14, "bold"),
            fg_color=CLR_SUCCESS_BTN,
            hover_color=CLR_SUCCESS_BTN_H,
            text_color="#FFFFFF",
        )

        self.frames = {
            1: self.create_step_1_infos(),
            2: self.create_step_2_html(),
            3: self.create_step_3_ref_silh(),
            4: self.create_step_4_images_gallery(),
            5: self.create_step_5_observations(),
        }

    def create_step_1_infos(self):
        frame = ctk.CTkFrame(self.step_scroll, fg_color="transparent")
        card = ctk.CTkFrame(
            frame,
            fg_color=CLR_CARD,
            corner_radius=CORNER_CARD,
            border_width=1,
            border_color=CLR_BORDER,
        )
        card.pack(fill="x", expand=True, pady=6, padx=2)
        card.grid_columnconfigure(0, weight=1)

        title_bar = ctk.CTkFrame(card, fg_color="transparent")
        title_bar.grid(row=0, column=0, sticky="ew", padx=PAD_PAGE_X, pady=(PAD_PAGE_Y, 6))
        title_bar.grid_columnconfigure(0, weight=1)
        ctk.CTkLabel(
            title_bar, text="Informations générales", font=FONT_HEADING, text_color=CLR_TEXT
        ).grid(row=0, column=0, sticky="w")
        hint = ctk.CTkLabel(
            title_bar,
            text="Saisissez les métadonnées du dossier. Les champs SD et Propriété sont obligatoires (*).",
            font=FONT_SMALL,
            text_color=CLR_MUTED,
            wraplength=640,
            justify="left",
        )
        hint.grid(row=1, column=0, sticky="w", pady=(6, 0))
        self._register_wrap(hint, 56)

        grid_frame = ctk.CTkFrame(card, fg_color="transparent")
        grid_frame.grid(row=1, column=0, sticky="ew", padx=PAD_PAGE_X, pady=(4, PAD_PAGE_Y))
        grid_frame.grid_columnconfigure(0, weight=1)

        entry_opts = dict(
            height=ENTRY_HEIGHT,
            corner_radius=CORNER_CTRL,
            font=FONT_BODY,
            border_color=CLR_BORDER,
            fg_color=CLR_INPUT_BG,
            text_color=CLR_TEXT,
            width=320,
        )

        rows = [
            ("Numéro de SD * :", "inp_sd", ""),
            ("Propriété dite * :", "inp_prop", ""),
            ("Nature de l'affaire :", "inp_nat", self.app_config["def_nature"]),
            ("Réquisition N° :", "inp_req", ""),
            ("Titre :", "inp_titre", ""),
            ("Service du Cadastre :", "inp_cadastre", self.app_config["def_cadastre"]),
        ]

        for r, (label, attr, default) in enumerate(rows):
            wrap = ctk.CTkFrame(grid_frame, fg_color=CLR_WRAP_PANEL, corner_radius=CORNER_CTRL)
            wrap.grid(row=r, column=0, sticky="ew", pady=8, padx=0)
            wrap.grid_columnconfigure(1, weight=1)

            ctk.CTkLabel(wrap, text=label, font=FONT_LABEL, text_color=CLR_TEXT).grid(
                row=0, column=0, padx=(14, 10), pady=12, sticky="e"
            )
            entry = ctk.CTkEntry(wrap, **entry_opts)
            entry.grid(row=0, column=1, padx=(0, 14), pady=12, sticky="ew")
            if default:
                entry.insert(0, default)
            setattr(self, attr, entry)

        return frame

    def create_step_2_html(self):
        frame = ctk.CTkFrame(self.step_scroll, fg_color="transparent")
        card = ctk.CTkFrame(
            frame,
            fg_color=CLR_CARD,
            corner_radius=CORNER_CARD,
            border_width=1,
            border_color=CLR_BORDER,
        )
        card.pack(fill="x", expand=True, pady=6, padx=2)

        head = ctk.CTkFrame(card, fg_color="transparent")
        head.pack(fill="x", padx=PAD_PAGE_X, pady=(PAD_PAGE_Y, 10))
        ctk.CTkLabel(
            head, text="Import des déterminations TBC", font=FONT_HEADING, text_color=CLR_TEXT
        ).pack(anchor="w")
        h2 = ctk.CTkLabel(
            head,
            text="Associez un fichier HTML exporté depuis Trimble Business Center à chaque type de détermination.",
            font=FONT_SMALL,
            text_color=CLR_MUTED,
            wraplength=640,
            justify="left",
        )
        h2.pack(anchor="w", pady=(6, 0))
        self._register_wrap(h2, 56)

        body = ctk.CTkFrame(card, fg_color="transparent")
        body.pack(fill="x", expand=True, padx=PAD_PAGE_X, pady=(0, PAD_PAGE_Y))

        for det_type in self.html_vars.keys():
            row = ctk.CTkFrame(body, fg_color=CLR_WRAP_PANEL, corner_radius=CORNER_CTRL)
            row.pack(fill="x", pady=10)
            inner = ctk.CTkFrame(row, fg_color="transparent")
            inner.pack(fill="x", padx=14, pady=12)
            inner.grid_columnconfigure(1, weight=1)

            ctk.CTkLabel(
                inner, text=det_type, font=FONT_LABEL, text_color=CLR_TEXT, anchor="w"
            ).grid(row=0, column=0, sticky="nw", padx=(0, 10), pady=2)
            btn = ctk.CTkButton(
                inner,
                text="Parcourir…",
                height=BTN_HEIGHT - 2,
                corner_radius=CORNER_CTRL,
                font=FONT_BODY,
                fg_color=CLR_TEAL,
                hover_color=CLR_TEAL_HOVER,
                text_color="#FFFFFF",
                command=lambda d=det_type: self.browse_html(d),
            )
            btn.grid(row=0, column=1, sticky="w", pady=2)
            lbl_file = ctk.CTkLabel(
                inner,
                textvariable=self.html_vars[det_type],
                text_color=CLR_TEAL,
                font=FONT_SMALL,
                anchor="w",
                wraplength=400,
                justify="left",
            )
            lbl_file.grid(row=1, column=0, columnspan=2, sticky="ew", pady=(8, 0))
            self._register_wrap(lbl_file, 80)

        return frame

    def browse_html(self, det_type):
        filepath = filedialog.askopenfilename(filetypes=[("HTML files", "*.html;*.htm")])
        if filepath:
            self.html_vars[det_type].set(filepath)

    def create_step_3_ref_silh(self):
        frame = ctk.CTkFrame(self.step_scroll, fg_color="transparent")
        card = ctk.CTkFrame(
            frame,
            fg_color=CLR_CARD,
            corner_radius=CORNER_CARD,
            border_width=1,
            border_color=CLR_BORDER,
        )
        card.pack(fill="both", expand=True, pady=6, padx=2)
        card.grid_rowconfigure(2, weight=1)
        card.grid_columnconfigure(0, weight=1)

        head = ctk.CTkFrame(card, fg_color="transparent")
        head.grid(row=0, column=0, sticky="ew", padx=PAD_PAGE_X, pady=(PAD_PAGE_Y, 6))
        ctk.CTkLabel(
            head, text="Références et silhouettes par point", font=FONT_HEADING, text_color=CLR_TEXT
        ).pack(anchor="w")
        h3 = ctk.CTkLabel(
            head,
            text="Affinez la référence signalétique et la silhouette pour chaque point détecté dans les HTML.",
            font=FONT_SMALL,
            text_color=CLR_MUTED,
            wraplength=640,
            justify="left",
        )
        h3.pack(anchor="w", pady=(6, 0))
        self._register_wrap(h3, 56)

        global_frame = ctk.CTkFrame(
            card,
            fg_color=CLR_GLOBAL_PANEL,
            corner_radius=CORNER_CTRL,
            border_width=1,
            border_color=CLR_GLOBAL_BORDER,
        )
        global_frame.grid(row=1, column=0, sticky="ew", padx=PAD_PAGE_X, pady=(6, 8))
        global_frame.grid_columnconfigure(0, weight=1)

        gf_inner = ctk.CTkFrame(global_frame, fg_color="transparent")
        gf_inner.pack(fill="x", padx=14, pady=12)
        gf_inner.grid_columnconfigure(2, weight=1)

        ctk.CTkLabel(gf_inner, text="Référence globale", font=FONT_LABEL, text_color=CLR_TEXT).grid(
            row=0, column=0, sticky="w", padx=(0, 8)
        )
        self.global_ref_entry = ctk.CTkEntry(
            gf_inner,
            height=ENTRY_HEIGHT,
            corner_radius=CORNER_CTRL,
            font=FONT_BODY,
            border_color=CLR_BORDER,
            fg_color=CLR_INPUT_BG,
            text_color=CLR_TEXT,
            width=200,
        )
        self.global_ref_entry.grid(row=0, column=1, sticky="ew", padx=(0, 8))
        btn_apply_all = ctk.CTkButton(
            gf_inner,
            text="Appliquer à tous",
            fg_color=CLR_NAVY,
            hover_color=CLR_NAVY_HOVER,
            height=BTN_HEIGHT - 2,
            corner_radius=CORNER_CTRL,
            font=(FONT_FAMILY, 12, "bold"),
            text_color="#FFFFFF",
            command=self.apply_global_ref,
        )
        btn_apply_all.grid(row=0, column=2, sticky="e")

        self.ref_silh_scroll = ctk.CTkScrollableFrame(
            card,
            fg_color=CLR_INPUT_BG,
            corner_radius=CORNER_CTRL,
            border_width=1,
            border_color=CLR_BORDER,
            height=220,
        )
        self.ref_silh_scroll.grid(row=2, column=0, sticky="nsew", padx=PAD_PAGE_X, pady=(0, PAD_PAGE_Y))
        self.ref_entries = {}
        self.silh_combos = {}
        return frame

    def build_step_3_dynamic(self):
        for widget in self.ref_silh_scroll.winfo_children():
            widget.destroy()
        sd_val = self.data_store['sd']
        default_ref = f"SD{sd_val}GPS" if sd_val else "SD GPS"
        self.global_ref_entry.delete(0, "end")
        self.global_ref_entry.insert(0, default_ref)

        hdr = ctk.CTkFrame(self.ref_silh_scroll, fg_color="transparent")
        hdr.pack(fill="x", pady=(2, 8), padx=6)
        ctk.CTkLabel(hdr, text="Point", font=FONT_LABEL, text_color=CLR_TEXT, anchor="w").pack(
            side="left", padx=4, expand=True, fill="x"
        )
        ctk.CTkLabel(hdr, text="Référence", font=FONT_LABEL, text_color=CLR_TEXT, anchor="w").pack(
            side="left", padx=4, expand=True, fill="x"
        )
        ctk.CTkLabel(hdr, text="Silhouette", font=FONT_LABEL, text_color=CLR_TEXT, anchor="w").pack(
            side="left", padx=4, expand=True, fill="x"
        )

        opts = ["", "BORN GPS", "P.F", "CROIX GRAVE", "Borne", "BB", "CF"]
        self.ref_entries.clear()
        self.silh_combos.clear()

        for pt in self.data_store["unique_pts"]:
            if pt not in self.data_store["config"]:
                self.data_store["config"][pt] = {"ref": default_ref, "silh": "", "img": ""}

        for pt in self.data_store["unique_pts"]:
            row = ctk.CTkFrame(
                self.ref_silh_scroll,
                fg_color=CLR_CARD,
                corner_radius=CORNER_CTRL,
                border_width=1,
                border_color=CLR_BORDER,
            )
            row.pack(fill="x", pady=5, padx=4)
            inner = ctk.CTkFrame(row, fg_color="transparent")
            inner.pack(fill="x", padx=10, pady=8)
            inner.grid_columnconfigure(0, weight=1)
            inner.grid_columnconfigure(1, weight=1)
            inner.grid_columnconfigure(2, weight=1)

            ctk.CTkLabel(inner, text=pt, font=FONT_BODY, text_color=CLR_MUTED, anchor="w").grid(
                row=0, column=0, padx=2, sticky="ew"
            )
            ent = ctk.CTkEntry(
                inner,
                height=ENTRY_HEIGHT - 2,
                corner_radius=CORNER_CTRL,
                font=FONT_BODY,
                border_color=CLR_BORDER,
                fg_color=CLR_INPUT_BG,
                text_color=CLR_TEXT,
                width=160,
            )
            ent.insert(0, self.data_store['config'][pt]['ref'])
            ent.grid(row=0, column=1, padx=4, sticky="ew")
            self.ref_entries[pt] = ent
            cmb = ctk.CTkComboBox(
                inner,
                values=opts,
                height=ENTRY_HEIGHT - 2,
                corner_radius=CORNER_CTRL,
                font=FONT_BODY,
                border_color=CLR_BORDER,
                fg_color=CLR_INPUT_BG,
                text_color=CLR_TEXT,
                button_color=CLR_TEAL,
                button_hover_color=CLR_TEAL_HOVER,
                dropdown_fg_color=CLR_CARD,
                dropdown_hover_color=CLR_DROPDOWN_HOVER,
                width=160,
            )
            silh_val = self.data_store["config"][pt].get("silh", "")
            if silh_val in opts:
                cmb.set(silh_val)
            elif silh_val:
                cmb.configure(values=[silh_val] + [o for o in opts if o != silh_val])
                cmb.set(silh_val)
            else:
                cmb.set("")
            cmb.grid(row=0, column=2, padx=2, sticky="ew")
            self.silh_combos[pt] = cmb

        self.after(50, self._apply_responsive_layout)

    def apply_global_ref(self):
        global_val = self.global_ref_entry.get()
        for ent in self.ref_entries.values():
            ent.delete(0, "end")
            ent.insert(0, global_val)

    def create_step_4_images_gallery(self):
        frame = ctk.CTkFrame(self.step_scroll, fg_color="transparent")

        # Header / Folder selection
        top = ctk.CTkFrame(frame, fg_color="transparent")
        top.pack(fill="x", pady=5)
        btn_folder = ctk.CTkButton(top, text="Dossier des Images", command=self.load_gallery_folder)
        btn_folder.pack(side="left", padx=10)
        self.lbl_folder = ctk.CTkLabel(
            top, text="Aucun dossier sélectionné", font=FONT_BODY, text_color=CLR_TEXT
        )
        self.lbl_folder.pack(side="left", padx=10)
        self.lbl_img_name = ctk.CTkLabel(
            top, text="", font=("Segoe UI", 16, "bold"), text_color=CLR_IMG_ACCENT
        )
        self.lbl_img_name.pack(side="right", padx=20)

        # Immersive Image Area (takes all middle space)
        self.gallery_frame = ctk.CTkFrame(frame, fg_color="transparent")
        self.gallery_frame.pack(fill="both", expand=True, padx=10, pady=10)

        self.lbl_preview = ctk.CTkLabel(
            self.gallery_frame,
            text="Veuillez sélectionner un dossier.",
            fg_color="transparent",
            text_color=CLR_TEXT,
            font=FONT_BODY,
        )
        self.lbl_preview.pack(expand=True) # Centers the huge image perfectly

        # Bottom Minimalist Controls
        controls_frame = ctk.CTkFrame(frame, fg_color="transparent")
        controls_frame.pack(fill="x", side="bottom", pady=20)

        # Center dock inside controls frame
        center_dock = ctk.CTkFrame(controls_frame, fg_color="transparent")
        center_dock.pack(expand=True)

        self.btn_prev_img = ctk.CTkButton(center_dock, text="< Précédent", width=120, height=45, command=self.prev_image, state="disabled")
        self.btn_prev_img.pack(side="left", padx=15)

        self.cmb_point_assign = ctk.CTkComboBox(
            center_dock,
            values=[""],
            width=350,
            height=45,
            font=("Segoe UI", 16, "bold"),
            command=self.assign_point_to_image,
            fg_color=CLR_INPUT_BG,
            text_color=CLR_TEXT,
            border_color=CLR_BORDER,
            button_color=CLR_TEAL,
            button_hover_color=CLR_TEAL_HOVER,
            dropdown_fg_color=CLR_CARD,
            dropdown_hover_color=CLR_DROPDOWN_HOVER,
        )
        self.cmb_point_assign.pack(side="left", padx=15)

        self.btn_next_img = ctk.CTkButton(center_dock, text="Suivant >", width=120, height=45, command=self.next_image, state="disabled")
        self.btn_next_img.pack(side="right", padx=15)

        return frame

    def create_step_5_observations(self):
        frame = ctk.CTkFrame(self.step_scroll, fg_color="transparent")
        card = ctk.CTkFrame(
            frame,
            fg_color=CLR_CARD,
            corner_radius=CORNER_CARD,
            border_width=1,
            border_color=CLR_BORDER,
        )
        card.pack(fill="x", expand=True, pady=6, padx=2)
        card.grid_rowconfigure(1, weight=1)
        card.grid_columnconfigure(0, weight=1)

        title_frame = ctk.CTkFrame(card, fg_color="transparent")
        title_frame.grid(row=0, column=0, sticky="ew", padx=PAD_PAGE_X, pady=(PAD_PAGE_Y, 8))
        ctk.CTkLabel(
            title_frame, text="Rapport d'observations GPS", font=FONT_HEADING, text_color=CLR_TEXT
        ).pack(anchor="w")
        h5 = ctk.CTkLabel(
            title_frame,
            text="Collez les données brutes exportées depuis Trimble Business Center (TBC). Vous pourrez les analyser avant la génération du PDF.",
            font=FONT_SMALL,
            text_color=CLR_MUTED,
            wraplength=640,
            justify="left",
        )
        h5.pack(anchor="w", pady=(6, 0))
        self._register_wrap(h5, 56)

        text_frame = ctk.CTkFrame(card, fg_color="transparent")
        text_frame.grid(row=1, column=0, sticky="nsew", padx=PAD_PAGE_X, pady=(0, 6))
        text_frame.grid_rowconfigure(0, weight=1)
        text_frame.grid_columnconfigure(0, weight=1)
        text_frame.configure(height=200)
        text_frame.grid_propagate(False)

        self.obs_textbox = ctk.CTkTextbox(
            text_frame,
            font=FONT_MONO,
            corner_radius=CORNER_CTRL,
            border_width=1,
            border_color=CLR_BORDER,
            fg_color=CLR_INPUT_BG,
            text_color=CLR_TEXT,
        )
        self.obs_textbox.grid(row=0, column=0, sticky="nsew", padx=2, pady=2)

        buttons_frame = ctk.CTkFrame(card, fg_color="transparent")
        buttons_frame.grid(row=2, column=0, sticky="ew", padx=PAD_PAGE_X, pady=(0, 6))

        btn_parse = ctk.CTkButton(
            buttons_frame,
            text="Analyser les données",
            fg_color=CLR_INFO_BTN,
            hover_color=CLR_INFO_BTN_H,
            command=self.parse_observations_data,
            height=BTN_HEIGHT - 2,
            corner_radius=CORNER_CTRL,
            font=(FONT_FAMILY, 12, "bold"),
            text_color="#FFFFFF",
        )
        btn_parse.pack(side="left", padx=(0, 8))

        btn_clear = ctk.CTkButton(
            buttons_frame,
            text="Effacer",
            fg_color=CLR_DANGER_BTN,
            hover_color=CLR_DANGER_BTN_H,
            command=lambda: self.obs_textbox.delete("1.0", "end"),
            height=BTN_HEIGHT - 2,
            corner_radius=CORNER_CTRL,
            font=FONT_BODY,
            text_color="#FFFFFF",
        )
        btn_clear.pack(side="left", padx=6)

        btn_paste = ctk.CTkButton(
            buttons_frame,
            text="Coller",
            fg_color=CLR_SUCCESS_BTN,
            hover_color=CLR_SUCCESS_BTN_H,
            command=self.paste_observations,
            height=BTN_HEIGHT - 2,
            corner_radius=CORNER_CTRL,
            font=FONT_BODY,
            text_color="#FFFFFF",
        )
        btn_paste.pack(side="left", padx=6)

        self.obs_status_label = ctk.CTkLabel(
            card,
            text="Prêt à recevoir les données…",
            font=FONT_SMALL,
            text_color=CLR_MUTED,
            anchor="w",
        )
        self.obs_status_label.grid(row=3, column=0, sticky="ew", padx=PAD_PAGE_X, pady=(2, PAD_PAGE_Y))
        return frame

    def paste_observations(self):
        try:
            self.obs_textbox.event_generate("<<Paste>>")
        except TclError:
            pass

    def parse_observations_data(self):
        raw_text = self.obs_textbox.get("1.0", "end-1c")
        if not raw_text.strip():
            messagebox.showwarning("Avertissement", "Veuillez coller des données TBC avant d'analyser.")
            return
        try:
            parsed_data = parse_observation_text(raw_text)
            if parsed_data:
                self.data_store['observations'] = parsed_data
                self.obs_status_label.configure(
                    text=f"[{len(parsed_data)}] observation(s) analysée(s)", text_color="#28a745"
                )
                messagebox.showinfo("Succès", f"Observations analysées avec succès.")
            else:
                self.obs_status_label.configure(text="Aucune observation valide trouvée", text_color="#dc3545")
                messagebox.showwarning("Avertissement", "Aucune observation n'a été trouvée.")
        except Exception as e:
            logging.error("Parse Observations Error:\n%s", traceback.format_exc())
            self.obs_status_label.configure(text=f"Erreur d'analyse: {str(e)}", text_color="#dc3545")
            messagebox.showerror("Erreur", f"Une erreur est survenue :\n{str(e)}")

    def load_gallery_folder(self):
        folder = filedialog.askdirectory()
        if not folder:
            return
        if not os.path.exists(folder):
            messagebox.showerror("Erreur", "Le dossier sélectionné n'existe plus.")
            return

        self.img_folder = folder
        self.lbl_folder.configure(text=os.path.basename(folder))
        valid_exts = (".png", ".jpg", ".jpeg")
        try:
            self.image_files = sorted(
                [f for f in os.listdir(folder) if f.lower().endswith(valid_exts)],
                key=natural_sort_key,
            )
        except OSError as e:
            logging.error("Load Gallery Error:\n%s", traceback.format_exc())
            messagebox.showerror("Erreur", f"Impossible de lire le dossier :\n{e}")
            return
        if not self.image_files:
            messagebox.showwarning("Vide", "Aucune image trouvée dans ce dossier.")
            return

        self.image_to_point = {img: "" for img in self.image_files}
        assigned_pts = set()
        for img in self.image_files:
            img_base = os.path.splitext(img)[0].upper()
            for pt in self.data_store['unique_pts']:
                if pt.upper() == img_base and pt not in assigned_pts:
                    self.image_to_point[img] = pt
                    assigned_pts.add(pt)
                    break
        self.current_img_idx = 0
        self.show_current_image()

    def update_combobox_options(self):
        if not self.image_files:
            return
        current_img = self.image_files[self.current_img_idx]
        current_pt = self.image_to_point.get(current_img, "")
        assigned_pts = set(val for val in self.image_to_point.values() if val != "")
        options = [""]
        for pt in self.data_store['unique_pts']:
            if pt not in assigned_pts or pt == current_pt:
                options.append(pt)
        self.cmb_point_assign.configure(values=options)
        self.cmb_point_assign.set(current_pt)

    def show_current_image(self):
        if not self.image_files:
            return
        img_name = self.image_files[self.current_img_idx]
        img_path = os.path.join(self.img_folder, img_name)
        if not os.path.exists(img_path):
            self.lbl_preview.configure(image="", text="Image introuvable (supprimée?)")
            return

        self.lbl_img_name.configure(text=f"Image {self.current_img_idx + 1} / {len(self.image_files)}  -  [{img_name}]")
        try:
            img = Image.open(img_path)
            max_size = (900, 550)
            img.thumbnail(max_size, Image.Resampling.LANCZOS)
            ctk_img = ctk.CTkImage(light_image=img, dark_image=img, size=img.size)
            self._gallery_ctk_image = ctk_img
            self.lbl_preview.configure(image=ctk_img, text="")
        except Exception:
            self.lbl_preview.configure(image="", text="Erreur d'affichage")

        self.update_combobox_options()
        self.btn_prev_img.configure(state="normal" if self.current_img_idx > 0 else "disabled")
        self.btn_next_img.configure(state="normal" if self.current_img_idx < len(self.image_files) - 1 else "disabled")

    def assign_point_to_image(self, selected_val):
        if not self.image_files:
            return
        img_name = self.image_files[self.current_img_idx]
        self.image_to_point[img_name] = selected_val
        self.update_combobox_options()

    def prev_image(self):
        if self.current_img_idx > 0:
            self.current_img_idx -= 1
            self.show_current_image()

    def next_image(self):
        if self.current_img_idx < len(self.image_files) - 1:
            self.current_img_idx += 1
            self.show_current_image()

    def show_step(self, step):
        try:
            if step == 2 and self.current_step == 1:
                self.data_store['sd'] = self.inp_sd.get()
                self.data_store['prop'] = self.inp_prop.get()
                self.data_store['nat'] = self.inp_nat.get()
                self.data_store['req'] = self.inp_req.get()
                self.data_store['titre'] = self.inp_titre.get()
                self.data_store['cadastre'] = self.inp_cadastre.get().strip()

            if step == 3 and self.current_step == 2:
                self.data_store['determinations'] = {}
                unique_pts_set = set()
                for det_type, path_var in self.html_vars.items():
                    if det_type == "Fermeture de boucle":
                        continue
                    filepath = path_var.get()
                    if filepath and os.path.exists(filepath):
                        data, _ = TBCParser.extract_coordinates(filepath)
                        if data:
                            self.data_store['determinations'][det_type] = data
                            for row in data:
                                if row[0].strip():
                                    unique_pts_set.add(row[0].strip())
                                if row[1].strip():
                                    unique_pts_set.add(row[1].strip())
                if not self.data_store['determinations']:
                    messagebox.showerror("Erreur", "Veuillez charger au moins un fichier HTML pour continuer.")
                    return
                self.data_store['unique_pts'] = sorted(list(unique_pts_set))
                self.build_step_3_dynamic()

            if step == 4 and self.current_step == 3:
                for pt in self.data_store['unique_pts']:
                    self.data_store['config'][pt]['ref'] = self.ref_entries[pt].get()
                    self.data_store['config'][pt]['silh'] = self.silh_combos[pt].get()

            for f in self.frames.values():
                f.pack_forget()
            self.frames[step].pack(fill="x", expand=True, padx=4, pady=4)
            self.current_step = step

            titles = {
                1: "Étape 1 · Informations générales du dossier",
                2: "Étape 2 · Importation des fichiers HTML (TBC)",
                3: "Étape 3 · Références et silhouettes par point",
                4: "Étape 4 · Galerie des images (fiches signalétiques)",
                5: "Étape 5 · Rapport d'observations GPS",
            }
            self.lbl_header.configure(text=titles[step])

            if step > 1:
                self.btn_prev.grid(row=0, column=0, sticky="w", padx=(0, 8))
            else:
                self.btn_prev.grid_remove()
            if step < 5:
                self.btn_next.grid(row=0, column=1, sticky="e")
                self.btn_finish.grid_remove()
            else:
                self.btn_next.grid_remove()
                self.btn_finish.grid(row=0, column=1, sticky="e")

            self._update_step_progress(step)
            self.after(50, self._apply_responsive_layout)
        except Exception:
            logging.error("Navigation Error:\n%s", traceback.format_exc())
            messagebox.showerror("Erreur Critique", "Problème lors du changement d'étape.")

    def prev_step(self):
        self.show_step(self.current_step - 1)

    def next_step(self):
        if self.current_step == 1:
            if not self.inp_sd.get().strip() or not self.inp_prop.get().strip():
                messagebox.showerror(
                    "Validation",
                    "Veuillez remplir les champs obligatoires (*) :\n- Numéro de SD\n- Propriété dite",
                )
                return
        self.show_step(self.current_step + 1)

    def finish_wizard(self):
        try:
            if not self.inp_sd.get().strip() or not self.inp_prop.get().strip():
                messagebox.showerror(
                    "Validation",
                    "Impossible de générer le dossier : SD et Propriété sont obligatoires.\n"
                    "Revenez à l'étape 1 pour compléter les champs (*).",
                )
                return

            for pt in self.data_store['unique_pts']:
                self.data_store['config'][pt]['img'] = ""
            if hasattr(self, "image_to_point"):
                for img_name, pt in self.image_to_point.items():
                    if pt:
                        self.data_store['config'][pt]['img'] = os.path.join(self.img_folder, img_name)

            req = sanitize_filename(self.data_store['req'])
            titre = sanitize_filename(self.data_store['titre'])
            folder_name = "Dossier_ANCFCC"
            if req and titre:
                folder_name = f"Dossier_Req_{req}_Titre_{titre}"
            elif req:
                folder_name = f"Dossier_Req_{req}"
            elif titre:
                folder_name = f"Dossier_Titre_{titre}"

            messagebox.showinfo("Dossier de sortie", f"Où voulez-vous créer le dossier final : '{folder_name}' ?")
            base_dir = filedialog.askdirectory(title="Choisir l'emplacement")
            if not base_dir:
                return

            final_folder = os.path.join(base_dir, folder_name)
            try:
                os.makedirs(final_folder, exist_ok=True)
            except OSError as e:
                messagebox.showerror("Erreur", f"Impossible de créer le dossier :\n{e}")
                return

            auto_backup_basename = f"Sauvegarde_{folder_name}.gpstbc"
            auto_backup_path = os.path.join(final_folder, auto_backup_basename)
            try:
                state = self._build_project_state_dict()
                with open(auto_backup_path, "w", encoding="utf-8") as f:
                    json.dump(state, f, indent=2, ensure_ascii=False)
            except Exception as e:
                logging.error("finish_wizard auto-backup:\n%s", traceback.format_exc())
                messagebox.showerror(
                    "Erreur",
                    f"Impossible d'enregistrer la sauvegarde automatique du projet :\n{e}",
                )
                return

            obs_snapshot = self.obs_textbox.get("1.0", "end-1c").strip()
            fermeture_path_snapshot = self.html_vars.get("Fermeture de boucle", ctk.StringVar()).get()

            determinations_copy = self.data_store["determinations"].copy()
            config_copy = copy.deepcopy(self.data_store["config"])

            self.loading_window = ctk.CTkToplevel(self)
            self.loading_window.title("Traitement en cours...")
            self.loading_window.geometry("420x160")
            self.loading_window.minsize(360, 140)
            self.loading_window.configure(fg_color=CLR_APP_BG)
            self.loading_window.transient(self)
            self.loading_window.grab_set()
            lw_card = ctk.CTkFrame(
                self.loading_window,
                fg_color=CLR_CARD,
                corner_radius=CORNER_CARD,
                border_width=1,
                border_color=CLR_BORDER,
            )
            lw_card.pack(fill="both", expand=True, padx=16, pady=16)
            ctk.CTkLabel(
                lw_card,
                text="Création des PDF…\nVeuillez patienter.",
                font=FONT_HEADING,
                text_color=CLR_TEXT,
                justify="center",
            ).pack(pady=(22, 12))
            self.progressbar = ctk.CTkProgressBar(
                lw_card,
                mode="indeterminate",
                height=12,
                corner_radius=6,
                progress_color=CLR_TEAL,
                fg_color=CLR_LINE_INACTIVE,
            )
            self.progressbar.pack(fill="x", padx=20, pady=(0, 22))
            self.progressbar.start()
            self.update()

            threading.Thread(
                target=self.execute_pdf_generation_thread,
                args=(
                    final_folder,
                    obs_snapshot,
                    fermeture_path_snapshot,
                    auto_backup_basename,
                    determinations_copy,
                    config_copy,
                ),
                daemon=True,
            ).start()
        except Exception as e:
            logging.error("Wizard Init Error:\n%s", traceback.format_exc())
            messagebox.showerror("Erreur", f"Impossible d'initialiser la génération: {str(e)}")

    def execute_pdf_generation_thread(
        self,
        final_folder,
        obs_text,
        fermeture_path,
        auto_backup_basename=None,
        determinations_copy=None,
        config_copy=None,
    ):
        try:
            if not os.path.exists(final_folder):
                raise FileNotFoundError("Le dossier de destination n'existe plus.")

            determinations = (
                determinations_copy
                if determinations_copy is not None
                else self.data_store["determinations"]
            )
            determinations = {k: list(v) for k, v in determinations.items()}
            config = config_copy if config_copy is not None else self.data_store["config"]

            sd_val, prop_val, nat_val, req_val, titre_val, cad_val = (
                self.data_store['sd'],
                self.data_store['prop'],
                self.data_store['nat'],
                self.data_store['req'],
                self.data_store['titre'],
                self.data_store['cadastre'],
            )

            msgs = []
            if auto_backup_basename:
                msgs.append(f"- {auto_backup_basename}")

            for det_type, data in list(determinations.items()):
                det_filename = sanitize_filename(det_type).replace(" ", "_")

                pdf_global = ANCFCC_PDF(det_type, sd_val, prop_val, nat_val, req_val, titre_val, cad_val)
                pdf_global.add_page()
                pdf_global.create_table(data)
                saved_global = self._safe_save_pdf(pdf_global, final_folder, f"Rapport_Global_{det_filename}")
                msgs.append(f"- {os.path.basename(saved_global)}")

                if det_type == "Coord. définitives":
                    data_anciens, data_nouveaux = [], []
                    for row in list(data):
                        if row[0].strip() != "":
                            pt = row[0].strip()
                            data_anciens.append(
                                [
                                    pt,
                                    row[2],
                                    row[3],
                                    config[pt]['ref'],
                                    config[pt]['silh'],
                                    config[pt]['img'],
                                ]
                            )
                        if row[1].strip() != "":
                            pt = row[1].strip()
                            data_nouveaux.append(
                                [
                                    pt,
                                    row[2],
                                    row[3],
                                    config[pt]['ref'],
                                    config[pt]['silh'],
                                    config[pt]['img'],
                                ]
                            )

                    if data_anciens:
                        pdf_anc = FICHE_SIGNALETIQUE_PDF(
                            "DEF_ANCIENS", sd_val, prop_val, nat_val, req_val, titre_val, cad_val
                        )
                        pdf_anc.add_page()
                        pdf_anc.create_table_and_fiches(data_anciens)
                        saved_anc = self._safe_save_pdf(pdf_anc, final_folder, f"Rapport_Anciens_{det_filename}")
                        msgs.append(f"- {os.path.basename(saved_anc)}")

                    if data_nouveaux:
                        pdf_nouv = FICHE_SIGNALETIQUE_PDF(
                            "DEF_NOUVEAUX", sd_val, prop_val, nat_val, req_val, titre_val, cad_val
                        )
                        pdf_nouv.add_page()
                        pdf_nouv.create_table_and_fiches(data_nouveaux)
                        saved_nouv = self._safe_save_pdf(pdf_nouv, final_folder, f"Rapport_Nouveaux_{det_filename}")
                        msgs.append(f"- {os.path.basename(saved_nouv)}")

            if obs_text:
                obs_data = parse_observation_text(obs_text)
                if obs_data:
                    pdf_obs = OBSERVATION_PDF(sd_val, prop_val, nat_val, req_val, titre_val, cad_val)
                    pdf_obs.add_page()
                    pdf_obs.create_table(obs_data)
                    saved_obs = self._safe_save_pdf(pdf_obs, final_folder, "RAPPORT_OBSERVATIONS")
                    msgs.append(f"- {os.path.basename(saved_obs)}")

            if fermeture_path and os.path.exists(fermeture_path):
                parsed = TBCParserFermeture.extract_fermeture_boucle(fermeture_path)
                if parsed.get("recap_info") or parsed.get("recap_table") or parsed.get("loops"):
                    pdf_ferm = FERMETURE_PDF(sd_val, prop_val, nat_val, req_val, titre_val, cad_val)
                    pdf_ferm.add_page()
                    pdf_ferm.create_table(parsed)
                    saved_ferm = self._safe_save_pdf(pdf_ferm, final_folder, "RAPPORT_FERMETURE_BOUCLE")
                    msgs.append(f"- {os.path.basename(saved_ferm)}")

            self.after(0, lambda: self._on_generation_success(final_folder, msgs))
        except Exception as e:
            logging.error("Thread Error in execute_pdf_generation_thread:\n%s", traceback.format_exc())
            self.after(0, lambda m=str(e): messagebox.showerror("Erreur Critique", f"La génération a échoué.\nErreur: {m}"))
        finally:
            self.after(0, self._cleanup_loading_window)

    def _on_generation_success(self, final_folder, msgs):
        try:
            os.startfile(final_folder)
        except OSError:
            messagebox.showinfo("Dossier généré", f"Emplacement du dossier :\n{final_folder}")

        messagebox.showinfo(
            "Félicitations !",
            f"Dossier généré avec succès dans :\n{final_folder}\n\nFichiers créés :\n" + "\n".join(msgs),
        )
        for var in self.html_vars.values():
            var.set("")
        self.data_store['determinations'] = {}
        self.data_store['unique_pts'] = []
        self.data_store['config'] = {}
        self.show_step(1)

    def _cleanup_loading_window(self):
        try:
            if hasattr(self, "progressbar"):
                self.progressbar.stop()
        except TclError:
            pass
        try:
            if hasattr(self, "loading_window") and self.loading_window.winfo_exists():
                self.loading_window.destroy()
        except TclError:
            pass
