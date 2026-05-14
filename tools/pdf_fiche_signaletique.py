import os

from fpdf import FPDF
from PIL import Image

from .map_engine import get_satellite_map
from .utils import get_exif_date, safe_txt, sanitize_filename


class FICHE_SIGNALETIQUE_PDF(FPDF):
    def __init__(self, determination_type, sd_ref="", propriete="", nature="", requisition="", titre="", cadastre=""):
        super().__init__()
        self.determination_type = determination_type
        self.sd_ref = sd_ref
        self.propriete = propriete
        self.nature = nature
        self.requisition = requisition
        self.titre = titre
        self.cadastre = cadastre 
        self.is_drawing_table = True 
        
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
        if self.is_drawing_table:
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
            if self.determination_type == "DEF_ANCIENS":
                self.cell(80, 8, safe_txt("LISTE DES COORDONNEES"), align="C", new_x="LMARGIN", new_y="NEXT")
                self.set_x(65)
                self.cell(80, 8, safe_txt("DES POINTS ANCIENS"), align="C")
            else:
                self.cell(80, 8, safe_txt("LISTE DES COORDONNEES"), align="C", new_x="LMARGIN", new_y="NEXT")
                self.set_x(65)
                self.cell(80, 8, safe_txt("DES POINTS NOUVEAUX"), align="C")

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
            
            col_widths = [30, 38, 38, 45, 36] 
            headers = ["ID", "X (m)", "Y (m)", "Référence", "Silhouette"]
            for i, header_txt in enumerate(headers):
                self.cell(col_widths[i], 8.1, safe_txt(header_txt), border=1, align="C")
            self.ln(8.1)
        else:
            self.set_y(15)

    def create_table_and_fiches(self, data):
        self.is_drawing_table = True
        self.set_font(self.font_mono, "", 11) 
        col_widths = [30, 38, 38, 45, 36]
        row_height = 8.1
        
        for row in data:
            self.set_x(11.5)
            for i in range(5):
                align = "C" # كولشي للوسط
                val = row[4] if i == 4 else row[i] 
                display_item = str(val).strip()
                self.cell(col_widths[i], row_height, safe_txt(display_item), border=1, align=align)
            self.ln(row_height)

        images_data = [row for row in data if len(row) > 5 and row[5] and os.path.exists(row[5])]
        
        if images_data:
            self.is_drawing_table = False 
            is_ancien = "ANCIENS" in self.determination_type
            
            for row in images_data:
                self.add_page() 
                pt_id, x_str, y_str, ref, silh, img_path = row[0], row[1], row[2], row[3], row[4], row[5]
                
                self.set_font(self.font_title, "B", 13)
                self.cell(0, 6, safe_txt("DOSSIER DE DENSIFICATION GPS"), align="C", new_x="LMARGIN", new_y="NEXT")
                self.set_font(self.font_title, "", 16)
                self.cell(0, 8, safe_txt("FICHE SIGNALETIQUE"), align="C", new_x="LMARGIN", new_y="NEXT")
                
                self.ln(2)
                self.set_font(self.font_title, "I", 9)
                self.cell(0, 6, safe_txt("* Immatriculation des terrains objet de délimitations Administratives homologuées *"), align="C", new_x="LMARGIN", new_y="NEXT")
                self.ln(4)
                
                start_x = 20
                self.set_x(start_x)
                self.set_font(self.font_title, "B", 10)
                
                self.cell(40, 10, safe_txt(f"POINT : {pt_id}"), border=1, align="C")
                curr_x, curr_y = self.get_x(), self.get_y()
                self.cell(60, 5, safe_txt(f"X(m)= {x_str}"), border="LTR", align="C", new_x="LMARGIN", new_y="NEXT")
                self.set_xy(curr_x, curr_y + 5)
                self.cell(60, 5, safe_txt(f"Y(m)= {y_str}"), border="LBR", align="C")
                
                self.set_xy(curr_x + 60, curr_y)
                nature_label = "Matérialisation" if is_ancien else "Nature"
                self.cell(50, 10, safe_txt(f"{nature_label} : {silh}"), border=1, align="C", new_x="LMARGIN", new_y="NEXT")
                
                self.rect(start_x, self.get_y(), 150, 220)
                
                if is_ancien:
                    img_w = 140
                    try:
                        with Image.open(img_path) as img_temp:
                            w_px, h_px = img_temp.size
                            aspect = h_px / w_px
                        img_h = img_w * aspect
                        if img_h > 180:
                            img_h = 180
                            img_w = img_h / aspect
                        
                        img_x = start_x + (150 - img_w) / 2
                        img_y = self.get_y() + 5
                        self.image(img_path, x=img_x, y=img_y, w=img_w, h=img_h)
                        
                        date_str = get_exif_date(img_path)
                        self.set_xy(start_x + 2, self.get_y() + 205)
                        self.set_font(self.font_title, "BI", 11)
                        self.cell(0, 10, safe_txt(f"Date de Prise de vue : {date_str}"), align="L")
                        self.set_y(self.get_y() + 10)
                    except Exception: pass

                else:
                    self.set_x(start_x)
                    self.set_font(self.font_title, "IU", 11)
                    self.cell(0, 8, "   Photo :", align="L", new_x="LMARGIN", new_y="NEXT")
                    
                    img_w, img_h = 120, 90
                    img_x = start_x + (150 - img_w) / 2
                    img_y = self.get_y() + 2
                    try: self.image(img_path, x=img_x, y=img_y, w=img_w, h=img_h)
                    except: pass
                    
                    sep_y = img_y + img_h + 5
                    self.line(start_x, sep_y, start_x + 150, sep_y)
                    
                    self.set_xy(start_x, sep_y + 2)
                    self.set_font(self.font_title, "IU", 11)
                    self.cell(0, 8, "   Situation sur fond Google :", align="C", new_x="LMARGIN", new_y="NEXT")
                    
                    sat_w, sat_h = 140, 95
                    sat_x = start_x + (150 - sat_w) / 2
                    sat_y = self.get_y() + 2
                    
                    try:
                        x_f = float(x_str.replace(',', '.'))
                        y_f = float(y_str.replace(',', '.'))
                        map_filename = f"map_temp_{sanitize_filename(pt_id)}.jpg"
                        sat_path = get_satellite_map(x_f, y_f, map_filename)
                        
                        if sat_path and os.path.exists(sat_path):
                            self.image(sat_path, x=sat_x, y=sat_y, w=sat_w, h=sat_h)
                            os.remove(sat_path) 
                        else:
                            self.set_xy(sat_x, sat_y + 40)
                            self.set_font(self.font_title, "", 10)
                            self.cell(sat_w, 10, "(Image Satellite non disponible. Vérifiez la connexion)", align="C")
                    except Exception:
                        pass
