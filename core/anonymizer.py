"""Обезличивание персональных данных (ФЗ-152) перед отправкой во внешнюю LLM.

Заменяет ФИО студентов на временные токены (Студент_01, Студент_02, ...)
и восстанавливает исходные ФИО после получения ответа."""
from __future__ import annotations

import re


class Anonymizer:
    def __init__(self, names: list[str] | None = None):
        self.name_to_token: dict[str, str] = {}
        self.token_to_name: dict[str, str] = {}
        if names:
            for n in names:
                self.register(n)

    def register(self, name: str) -> str:
        clean = str(name).strip()
        if not clean:
            return ""
        if clean not in self.name_to_token:
            token = f"Студент_{len(self.name_to_token) + 1:02d}"
            self.name_to_token[clean] = token
            self.token_to_name[token] = clean
        return self.name_to_token[clean]

    def mask_records(self, records: list[dict], name_field: str = "ФИО") -> list[dict]:
        masked = []
        for rec in records:
            copy = dict(rec)
            if name_field in copy and copy[name_field]:
                copy[name_field] = self.register(str(copy[name_field]))
            masked.append(copy)
        return masked

    def unmask_text(self, text: str) -> str:
        if not text:
            return text
        # Заменяем от длинных/старших токенов к коротким, учитывая возможные русские падежи
        # (например «у Студента_07», «Студенту_07», «Студентом_07», а также пробел вместо «_»).
        out = text
        for token in sorted(self.token_to_name.keys(), key=len, reverse=True):
            real_name = self.token_to_name[token]
            m = re.match(r"^Студент_(\d+)$", token)
            if m:
                num_str = m.group(1)
                num_int = int(num_str)
                num_pat = f"0*{num_int}" if num_int != 0 else re.escape(num_str)
                pat = (
                    rf"(?<![А-ЯЁа-яёA-Za-z0-9_])"
                    rf"Студент(?:а|у|ом|е|ы|ов|ам|ами|ах)?[\s_]+{num_pat}"
                    rf"(?!\d)"
                )
                out = re.sub(pat, real_name, out)
            else:
                out = re.sub(rf"\b{re.escape(token)}\b", real_name, out)
        return out

    def mapping_table(self) -> list[dict]:
        return [{"Токен (уходит в LLM)": tok, "ФИО (остаётся локально)": name}
                for tok, name in self.token_to_name.items()]
