import os

from fpdf import FPDF

from .utils import safe_txt


class ANCFCC_PDF(FPDF):
    def __init__(self, determination_type, sd_ref="", propriete="", nature="", requisition="", titre="", cadastre=""):
        super().__init__()
        self.determination_type = determination_type
        self.sd_ref = sd_ref
        self.propriete = propriete
        self.nature = nature
        self.requisition = requisition
        self.titre = titre
        self.cadastre = cadastre
        self.set_margins(left=11.5, top=20, right=11.5)
        self.set_auto_page_break(auto=True, margin=15)
        self.font_title = "times"
        lucida_path = r"C:\Windows\Fonts\lucon.ttf"
        self.font_mono = "courier" # Default fallback
        if os.path.exists(lucida_path):
            try:
                self.add_font("lucidaconsole", "", lucida_path, uni=True)
            except:
                try:
                    self.add_font("lucidaconsole", "", lucida_path)
                except:
                    pass
            # Force the font variable to lucidaconsole regardless of exceptions (if file exists)
            self.font_mono = "lucidaconsole"

    def header(self):
        self.set_font(self.font_title, "", 10) 
        self.set_xy(170, 5) 
        self.cell(30, 5, safe_txt(f"Page {self.page_no()}"), align="R")
        left_margin, line_h = 10, 4.4 
        self.set_font(self.font_title, "", 10) 
        self.set_xy(left_margin, 10)
        self.cell(40, line_h, safe_txt("Agence Nationale"), align="C", new_x="LMARGIN", new_y="NEXT")
        self.set_x(left_margin)
        self.cell(40, line_h, safe_txt("de la Conservation"), align="C", new_x="LMARGIN", new_y="NEXT")
        self.set_x(left_margin)
        self.cell(40, line_h, safe_txt("Foncière, du Cadastre"), align="C", new_x="LMARGIN", new_y="NEXT")
        self.set_x(left_margin)
        self.cell(40, line_h, safe_txt("et de la Cartographie"), align="C", new_x="LMARGIN", new_y="NEXT")
        self.set_x(left_margin)
        self.cell(40, line_h, "---------", align="C", new_x="LMARGIN", new_y="NEXT")
        self.set_x(left_margin)
        self.cell(40, line_h, safe_txt("Service du Cadastre"), align="C", new_x="LMARGIN", new_y="NEXT")
        self.set_x(left_margin)
        self.cell(40, line_h, safe_txt(self.cadastre), align="C", new_x="LMARGIN", new_y="NEXT")

        self.set_xy(65, 11) 
        self.set_font(self.font_title, "", 18) 
        self.cell(80, 8, safe_txt("COORDONNEES ISSUES"), align="C", new_x="LMARGIN", new_y="NEXT")
        det_val = self.determination_type
        if "1ere" in det_val or "2eme" in det_val or "3eme" in det_val:
            parts = det_val.split(" ", 1)
            titre_det = f"DE LA {parts[0]} {parts[1].upper().replace('É', 'E').replace('È', 'E')}" if len(parts) == 2 else f"DE LA {det_val.upper().replace('É', 'E')}"
        elif "définitives" in det_val.lower(): titre_det = "DES COORDONNEES DEFINITIVES"
        else: titre_det = f"DE LA {det_val.upper().replace('É', 'E')}"
        self.set_x(65)
        self.cell(80, 8, safe_txt(titre_det), align="C")

        circle_size, circle_x, circle_y = 13.5, 163.5, 12.0     
        self.set_draw_color(255, 0, 0) 
        self.set_line_width(0.25) 
        self.ellipse(circle_x, circle_y, circle_size, circle_size) 
        cx, cy = circle_x + (circle_size / 2), circle_y + (circle_size / 2) 
        self.set_font("times", "", 12) 
        self.set_text_color(255, 0, 0) 
        sd_val = str(self.sd_ref).strip()
        top_text = f"SD{sd_val}" if sd_val else "SD"
        top_width = self.get_string_width(top_text)
        self.text(cx - (top_width / 2), cy - 0.5, safe_txt(top_text)) 
        line_w = max(7, top_width + 1) 
        self.set_line_width(0.25)
        self.line(cx - (line_w / 2), cy + 1.5, cx + (line_w / 2), cy + 1.5)
        self.set_draw_color(0, 0, 0) 
        self.set_text_color(0, 0, 0) 

        def print_info(label, value, y_pos, x_label, x_val, w_val=0):
            self.set_xy(x_label, y_pos)
            self.set_font(self.font_title, "I", 10)
            self.cell(x_val - x_label, 4.4, safe_txt(label), align="L")
            self.set_xy(x_val, y_pos)
            self.set_font(self.font_title, "", 10)
            self.set_left_margin(x_val)
            self.multi_cell(w_val, 4.4, safe_txt(str(value)), align="L")
            self.set_left_margin(11.5)
            return self.get_y()

        current_y = 33 
        current_y = print_info("Propriété dite :", self.propriete, current_y, 63, 94.5)
        current_y = print_info("Nature de l'affaire :", self.nature, current_y, 63, 94.5)
        req_start_y = current_y
        req_end_y = print_info("Réquisition :", self.requisition, req_start_y, 63, 94.5, 35.5)
        titre_end_y = print_info("Titre :", self.titre, req_start_y, 130, 142)

        table_start_y = max(54, max(req_end_y, titre_end_y) + 4) 
        self.set_y(table_start_y)
        self.set_font("times", "B", 11) 
        self.set_x(11.5)
        
        col_widths = [32, 35, 35, 35, 25, 25] 
        sigma = "S" 
        headers = ["Point Ancien", "Point Nouveau", "X (m)", "Y (m)", f"{sigma} X (m)", f"{sigma} Y (m)"]
        for i, header_txt in enumerate(headers):
            self.cell(col_widths[i], 8.1, safe_txt(header_txt), border=1, align="C")
        self.ln(8.1)

    def create_table(self, data):
        self.set_font(self.font_mono, "", 11)
        col_widths = [32, 35, 35, 35, 25, 25]
        for row in data:
            self.set_x(11.5)
            for i, item in enumerate(row):
                align = "C" # كولشي للوسط
                display_item = str(item).strip()
                self.cell(col_widths[i], 8.1, safe_txt(display_item), border=1, align=align)
            self.ln(8.1)
