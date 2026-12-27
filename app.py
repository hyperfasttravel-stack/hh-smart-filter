import os
import re
import ssl
import time
import uuid
import json
import urllib.request
import urllib.parse
import xml.etree.ElementTree as ET
from http.server import HTTPServer, SimpleHTTPRequestHandler

SSL_CTX = ssl._create_unverified_context()
CACHE = {}
CACHE_TTL = 600

HEADERS = {
    'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36',
    'Accept': 'application/rss+xml, application/xml, text/xml;q=0.9, */*;q=0.8',
    'Accept-Language': 'ru-RU,ru;q=0.9',
}

SERVER_STOP = [
    'senior', 'lead', 'руководитель', 'директор', 'операционный',
    'офис', 'гибрид', 'коммерческий опыт', 'коммерческого опыта', 
    'коммерческой разработки',
    'от 3 лет', 'от 5 лет', 'холодные звонки', 'продажам', 'продавец',
    'smm', 'маркетолог', 'таргетолог', 'копирайтер', 'дизайнер',
    'бухгалтер', 'логист', 'вэд', 'амбассадор', 'маркетплейс',
    'wildberries', 'вайлдберриз', 'ozon', 'озон', 'курьер', 'водитель',
    'вахта', 'колл-центр', 'менеджер', 'продюсер', 'представитель',
    'супервайзер', 'диспетчер', 'секретарь', 'делопроизводитель',
    'сервис-инженер', 'сервисный инженер',
]

# --- Сжатие текста вакансии (экономия токенов) ---

WATER_PATTERNS = [
    r"(?i)мы\s+предлагаем.*?(?=\n|$)",
    r"(?i)бенефит.*?(?=\n|$)",
    r"(?i)мы\s+гарантируем.*?(?=\n|$)",
    r"(?i)equal\s+opportunity.*?(?=\n|$)",
    r"(?i)мы\s+не\s+дискриминируем.*?(?=\n|$)",
    r"(?i)контакты?\s*:.*?(?=\n|$)",
    r"(?i)(о\s+нас|наша\s+миссия|о\s+компании|кто\s+мы|о\s+команде).*?(?=\n|$)",
    r"(?i)(условия\s+работы|что\s+мы\s+предлагаем|плюшки|бонусы).*?(?=\n|$)",
    r"(?i)(корпоративная\s+культура|ценности\s+компании).*?(?=\n|$)",
    r"https?://\S+",
    r"\b[\w\.-]+@[\w\.-]+\.\w+\b",
]

def compress_vacancy(text: str, max_chars: int = 1800) -> str:
    """Убирает 'воду' из описания вакансии, оставляет суть."""
    if not text:
        return ""
    t = text.replace("\r", "\n")
    for pat in WATER_PATTERNS:
        t = re.sub(pat, "", t)
    # схлопнуть пустые строки
    t = re.sub(r"\n{3,}", "\n\n", t)
    t = re.sub(r"[ \t]{2,}", " ", t)
    t = t.strip()
    if len(t) > max_chars:
        t = t[:max_chars].rsplit(" ", 1)[0] + "…"
    return t


def compress_profile(profile: str, max_chars: int = 1200) -> str:
    """Сжимает профиль соискателя: убирает пустые строки, дубли, лишние пробелы."""
    if not profile:
        return ""
    lines = [ln.strip() for ln in profile.splitlines() if ln.strip()]
    # убрать дубли строк
    seen = set()
    uniq = []
    for ln in lines:
        key = ln.lower()
        if key not in seen:
            seen.add(key)
            uniq.append(ln)
    t = "\n".join(uniq)
    if len(t) > max_chars:
        t = t[:max_chars].rsplit(" ", 1)[0] + "…"
    return t

def clean_vacancy_for_ai(vacancy_text: str, max_chars: int = 1200) -> str:
    """Сжимает вакансию до сути: требования, ЗП, формат, задачи."""
    if not vacancy_text:
        return ""
    t = compress_vacancy(vacancy_text, max_chars=max_chars)
    t = re.sub(r"\n{2,}", "\n", t)
    lines = [ln.strip() for ln in t.splitlines() if ln.strip()]
    # Оставляем только строки, где есть ключевые слова сути
    keep = []
    for ln in lines:
        low = ln.lower()
        if any(k in low for k in (
            "требован", "обязанност", "задач", "стек", "python", "fastapi",
            "sql", "docker", "опыт", "зарплат", "доход", "удал", "remote",
            "формат", "занятост", "график", "смена", "проект",
        )):
            keep.append(ln)
    result = "\n".join(keep) if keep else t
    if len(result) > max_chars:
        result = result[:max_chars].rsplit(" ", 1)[0] + "…"
    return result.strip()

