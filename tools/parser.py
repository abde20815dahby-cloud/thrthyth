import os
import re

from bs4 import BeautifulSoup

from .utils import clean_string, robust_float


# ==========================================
# 3. قارئ TBC (المعلومات الثابتة كما طلبت)
# ==========================================
def parse_observation_text(raw_text):
    parsed = []
    lines = raw_text.strip().split('\n')
    patt = r"^(.*?)\s*(\d{2}/\d{2}/\d{4}\s+\d{2}:\d{2}:\d{2}|\d{2}:\d{2}:\d{2})\s*(\d{2}/\d{2}/\d{4}\s+\d{2}:\d{2}:\d{2}|\d{2}:\d{2}:\d{2})\s*(Statique|Cin[eé]matique|RTK|FastStatic)\s*(.*?)\s*(\d+[.,]\d+)\s*(.*?)\s*(Inconnu|Leica|Trimble|Topcon|Spectra|Unknown|.*?)\s*(.*)$"
    
    for line in lines:
        line = line.strip()
        if not line or line.lower().startswith('id') or line.lower().startswith('royaume'): continue
        
        row = []
        if '\t' in line:
            row = [c.strip() for c in line.split('\t') if c.strip()]
        else:
            m = re.search(patt, line, re.IGNORECASE)
            if m: row = list(m.groups())
            
        if row:
            while len(row) < 9: row.append("")
            
            # --- فرض المعلومات ديالك أوتوماتيكيا ---
            row[6] = "Bottom of antenna mount"
            row[7] = "KOLIDA"
            row[8] = "K7-B"
            
            parsed.append(row[:9])
            
    return parsed

class TBCParser:
    @staticmethod
    def extract_coordinates(html_filepath):
        extracted_points = []
        try:
            with open(html_filepath, 'r', encoding='utf-8', errors='ignore') as file:
                soup = BeautifulSoup(file, 'html.parser')
            frames = soup.find_all('frame')
            if frames:
                for frame in frames:
                    src = frame.get('src')
                    if src and ('Body' in frame.get('name', '') or 'html' in src):
                        base_dir = os.path.dirname(html_filepath)
                        real_html_path = os.path.normpath(os.path.join(base_dir, src))
                        if os.path.exists(real_html_path):
                            with open(real_html_path, 'r', encoding='utf-8', errors='ignore') as real_file:
                                soup = BeautifulSoup(real_file, 'html.parser')
            tables = soup.find_all('table')
            seen_points = set()
            for table in tables:
                rows = table.find_all('tr')
                for row in rows:
                    cols = row.find_all(['td', 'th'])
                    cols_text = [col.get_text(strip=True) for col in cols]
                    if len(cols_text) >= 4: 
                        pt_name = clean_string(cols_text[0])
                        if not pt_name or "Point" in pt_name: continue
                        try:
                            col1, col2, col3 = cols_text[1], cols_text[2], cols_text[3]
                            x_float = robust_float(col1)
                            try: val2 = robust_float(col2)
                            except: val2 = None 
                            if val2 is not None and val2 > 100000:
                                y_float = val2
                                sx_str = cols_text[3] if len(cols_text) > 3 else "0.01"
                                sy_str = cols_text[4] if len(cols_text) > 4 else "0.01"
                            else:
                                sx_str = col2
                                y_float = robust_float(col3) 
                                sy_str = cols_text[4] if len(cols_text) > 4 else "0.01"
                            if 100000 <= x_float <= 999999 and 100000 <= y_float <= 999999:
                                x_val = f"{x_float:.2f}".replace('.', ',')
                                y_val = f"{y_float:.2f}".replace('.', ',')
                                def parse_error(val_str):
                                    if '?' in val_str or 'FIX' in val_str.upper(): return "0,00", True
                                    try: return f"{robust_float(val_str):.2f}".replace('.', ','), False
                                    except: return "0,01", False
                                sx_val, is_fixed_x = parse_error(sx_str)
                                sy_val, is_fixed_y = parse_error(sy_str)
                                if is_fixed_x or is_fixed_y:
                                    p_ancien, p_nouveau, sx_val, sy_val = pt_name, "", "0,00", "0,00"
                                else:
                                    p_ancien, p_nouveau = "", pt_name
                                if pt_name not in seen_points:
                                    seen_points.add(pt_name)
                                    extracted_points.append((clean_string(p_ancien), clean_string(p_nouveau), clean_string(x_val), clean_string(y_val), clean_string(sx_val), clean_string(sy_val)))
                        except ValueError:
                            continue
            extracted_points.sort(key=lambda x: (x[0] == "", x[0] or x[1]))
            
            text_lower = soup.get_text().lower()
            has_nouveaux = any(p[1] != "" for p in extracted_points)
            if re.search(r'2[eè]me|deuxi[eè]me', text_lower): det_type = "2eme Détermination"
            elif re.search(r'3[eè]me|troisi[eè]me', text_lower): det_type = "3eme Détermination"
            elif re.search(r'd[eé]finitives?', text_lower) and not has_nouveaux: det_type = "Coord. définitives"
            else: det_type = "1ere Détermination" if has_nouveaux else "Coord. définitives"

            return extracted_points, det_type
        except Exception:
            return [], "1ere Détermination"
