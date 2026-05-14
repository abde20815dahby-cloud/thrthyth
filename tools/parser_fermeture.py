"""TBC HTML parser for GNSS loop closure (Fermeture de boucle) reports."""
from __future__ import annotations

import logging
import re
from pathlib import Path
from typing import Any, Dict

from bs4 import BeautifulSoup

from tools.utils import safe_txt


def _cell(txt: Any) -> str:
    """Collapse whitespace + Latin-1-safe text for parsed cells."""
    return re.sub(r"\s+", " ", safe_txt(txt)).strip()


class TBCParserFermeture:
    @staticmethod
    def extract_fermeture_boucle(target_path: str) -> Dict[str, Any]:
        result: Dict[str, Any] = {"recap_info": [], "recap_table": [], "loops": []}
        files_scanned = 0
        try:
            path_obj = Path(target_path)
            all_html_files = list(path_obj.rglob("*.htm*")) if path_obj.is_dir() else [path_obj]
            files_scanned = len(all_html_files)

            for fpath in all_html_files:
                try:
                    with open(fpath, "r", encoding="utf-8", errors="ignore") as f:
                        content = f.read()

                    soup = BeautifulSoup(content, "html.parser")
                    temp_result: Dict[str, Any] = {"recap_info": [], "recap_table": [], "loops": []}

                    for tbl in soup.find_all("table"):
                        text_content = tbl.get_text(separator=" ", strip=True).lower()

                        if "nombre de boucles" in text_content and (
                            "réussi" in text_content or "reussi" in text_content
                        ):
                            if not temp_result["recap_info"]:
                                for tr in tbl.find_all("tr"):
                                    cols = [_cell(td.get_text(strip=True)) for td in tr.find_all(["td", "th"])]
                                    if len(cols) >= 2:
                                        temp_result["recap_info"].append(cols)

                        if "longueur" in text_content and "d3d" in text_content and "dhoriz" in text_content:
                            if not temp_result["recap_table"]:
                                for tr in tbl.find_all("tr"):
                                    cols = [_cell(td.get_text(strip=True)) for td in tr.find_all(["td", "th"])]
                                    if len(cols) >= 4:
                                        temp_result["recap_table"].append(cols)

                        first_row = tbl.find("tr")
                        if first_row:
                            txt = first_row.get_text(separator=" ", strip=True).replace("\xa0", " ")
                            if re.search(r"(?:boucle|loop)\s*[:\-]", txt, re.IGNORECASE):
                                loop_data: Dict[str, Any] = {"name": "INCONNUE", "vectors": [], "stats": []}
                                m = re.search(r"(?:Boucle|Loop)\s*[:\-]\s*(.*)", txt, re.IGNORECASE)
                                if m:
                                    loop_data["name"] = m.group(1).strip()

                                inner_tables = tbl.find_all("table")
                                target_inner = inner_tables[0] if inner_tables else tbl

                                for tr in target_inner.find_all("tr"):
                                    cols = [_cell(td.get_text(strip=True)) for td in tr.find_all(["td", "th"])]
                                    if not any(cols):
                                        continue
                                    txt_lower = " ".join(cols).lower()

                                    if "id de vecteur" in txt_lower or "vector id" in txt_lower:
                                        continue
                                    if "-->" in txt_lower or "->" in txt_lower:
                                        loop_data["vectors"].append(cols)
                                    elif any(k in txt_lower for k in ["longueur", "length", "d3d", "ppm", "dhoriz"]):
                                        loop_data["stats"].append(cols)

                                if loop_data["vectors"] or loop_data["stats"]:
                                    if not any(l["name"] == loop_data["name"] for l in temp_result["loops"]):
                                        temp_result["loops"].append(loop_data)

                    if temp_result["recap_info"] or temp_result["loops"]:
                        result = temp_result
                        break

                except OSError:
                    continue
                except Exception:
                    logging.debug("TBCParserFermeture skip file %s", fpath, exc_info=True)
                    continue

        except Exception:
            logging.error("TBCParserFermeture fatal", exc_info=True)

        result["debug_scanned"] = files_scanned
        return result