def score_vacancy(vacancy_text: str, profile_text: str) -> dict:
    """Скоринг по правилам: совпадения навыков, стоп-факторы, ЗП, удалёнка."""
    text = (vacancy_text or "").lower()
    profile = (profile_text or "").lower()
    score = 50
    reasons = []

    keys = [
        "python", "fastapi", "sql", "postgresql", "docker", "git", "api",
        "интеграц", "автоматизац", "llm", "gpt", "n8n", "make", "playwright",
        "pytest", "rest", "webhook", "аналитик", "поддержк",
    ]
    hits = [k for k in keys if k in text and k in profile]
    if hits:
        score += min(len(hits) * 8, 40)
        reasons.append(f"Совпадения: {', '.join(hits[:5])}")

    if any(w in text for w in ("senior", "lead", "руководитель", "директор", "операционный")):
        score -= 30
        reasons.append("Стоп-фактор: senior/lead/руководитель")
    if "от 3 лет" in text or "от 5 лет" in text:
        score -= 15
        reasons.append("Требуют опыт 3+ лет")
    if "офис" in text and "удалён" not in text and "удален" not in text:
        score -= 20
        reasons.append("Офис без упоминания удалёнки")

    if len(text) > 2000:
        score -= 5
        reasons.append("Много воды в описании")

    if re.search(r"(от|до)\s*\d{2,3}\s*\d{3}", text):
        score += 10
        reasons.append("Зарплата указана")

    if "удалён" in text or "удален" in text or "remote" in text:
        score += 10
        reasons.append("Удалённый формат")

    score = max(0, min(100, score))
    tier = "A" if score >= 70 else ("B" if score >= 45 else "C")
    return {"score": score, "tier": tier, "reasons": reasons[:4]}

def fetch_rss(text, exp, schedule, area='113', search_field='name'):
    """
    Один запрос к RSS hh.ru.
    search_field='name' — искать только по названию вакансии (меньше мусора).
    Если search_field не сработает — попробуем без него.
    """
    params = {
        'text': text,
        'area': area,
        'per_page': '100',
        'order_by': 'publication_time',
        'search_field': search_field,
    }
    if exp and exp != 'any':
        params['experience'] = exp
    if schedule == 'remote':
        params['schedule'] = 'remote'

    url = 'https://hh.ru/search/vacancy/rss?' + urllib.parse.urlencode(params)
    req = urllib.request.Request(url, headers=HEADERS)

    xml_bytes = None
    try:
        with urllib.request.urlopen(req, timeout=12, context=SSL_CTX) as resp:
            xml_bytes = resp.read()
    except Exception as e:
        print(f"⚠️ RSS '{text}' (search_field={search_field}) не ответил: {e}")
        return []

    try:
        root = ET.fromstring(xml_bytes)
    except Exception as e:
        print(f"⚠️ XML parse error для '{text}': {e}")
        return []

    items = []
    for item in root.findall('.//item'):
        link = (item.findtext('link') or '').strip()
        title = (item.findtext('title') or '').strip()
        desc = (item.findtext('description') or '').strip()
        pub_date = (item.findtext('pubDate') or '').strip()

        clean_desc = re.sub(r'<[^>]+>', ' ', desc)
        clean_desc = re.sub(r'\s+', ' ', clean_desc).strip()

        emp_match = re.search(r'Вакансия компании:\s*(.+?)\s*(?:Создана:|Регион:|$)', clean_desc)
        employer_name = emp_match.group(1).strip() if emp_match else 'Компания на hh.ru'

        reg_match = re.search(r'Регион:\s*(.+?)\s*(?:Предполагаемый|Требования:|Обязанности:|$)', clean_desc)
        region_name = reg_match.group(1).strip() if reg_match else 'Россия'

        sal_obj = None
        sal_match = re.search(r'дохода:\s*(?:от|до)?\s*(\d[\d\s]{2,10})\s*(?:–|-|до)?\s*(\d[\d\s]{2,10})?\s*(руб|₽|RUR|USD|EUR)', clean_desc, re.I)
        if sal_match:
            v_from = int(re.sub(r'\s+', '', sal_match.group(1)))
            v_to = int(re.sub(r'\s+', '', sal_match.group(2))) if sal_match.group(2) else None
            cur_raw = sal_match.group(3).upper()
            cur = 'RUR' if cur_raw in ('РУБ', '₽', 'RUR') else cur_raw
            sal_obj = {'from': v_from, 'to': v_to, 'currency': cur}

        short_body = re.sub(r'^.*?Предполагаемый уровень месячного дохода:.*?(?:руб\.|₽|указан)\s*', '', clean_desc).strip()
        if not short_body:
            short_body = clean_desc

        items.append({
            'id': link,
            'name': title,
            'alternate_url': link,
            'published_at': pub_date,
            'salary': sal_obj,
            'employer': {'name': employer_name},
            'area': {'name': region_name},
            'snippet': {
                'requirement': short_body[:800] + ('...' if len(short_body) > 800 else ''),
                'responsibility': ''
            }
        })
    return items

