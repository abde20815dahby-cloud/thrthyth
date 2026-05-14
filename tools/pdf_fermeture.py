from __future__ import annotations

import os
import sys
from pathlib import Path
from typing import Any, Dict

from fpdf import FPDF

# Allow running this file directly (e.g. Code Runner) without PYTHONPATH
_root = Path(__file__).resolve().parent.parent
if str(_root) not in sys.path:
    sys.path.insert(0, str(_root))

from tools.utils import safe_txt


def output_fermeture_pdf_with_lock(pdf: FPDF, directory: str, basename: str = "RAPPORT_FERMETURE_BOUCLE") -> str:
    """Write PDF; if target is locked, try basename_v1.pdf, _v2, ... Returns path written."""
    counter = 1
    final_out_pdf = os.path.join(directory, f"{basename}.pdf")
    while True:
        try:
            if os.path.exists(final_out_pdf):
                with open(final_out_pdf, "a"):
                    pass
            pdf.output(final_out_pdf)
            return final_out_pdf
        except (PermissionError, OSError):
            final_out_pdf = os.path.join(directory, f"{basename}_v{counter}.pdf")
            counter += 1
            if counter > 99:
                raise


class FERMETURE_PDF(FPDF):
    def __init__(
        self,
        sd_ref: str = "1234",
        propriete: str = "Test",
        nature: str = "Lotissement",
        requisition: str = "R-Test",
        titre: str = "T-Test",
        cadastre: str = "d'Oujda",
    ):
        super().__init__(orientation="L")
        self.sd_ref = sd_ref
        self.propriete = propriete
        self.nature = nature
        self.requisition = requisition
        self.titre = titre
        self.cadastre = cadastre
        self.set_margins(left=10, top=15, right=10)
        self.set_auto_page_break(auto=True, margin=15)

    def fit_text(self, text: str, max_width: float) -> str:
        if self.get_string_width(text) <= max_width - 2:
            return text
        while len(text) > 0 and self.get_string_width(text + "...") > max_width - 2:
            text = text[:-1]
        return text + "..."

    def header(self):
        self.set_font("times", "", 10)
        self.set_xy(250, 5)
        self.cell(30, 5, safe_txt(f"Page {self.page_no()}"), align="R")

        left_margin = 10
        line_h = 4.4
        self.set_font("times", "", 10)
        self.set_xy(left_margin, 10)
        self.cell(40, line_h, safe_txt("Agence Nationale"), align="C", new_x="LMARGIN", new_y="NEXT")
        self.cell(40, line_h, safe_txt("de la Conservation"), align="C", new_x="LMARGIN", new_y="NEXT")
        self.cell(40, line_h, safe_txt("Foncière, du Cadastre"), align="C", new_x="LMARGIN", new_y="NEXT")
        self.cell(40, line_h, safe_txt("et de la Cartographie"), align="C", new_x="LMARGIN", new_y="NEXT")
        self.cell(40, line_h, "---------", align="C", new_x="LMARGIN", new_y="NEXT")
        self.cell(40, line_h, safe_txt("Service du Cadastre"), align="C", new_x="LMARGIN", new_y="NEXT")
        self.cell(40, line_h, safe_txt(self.cadastre), align="C", new_x="LMARGIN", new_y="NEXT")

        self.set_xy(108, 15)
        self.set_font("times", "BU", 16)
        self.cell(80, 8, safe_txt("RÉSULTATS DE FERMETURE DE BOUCLE GNSS"), align="C")

        self.set_xy(108, 22)
        self.set_font("times", "I", 11)
        self.set_text_color(80, 80, 80)
        self.cell(80, 5, safe_txt("(Rapport certifié via Trimble Business Center - TBC)"), align="C")
        self.set_text_color(0, 0, 0)

        circle_size = 13.5
        circle_x = 250.5
        circle_y = 12.0
        self.set_draw_color(255, 0, 0)
        self.set_line_width(0.25)
        self.ellipse(circle_x, circle_y, circle_size, circle_size)
        cx = circle_x + (circle_size / 2)
        cy = circle_y + (circle_size / 2)
        self.set_font("times", "", 12)
        self.set_text_color(255, 0, 0)
        sd_val = str(self.sd_ref).strip()
        top_text = f"SD{sd_val}" if sd_val else "SD"
        top_width = self.get_string_width(top_text)
        self.text(cx - (top_width / 2), cy - 0.5, safe_txt(top_text))
        line_w = max(7, top_width + 1)
        self.line(cx - (line_w / 2), cy + 1.5, cx + (line_w / 2), cy + 1.5)

        self.set_draw_color(0, 0, 0)
        self.set_text_color(0, 0, 0)

        self.set_y(35)
        self.set_x(60)
        self.set_font("times", "I", 10)
        self.cell(35, 5, safe_txt("Propriété dite :"), align="L")
        self.set_font("times", "B", 10)
        self.cell(60, 5, safe_txt(self.propriete), align="L", new_x="LMARGIN", new_y="NEXT")

        self.set_x(60)
        self.set_font("times", "I", 10)
        self.cell(35, 5, safe_txt("Nature de l'affaire :"), align="L")
        self.set_font("times", "B", 10)
        self.cell(60, 5, safe_txt(self.nature), align="L", new_x="LMARGIN", new_y="NEXT")

        self.set_x(60)
        self.set_font("times", "I", 10)
        self.cell(35, 5, safe_txt("Réquisition :"), align="L")
        self.set_font("times", "B", 10)
        self.cell(60, 5, safe_txt(self.requisition), align="L")

        self.set_x(170)
        self.set_font("times", "I", 10)
        self.cell(20, 5, safe_txt("Titre :"), align="L")
        self.set_font("times", "B", 10)
        self.cell(60, 5, safe_txt(self.titre), align="L", new_x="LMARGIN", new_y="NEXT")

        self.ln(8)
        self.set_draw_color(50, 50, 50)
        self.set_line_width(0.5)
        self.line(10, self.get_y(), 287, self.get_y())
        self.set_line_width(0.2)
        self.set_draw_color(0, 0, 0)
        self.ln(6)

    def create_table(self, data: Dict[str, Any]):
        if not data: return

        # ---------------------------------------------------------
        # 1. RÉCAPITULATIF GÉNÉRAL (Perfectly Centered Vertically & Horizontally)
        # ---------------------------------------------------------
        if data.get("recap_info") or data.get("recap_table"):
            # Push the entire block down to center it vertically on the page
            self.set_y(80)
            start_kader_y = self.get_y()

            # --- Title Bar ---
            self.set_fill_color(15, 39, 68)
            self.set_text_color(255, 255, 255)
            self.set_font("times", "B", 15)
            self.set_x(10)
            # Increased height to 14
            self.cell(277, 14, safe_txt("RÉCAPITULATIF GÉNÉRAL"), border=0, align="C", fill=True, new_x="LMARGIN", new_y="NEXT")

            self.set_text_color(0, 0, 0)

            # --- Top Info Table ---
            self.set_fill_color(245, 248, 250)
            for row in data.get("recap_info", []):
                if len(row) >= 2:
                    self.set_x(10)
                    self.set_font("times", "B", 12)
                    # Increased row height to 13
                    self.cell(150, 13, "   " + self.fit_text(safe_txt(row[0]), 145), border=1, align="L", fill=True)
                    self.set_font("times", "B", 13)
                    # Increased row height to 13
                    self.cell(127, 13, self.fit_text(safe_txt(row[1]), 127), border=1, align="C", fill=False, new_y="NEXT")

            # Huge gap between the two tables to spread them out vertically
            self.ln(15)

            # --- Stats Table ---
            w_recap = [57, 44, 44, 44, 44, 44]
            zebra = False
            for row in data.get("recap_table", []):
                while len(row) < 6:
                    row.append("")
                is_header = any(k in str(row[1]).lower() for k in ["longueur", "d3d"])

                if is_header:
                    self.set_font("times", "B", 12)
                    self.set_fill_color(220, 225, 230)
                    fill_cell = True
                    zebra = False
                else:
                    self.set_font("times", "", 12)
                    if zebra:
                        self.set_fill_color(245, 248, 253)
                        fill_cell = True
                    else:
                        self.set_fill_color(255, 255, 255)
                        fill_cell = False

                self.set_x(10)
                for j in range(6):
                    align = "L" if j == 0 else "C"
                    txt = "   " + safe_txt(row[j]) if j == 0 else safe_txt(row[j])
                    # Increased row height to 13
                    self.cell(w_recap[j], 13, self.fit_text(txt, w_recap[j]), border=1, align=align, fill=fill_cell)
                self.ln(13)
                if not is_header:
                    zebra = not zebra

            # --- Draw Premium Outer Frame ---
            end_kader_y = self.get_y()
            self.set_draw_color(15, 39, 68)
            self.set_line_width(0.5)
            self.rect(10, start_kader_y, 277, end_kader_y - start_kader_y)
            self.set_line_width(0.2)
            self.set_draw_color(0, 0, 0)

            self.add_page()

        # ---------------------------------------------------------
        # 2. BOUCLES (Perfect 277mm Width)
        # ---------------------------------------------------------
        if data.get("loops"):
            for loop in data.get("loops", []):
                req_h = 20 + (len(loop["vectors"]) * 7) + (len(loop["stats"]) * 8)
                if self.get_y() > 40 and self.get_y() + req_h > 190:
                    self.add_page()

                start_kader_y = self.get_y()

                # --- Loop Title Bar ---
                self.set_fill_color(15, 39, 68)
                self.set_text_color(255, 255, 255)
                self.set_font("times", "B", 13)
                self.set_x(10)
                self.cell(277, 9, safe_txt(f"   BOUCLE : {loop['name'].upper()}"), border=0, align="L", fill=True, new_x="LMARGIN", new_y="NEXT")
                self.set_text_color(0, 0, 0)

                # --- Vectors Header (Width = 97 + 60 + 60 + 60 = 277) ---
                self.set_fill_color(235, 240, 245)
                self.set_font("times", "B", 10)
                w_vec = [97, 60, 60, 60]
                self.set_x(10)
                self.cell(w_vec[0], 7, "   ID de vecteur", border=1, align="L", fill=True)
                self.cell(w_vec[1], 7, "De", border=1, align="C", fill=True)
                self.cell(w_vec[2], 7, "A", border=1, align="C", fill=True)
                self.cell(w_vec[3], 7, "Temps de début", border=1, align="C", fill=True, new_x="LMARGIN", new_y="NEXT")

                # --- Vectors Data ---
                self.set_font("times", "", 10)
                zebra = False
                for vec in loop["vectors"]:
                    while len(vec) < 4: vec.append("")
                    if zebra:
                        self.set_fill_color(248, 250, 252)
                        fill_cell = True
                    else:
                        fill_cell = False

                    self.set_x(10)
                    self.set_text_color(0, 50, 150)
                    self.cell(w_vec[0], 7, "   " + self.fit_text(safe_txt(vec[0]), w_vec[0]-4), border=1, align="L", fill=fill_cell)
                    self.cell(w_vec[1], 7, self.fit_text(safe_txt(vec[1]), w_vec[1]), border=1, align="C", fill=fill_cell)
                    self.cell(w_vec[2], 7, self.fit_text(safe_txt(vec[2]), w_vec[2]), border=1, align="C", fill=fill_cell)
                    self.set_text_color(0)
                    self.cell(w_vec[3], 7, self.fit_text(safe_txt(vec[3]), w_vec[3]), border=1, align="C", fill=fill_cell, new_x="LMARGIN", new_y="NEXT")
                    zebra = not zebra

                self.ln(2)

                # --- Stats Data (Width = 77 + 50 + 50 + 50 + 50 = 277) ---
                self.set_font("times", "B", 10)
                w_stat = [77, 50, 50, 50, 50]

                for stat in loop["stats"]:
                    while len(stat) < 5: stat.append("")
                    is_header = any(k in str(stat[1]).lower() for k in ["longueur", "d3d"])

                    if is_header:
                        self.set_fill_color(220, 225, 230)
                        fill_cell = True
                    else:
                        self.set_fill_color(255, 255, 255)
                        fill_cell = False

                    self.set_x(10)
                    for j in range(5):
                        align = "C" if j > 0 else "L"
                        txt_val = safe_txt(stat[j])
                        if j == 0: txt_val = "   " + txt_val
                        self.cell(w_stat[j], 8, self.fit_text(txt_val, w_stat[j]), border=1, align=align, fill=fill_cell)
                    self.ln(8)

                # --- Draw Premium Outer Frame ---
                end_kader_y = self.get_y()
                self.set_draw_color(15, 39, 68)
                self.set_line_width(0.5)
                self.rect(10, start_kader_y, 277, end_kader_y - start_kader_y)
                self.set_line_width(0.2)
                self.set_draw_color(0, 0, 0)

                self.ln(10)