class HHSmartHandler(SimpleHTTPRequestHandler):
    def do_GET(self):
        if self.path.startswith('/api/vacancies'):
            query = self.path.split('?', 1)[1] if '?' in self.path else ''
            no_cache = 'nocache=1' in query
            clean_q = re.sub(r'&?nocache=1', '', query)
            now = time.time()

            if not no_cache and clean_q in CACHE and (now - CACHE[clean_q]['ts'] < CACHE_TTL):
                self._send_json(200, CACHE[clean_q]['data'])
                return

            params_dict = dict(p.split('=', 1) for p in clean_q.split('&') if '=' in p)
            base_text = urllib.parse.unquote(params_dict.get('text', ''))
            exp = params_dict.get('experience', 'any')
            schedule = params_dict.get('schedule', 'remote')

            # Подзапросы: основной + синонимы для расширения выдачи
            sub_queries = [base_text]
            low = base_text.lower()
            if 'python' in low or 'питон' in low:
                sub_queries += ['python fastapi', 'python разработчик', 'python автоматизация']
            elif 'автоматизац' in low:
                sub_queries += ['автоматизация процессов', 'python автоматизация', 'интеграции api']
            elif 'поддержк' in low:
                sub_queries += ['техническая поддержка', 'поддержка python', 'support engineer', 'инженер поддержки']
            elif 'аналитик' in low:
                sub_queries += ['аналитик данных', 'системный аналитик']

            all_items = []
            seen = set()

            for idx, sq in enumerate(sub_queries[:2]):
                # Сначала пробуем search_field=name (меньше мусора)
                batch = fetch_rss(sq, exp, schedule, search_field='name')

                for v in batch:
                    if v['id'] in seen:
                        continue
                    seen.add(v['id'])
                    all_items.append(v)

                if idx > 0:
                    time.sleep(0.7)

            # Серверная фильтрация: отсекаем явный мусор до отправки в браузер
            filtered = []
            for v in all_items:
                full = (v['name'] + ' ' + (v['snippet'].get('requirement') or '')).lower()
                if any(w in full for w in SERVER_STOP):
                    continue
                filtered.append(v)

            out_bytes = json.dumps({'items': filtered}, ensure_ascii=False).encode('utf-8')
            if filtered:
                CACHE[clean_q] = {'ts': now, 'data': out_bytes}
            self._send_json(200, out_bytes)
        else:
            super().do_GET()

    def do_POST(self):
        if self.path == '/api/clean-vacancy':
            length = int(self.headers.get('Content-Length', 0))
            body = json.loads(self.rfile.read(length) or b'{}')
            try:
                cleaned = clean_vacancy_for_ai(body.get('vacancy_text', ''))
                self._send_json(200, json.dumps({'cleaned': cleaned}, ensure_ascii=False).encode('utf-8'))
            except Exception as e:
                self._send_json(500, json.dumps({'error': str(e)}, ensure_ascii=False).encode('utf-8'))
            return

        if self.path == '/api/score-vacancy':
            length = int(self.headers.get('Content-Length', 0))
            body = json.loads(self.rfile.read(length) or b'{}')
            try:
                result = score_vacancy(
                    vacancy_text=body.get('vacancy_text', ''),
                    profile_text=body.get('profile_text', ''),
                )
                self._send_json(200, json.dumps(result, ensure_ascii=False).encode('utf-8'))
            except Exception as e:
                self._send_json(500, json.dumps({'error': str(e)}, ensure_ascii=False).encode('utf-8'))
            return

        self._send_json(404, b'{"error":"not found"}')

    def _send_json(self, code, data_bytes):
        self.send_response(code)
        self.send_header('Content-Type', 'application/json; charset=utf-8')
        self.send_header('Access-Control-Allow-Origin', '*')
        self.end_headers()
        self.wfile.write(data_bytes)


if __name__ == '__main__':
    print("✅ Сервер HH Smart Filter запущен: http://localhost:8000")
    print("   Источник: RSS hh.ru (search_field=name + fallback без него)")
    HTTPServer(('0.0.0.0', 8000), HHSmartHandler).serve_forever()